"""Constrained C# syntax candidates, never compiler binding."""
from collections import defaultdict
from dataclasses import dataclass
import re

from ..model import Edge
from ..providers.tree_sitter import field, line, text, walk

DYNAMIC = {"GetMethod", "GetMethods", "GetType", "Invoke", "CreateInstance", "dynamic",
           "AddTransient", "AddScoped", "AddSingleton", "Assembly", "Activator"}
DI_NAMES = {"AddTransient", "AddScoped", "AddSingleton"}
NESTED_EXEC = {"local_function_statement", "lambda_expression", "anonymous_method_expression",
               "class_declaration", "struct_declaration", "interface_declaration", "record_declaration", "enum_declaration"}

@dataclass
class CSharpResolutionContext:
    out: object
    types: list
    methods: list
    type_index: dict
    method_index: dict
    fields: dict
    file_usings: dict
    project_references: dict
    views: list

def modifiers(node):
    return {text(n) for n in node.named_children if n.type == "modifier"}

def parameters(node):
    p = field(node,"parameters")
    return [n for n in p.named_children if n.type == "parameter"] if p else []

def type_parameters(node):
    p = next((n for n in node.named_children if n.type=="type_parameter_list"),None)
    return {text(field(n,"name")) or text(n) for n in p.named_children if n.type=="type_parameter"} if p else set()

def name_arity(node):
    if node is None:
        return "", None
    if node.type == "identifier":
        return text(node), None
    if node.type == "generic_name":
        ident = next((n for n in node.named_children if n.type=="identifier"),None)
        args = next((n for n in node.named_children if n.type=="type_argument_list"),None)
        if ident and args and args.named_children:
            return text(ident), len(args.named_children)
    return "", None

def generic_key(raw):
    """Convert syntactically simple closed generic names to declaration arities.

    No generic argument substitution, tuple, nullable, array, or alias resolution.
    """
    value = re.sub(r"\s+", "", raw)
    if not value or not re.fullmatch(r"[A-Za-z_][\w.,<>]*",value):
        return None
    result, depth, count, start = [], 0, 0, 0
    for i,ch in enumerate(value):
        if ch == "<":
            if depth == 0:
                if not result or not (result[-1].isalnum() or result[-1]=="_"):
                    return None
                start, count = i+1, 1
            depth += 1
        elif ch == ">":
            if depth == 0:
                return None
            depth -= 1
            if depth == 0:
                if i==start or value[i-1] in ",<" or value[start] in ",>":
                    return None
                result.extend(f"`{count}")
        elif depth == 1 and ch == ",":
            count += 1
        elif depth == 0:
            result.append(ch)
    key = "".join(result)
    return key if depth==0 and re.fullmatch(r"[A-Za-z_]\w*(?:`[1-9]\d*)?(?:\.[A-Za-z_]\w*(?:`[1-9]\d*)?)*",key) else None

def argument_count(node):
    args = field(node,"arguments")
    return sum(a.type=="argument" for a in args.named_children) if args is not None else -1

