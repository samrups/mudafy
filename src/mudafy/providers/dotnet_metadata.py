"""Static .NET metadata evidence. No MSBuild evaluation or target code execution."""
from collections import defaultdict
import json
import posixpath
from pathlib import PurePosixPath
import re
from xml.etree import ElementTree as ET

from ..identity import symbol_id
from ..model import Edge, Node

METADATA_SUFFIXES = (".csproj", ".sln", ".slnx", ".razor", ".cshtml", ".config", ".json")
_PROJECT_LINE = re.compile(r'^\s*Project\("\{[0-9A-Fa-f-]+\}"\)\s*=\s*"[^"]*",\s*"([^"]+)",\s*"\{[0-9A-Fa-f-]+\}"\s*$')
_TYPE = r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*"
_DIRECTIVE = re.compile(r"^\s*@(model|inherits|inject)\s+(" + _TYPE + r")(?:\s+([A-Za-z_]\w*))?\s*$")

def _decode(data):
    return data.decode("utf-16") if data.startswith((b"\xff\xfe", b"\xfe\xff")) else data.decode("utf-8-sig")

def _xml(data):
    value = _decode(data)
    # Reject any DTD/entity declarations, even internal ones.
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", value, re.I):
        raise ValueError("DTD/entity declarations not supported")
    return ET.fromstring(value)

def _local(tag):
    return tag.rsplit("}",1)[-1]

def _literal_target(file, value, known):
    if not value or re.search(r'[$@%*?;:\x00]',value) or value.startswith(("/", "\\")):
        return None
    target = posixpath.normpath(posixpath.join(posixpath.dirname(file), value.replace("\\","/")))
    if target.startswith("../") or target == "..":
        return None
    return target if target in known else None

def extract_metadata(files, projects, out):
    """Return direct unconditional literal references to discovered project paths."""
    known = {f.path for f in files if f.suffix == ".csproj"}
    project_ids = {p:symbol_id("cs","project",p) for p in known}
    references = defaultdict(set)
    views = []
    unresolved = 0
    for path in sorted(known):
        nid = project_ids[path]
        out.nodes[nid] = Node(nid, path, path, "L1", "project", protected=True, language="csharp")
    for source in files:
        path = source.path
        if source.suffix not in METADATA_SUFFIXES:
            continue
        try:
            if source.suffix == ".csproj":
                tree = _xml(source.data)
                if _local(tree.tag) != "Project":
                    raise ValueError("Not an MSBuild project")
                # Direct ItemGroup/ProjectReference only; conditional or dynamic
                # expressions are recorded as unresolved rather than evaluated.
                all_refs = [x for x in tree.iter() if _local(x.tag) == "ProjectReference"]
                direct = set()
                declared = set()
                for group in tree:
                    if _local(group.tag) != "ItemGroup" or group.get("Condition") or tree.get("Condition"):
                        continue
                    for item in group:
                        if _local(item.tag) != "ProjectReference" or item.get("Condition"):
                            continue
                        target = _literal_target(path,item.get("Include"),known)
                        if target and target != path and not (item.get("Remove") or item.get("Update")):
                            declared.add(target)
                            direct.add(item)
                            # Explicit alias/output/metadata may change compiler visibility.
                            # Keep the project edge but do not bind through such references.
                            if set(item.attrib) == {"Include"} and not list(item):
                                references[path].add(target)
                unresolved += len(all_refs) - len(direct)
                for target in sorted(declared):
                    out.edges.append(Edge(project_ids[path],project_ids[target],"project_reference","EXTRACTED",path,True))
            elif source.suffix in {".sln", ".slnx"}:
                nid = symbol_id("cs","solution",path)
                out.nodes[nid] = Node(nid,path,path,"L1","solution",protected=True,language="csharp")
                if source.suffix == ".sln":
                    entries = [(m.group(1),i) for i,line in enumerate(_decode(source.data).splitlines(),1)
                               if (m := _PROJECT_LINE.fullmatch(line))]
                else:
                    tree = _xml(source.data)
                    if _local(tree.tag) != "Solution":
                        raise ValueError("Not a solution")
                    entries = [(n.get("Path"),None) for n in tree.iter() if _local(n.tag)=="Project"]
                for value, lineno in entries:
                    if not value or not value.lower().endswith(".csproj"):
                        continue
                    target = _literal_target(path,value,known)
                    if target:
                        out.edges.append(Edge(nid,project_ids[target],"solution_contains","EXTRACTED",path,True,
                                              f"L{lineno}" if lineno else None))
                    else:
                        unresolved += 1
            elif source.suffix in {".config", ".json"}:
                # Configuration may contain secrets. Never copy values or keys into
                # evidence. Only exact qualified type-shaped strings become lookup
                # candidates; unmatched strings are not persisted.
                nid = symbol_id("cs","config",path)
                out.nodes[nid] = Node(nid,path,path,"L1","configuration",protected=True,language="csharp")
                if source.suffix == ".config":
                    tree = _xml(source.data)
                    values = [value for element in tree.iter() for key,value in element.attrib.items()
                              if _local(key).lower()=="type"]
                else:
                    pending = [json.loads(_decode(source.data))]
                    values = []
                    while pending:
                        value = pending.pop()
                        if isinstance(value,dict):
                            pending.extend(value.values())
                        elif isinstance(value,list):
                            pending.extend(value)
                        elif isinstance(value,str):
                            values.append(value)
                for raw in sorted({v for v in values if "." in v and re.fullmatch(_TYPE,v)}):
                    views.append((nid,path,None,"config",raw))
            else:
                nid = symbol_id("cs","view",path)
                out.nodes[nid] = Node(nid,path,path,"L1","view",protected=True,language="csharp")
                value = _decode(source.data)
                # Preserve line numbers. Do not attempt Razor/HTML parsing;
                # disable recognition for any file with comment delimiters.
                if any(token in value for token in ("@*", "*@", "<!--", "-->")):
                    out.dynamic_signals.append({"file":path,"line":1,"language":"csharp","kind":"razor_context_unknown"})
                    continue
                for lineno, row in enumerate(value.splitlines(),1):
                    m = _DIRECTIVE.fullmatch(row)
                    if m and ((m[1] == "inject") == bool(m[3])):
                        views.append((nid,path,lineno,m[1],m[2]))
                    elif row.strip() and not re.match(r"^\s*@(page|using|namespace|attribute|layout|typeparam|implements|rendermode)\b",row):
                        break
        except (ValueError, UnicodeError, ET.ParseError, RecursionError) as exc:
            out.errors.append({"file":path,"reason":"Invalid or unsupported .NET metadata: " + type(exc).__name__})
    return references, project_ids, views, unresolved