def resolve_csharp(context):
    out,types,methods = context.out,context.types,context.methods
    type_index,method_index,fields,file_usings = context.type_index,context.method_index,context.fields,context.file_usings
    references = context.project_references
    by_type = defaultdict(list)
    by_owner = defaultdict(list)
    for f in types:
        by_type[f.id].append(f)
    for m in methods:
        by_owner[m.owner.id].append(m)

    def visible_projects(project):
        return {project,*references.get(project,set())} if not project.startswith("<ambiguous>") else set()

    def type_visible(nid, project):
        # Do not infer visibility beyond public types in a directly referenced project.
        return any(f.project==project or ("public" in modifiers(f.syntax) and f.parent is None)
                   for f in by_type[nid])

    def resolve_type(raw, f, method=None):
        key = generic_key(raw)
        usings = file_usings.get(f.file)
        if key is None or usings is None or not visible_projects(f.project):
            return None
        first = re.split(r"[.`]",key)[0]
        owner = f
        while owner is not None:
            if first in type_parameters(owner.syntax):
                return None
            owner = owner.parent
        if method is not None and first in type_parameters(method.syntax):
            return None
        possible = {key}
        if f.namespace:
            parts = f.namespace.split(".")
            possible.update(".".join(parts[:i])+"."+key for i in range(1,len(parts)+1))
        owner = f
        while owner is not None:
            possible.add(owner.qualified+"."+key)
            owner = owner.parent
        possible.update(u+"."+key for u in usings)
        candidates = {nid for project in visible_projects(f.project) for q in possible
                      for nid in type_index.get((project,q),[]) if type_visible(nid,f.project)}
        return next(iter(candidates)) if len(candidates)==1 else None

    def accessible(candidate, caller):
        if candidate.owner.id==caller.owner.id:
            return True
        mods = modifiers(candidate.syntax)
        return ("public" in mods or candidate.owner.kind=="interface_declaration" or
                ("internal" in mods and candidate.owner.project==caller.owner.project))

    def call_candidate(owner,name,arity,count,caller, mode=None):
        if not owner:
            return None
        all_candidates = method_index.get((owner,name),[])
        selected = [c for c in all_candidates if arity is None or c.arity==arity]
        # An unqualified generic candidate may be inferred by the compiler;
        # do not choose a non-generic overload in its presence.
        if len(selected)!=1:
            return None
        c = selected[0]
        if c.explicit_interface or (arity is None and c.arity) or len(c.params)!=count or not accessible(c,caller):
            return None
        static = "static" in modifiers(c.syntax)
        if mode=="static" and not static or mode=="instance" and static:
            return None
        return c

    relation_count = unresolved_types = unresolved_calls = inferred_calls = dispatch_count = 0
    creations = constructor_calls = extension_calls = generic_calls = registrations = razor_links = config_links = 0
    interfaces = {n.id for n in out.nodes.values() if n.metadata.get("declaration_kind")=="interface_declaration"}
    for f in types:
        base_list = next((n for n in f.syntax.named_children if n.type=="base_list"),None)
        if base_list is None:
            continue
        for parent in base_list.named_children:
            target = resolve_type(text(parent), f)
            if not target or target==f.id:
                unresolved_types += 1
                continue
            relation = "implements" if target in interfaces and f.id not in interfaces else "inherits"
            out.edges.append(Edge(f.id,target,relation,"INFERRED",f.file,True,f"L{line(parent)}"))
            relation_count += 1
            if relation!="implements":
                continue
            # No generic substitution: compare declaration spellings only.
            if "<" in text(parent):
                continue
            for im in by_owner[target]:
                if im.syntax.type != "method_declaration":
                    continue
                candidates = [m for m in method_index.get((f.id,im.name),[]) if m.params==im.params and m.arity==im.arity
                              and ((m.explicit_interface and resolve_type(m.explicit_interface,m.owner)==target)
                                   or (not m.explicit_interface and "public" in modifiers(m.syntax)))
                              and "static" not in modifiers(m.syntax)
                              and text(field(m.syntax,"returns")) == text(field(im.syntax,"returns"))]
                if len(candidates)==1:
                    out.edges.append(Edge(im.id,candidates[0].id,"dispatches_to","INFERRED",f.file,True,f"L{line(parent)}"))
                    dispatch_count += 1

    extensions = defaultdict(list)
    for m in methods:
        params = parameters(m.syntax)
        if (m.syntax.type=="method_declaration" and params and "this" in modifiers(params[0])
                and "static" in modifiers(m.syntax) and "static" in modifiers(m.owner.syntax)):
            extensions[m.name].append(m)

    def extension_candidate(owner,name,arity,count,caller):
        if not owner or arity is not None or method_index.get((owner,name)):
            return None
        # Limit candidates to a concrete declared receiver with no explicit base types;
        # no inherited-member or generic extension selection is attempted.
        if any(f.kind=="interface_declaration" or any(n.type=="base_list" for n in f.syntax.named_children)
               for f in by_type[owner]):
            return None
        usings = file_usings.get(caller.owner.file)
        if usings is None:
            return None
        namespaces = {caller.owner.namespace,*usings}
        visible = [e for e in extensions[name] if e.owner.project in visible_projects(caller.owner.project)
                   and e.owner.namespace in namespaces and e.owner.parent is None]
        if len(visible)!=1:
            return None
        e = visible[0]
        first = parameters(e.syntax)[0]
        if (e.arity or modifiers(first)!={"this"} or len(e.params)!=count+1 or not accessible(e,caller)
                or resolve_type(text(field(first,"type")),e.owner,e)!=owner):
            return None
        return e

    for m in methods:
        if m.body is None:
            continue
        f = m.owner
        facts = list(walk(m.body,stop=NESTED_EXEC))
        params = parameters(m.syntax)
        # Names anywhere in the body can shadow fields/methods. Only parameters
        # and uniquely declared direct block locals receive a type candidate.
        names = defaultdict(list)
        for p in params:
            names[text(field(p,"name"))].append((text(field(p,"type")),-1))
        for n in facts:
            if n.type=="variable_declarator":
                name = text(field(n,"name"))
                decl = n.parent
                stmt = decl.parent if decl is not None else None
                direct = (stmt is not None and stmt.type=="local_declaration_statement" and stmt.parent==m.body)
                names[name].append((text(field(decl,"type")) if direct else "", n.end_byte))
            elif n.type in {"local_function_statement","parameter","declaration_pattern","single_variable_designation",
                            "catch_declaration","foreach_statement","for_each_statement","declaration_expression"}:
                name = text(field(n,"name")) or text(field(n,"left"))
                if name:
                    names[name].append(("",n.start_byte))
        # Complex scope constructs are conservatively unsupported for bare
        # receivers (explicit this.field continues to work).
        member_names = {text(field(member,"name")) for part in by_type[f.id]
                        for member in (field(part.syntax,"body").named_children if field(part.syntax,"body") else [])
                        if member.type in {"property_declaration","event_declaration","method_declaration"}}
        complex_scope = any(n.type in {"query_expression","declaration_pattern","recursive_pattern",
                            "declaration_expression","foreach_statement","for_each_statement","catch_declaration"}
                            for n in facts)
        for n in facts:
            if n.type=="identifier" and text(n) in DYNAMIC:
                out.dynamic_signals.append({"file":f.file,"line":line(n),"language":"csharp"})
            if n.type=="object_creation_expression":
                owner = resolve_type(text(field(n,"type")),f,m)
                if owner:
                    out.edges.append(Edge(m.id,owner,"creates","INFERRED",f.file,True,f"L{line(n)}"))
                    creations += 1
                    c = call_candidate(owner,"<constructor>",None,argument_count(n),m,mode="instance")
                    if c:
                        out.edges.append(Edge(m.id,c.id,"calls","INFERRED",f.file,True,f"L{line(n)}"))
                        constructor_calls += 1
                continue
            if n.type!="invocation_expression":
                continue
            callee = field(n,"function")
            owner, name, arity, mode = None,"",None,None
            if callee is not None and callee.type in {"identifier","generic_name"}:
                name,arity = name_arity(callee)
                if name not in names and name not in fields[f.id] and not complex_scope:
                    owner = f.id
            elif callee is not None and callee.type=="member_access_expression":
                receiver, member = field(callee,"expression"),field(callee,"name")
                name,arity = name_arity(member)
                receiver_text = text(receiver)
                if receiver_text=="this":
                    owner,mode = f.id,"instance"
                elif receiver is not None and receiver.type=="member_access_expression" and text(field(receiver,"expression"))=="this":
                    field_types = fields[f.id].get(text(field(receiver,"name")),[])
                    if len(field_types)==1:
                        owner,mode = resolve_type(field_types[0][0],field_types[0][1]),"instance"
                elif receiver is not None and receiver.type=="identifier" and not complex_scope:
                    if receiver_text in names:
                        bindings = names[receiver_text]
                        if len(bindings)==1 and bindings[0][1]<n.start_byte:
                            owner,mode = resolve_type(bindings[0][0],f,m),"instance"
                    elif receiver_text in fields[f.id]:
                        field_types = fields[f.id][receiver_text]
                        if len(field_types)==1:
                            owner,mode = resolve_type(field_types[0][0],field_types[0][1]),"instance"
                    elif receiver_text not in member_names:
                        owner,mode = resolve_type(receiver_text,f,m),"static"
                elif receiver is not None and receiver.type=="generic_name" and not complex_scope:
                    owner,mode = resolve_type(receiver_text,f,m),"static"
                # DI-shaped generic calls are hints, never confirmed framework bindings.
                if name in DI_NAMES and arity==2:
                    args = next((a for a in member.named_children if a.type=="type_argument_list"),None)
                    ids = [resolve_type(text(a),f,m) for a in args.named_children] if args else []
                    if len(ids)==2 and ids[0] in interfaces and ids[1] and ids[0]!=ids[1]:
                        out.edges.append(Edge(ids[0],ids[1],"registration_candidate","INFERRED",f.file,True,f"L{line(n)}"))
                        registrations += 1
            count = argument_count(n)
            candidate = call_candidate(owner,name,arity,count,m,mode)
            extension = False
            if candidate is None and mode=="instance" and name and not f.project.startswith("<ambiguous>"):
                candidate = extension_candidate(owner,name,arity,count,m)
                extension = candidate is not None
            if candidate and not f.project.startswith("<ambiguous>"):
                relation = "extension_call_candidate" if extension else "calls"
                out.edges.append(Edge(m.id,candidate.id,relation,"INFERRED",f.file,True,f"L{line(n)}"))
                inferred_calls += 1
                extension_calls += int(extension)
                generic_calls += int(arity is not None)
            else:
                unresolved_calls += 1

    for nid,path,lineno,kind,raw,project in context.views:
        # A qualified spelling is a candidate, not a Razor parse or runtime binding.
        candidates = {k for p in visible_projects(project) for k in type_index.get((p,raw),[])
                      if "." in raw and type_visible(k,project)}
        if len(candidates)==1:
            relation = "config_type_candidate" if kind=="config" else "razor_"+kind+"_candidate"
            out.edges.append(Edge(nid,next(iter(candidates)),relation,"INFERRED",path,True,f"L{lineno}" if lineno else None))
            if kind=="config":
                config_links += 1
            else:
                razor_links += 1

    return {"csharp_inferred_type_edges":relation_count,"csharp_unresolved_types":unresolved_types,
            "csharp_inferred_calls":inferred_calls,"csharp_unresolved_calls":unresolved_calls,
            "csharp_inferred_dispatch":dispatch_count,"csharp_creation_candidates":creations,
            "csharp_constructor_call_candidates":constructor_calls,"csharp_extension_call_candidates":extension_calls,
            "csharp_explicit_generic_call_candidates":generic_calls,"csharp_registration_candidates":registrations,
            "csharp_razor_directives":sum(v[3]!="config" for v in context.views),"csharp_razor_candidates":razor_links,
            "csharp_config_type_candidates":config_links}
