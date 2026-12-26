"""Resolve only constrained C# syntax candidates; all links are INFERRED."""
from collections import defaultdict
from dataclasses import dataclass
import re
from ..model import Edge
from ..providers.tree_sitter import field, line, text, walk

DYNAMIC = {"GetMethod", "GetMethods", "GetType", "Invoke", "CreateInstance", "dynamic",
           "AddTransient", "AddScoped", "AddSingleton", "Assembly", "Activator"}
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

def resolve_csharp(context):
    out,types,methods = context.out,context.types,context.methods
    type_index,method_index,fields,file_usings = context.type_index,context.method_index,context.fields,context.file_usings
    # Pass 3: conservative candidate resolution. No compilation, no guessing on ties.
    def resolve_type(raw, context):
        name = re.sub(r"\s+", "", raw)
        # Generic and alias binding require full C# semantics; leave unresolved here.
        if file_usings[context.file] is None or not name or not re.fullmatch(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*",name) or context.project.startswith("<ambiguous>"):
            return None
        possible = {name}
        if context.namespace:
            possible.add(context.namespace + "." + name)
        if "." not in name:
            possible.update(u + "." + name for u in file_usings[context.file])
        candidates = {nid for q in possible for nid in type_index.get((context.project,q),[])}
        return next(iter(candidates)) if len(candidates)==1 else None
    relation_count, unresolved_types, unresolved_calls, inferred_calls, dispatch_count = 0,0,0,0,0
    by_owner = defaultdict(list)
    for method in methods:
        by_owner[method.owner.id].append(method)
    interfaces = {n.id for n in out.nodes.values() if n.metadata.get("declaration_kind")=="interface_declaration"}
    for f in types:
        base_list = next((n for n in f.syntax.named_children if n.type=="base_list"),None)
        if base_list is None:
            continue
        for parent in base_list.named_children:
            target = resolve_type(text(parent), f)
            if not target or target == f.id:
                unresolved_types += 1
                continue
            relation = "implements" if target in interfaces and f.id not in interfaces else "inherits"
            out.edges.append(Edge(f.id,target,relation,"INFERRED",f.file,True,f"L{line(parent)}"))
            relation_count += 1
            if relation != "implements":
                continue
            # Direct declarations only; matching names and parameter text do not
            # prove runtime dispatch. Explicit interface names are checked.
            interface_methods = [m for m in by_owner[target] if m.syntax.type=="method_declaration"]
            for im in interface_methods:
                candidates = [m for m in method_index.get((f.id,im.name),[]) if m.params==im.params and m.arity==im.arity
                              and ((m.explicit_interface and resolve_type(m.explicit_interface,m.owner)==target)
                                   or (not m.explicit_interface and any(c.type=="modifier" and text(c)=="public" for c in m.syntax.named_children)))
                              and text(field(m.syntax,"returns")) == text(field(im.syntax,"returns"))]
                if len(candidates)==1:
                    out.edges.append(Edge(im.id,candidates[0].id,"dispatches_to","INFERRED",f.file,True,f"L{line(parent)}"))
                    dispatch_count += 1
    for m in methods:
        if m.body is None:
            continue
        bound_names = {text(field(p,"name")) for p in (field(m.syntax,"parameters").named_children if field(m.syntax,"parameters") else []) if p.type=="parameter"}
        bound_names.update(text(field(n,"name")) for n in walk(m.body,stop=NESTED_EXEC) if n.type in {"variable_declarator","local_function_statement","parameter"})
        for n in walk(m.body,stop=NESTED_EXEC):
            if n.type=="identifier" and text(n) in DYNAMIC:
                out.dynamic_signals.append({"file":m.owner.file,"line":line(n),"language":"csharp"})
            if n.type != "invocation_expression":
                continue
            callee = field(n,"function")
            if callee is None:
                unresolved_calls += 1
                continue
            owner, name = None,""
            if callee.type=="identifier":
                name = text(callee)
                if name not in bound_names:
                    owner = m.owner.id
            elif callee.type=="member_access_expression":
                receiver, member = field(callee,"expression"),field(callee,"name")
                if member is not None and member.type=="identifier":
                    name = text(member)
                    if text(receiver)=="this":
                        owner = m.owner.id
                    elif receiver is not None and receiver.type=="member_access_expression" and text(field(receiver,"expression"))=="this":
                        receiver_name = text(field(receiver,"name"))
                        field_types = fields[m.owner.id].get(receiver_name,set())
                        if len(field_types)==1:
                            owner = resolve_type(next(iter(field_types)),m.owner)
            candidates = [c for c in method_index.get((owner,name),[]) if not c.explicit_interface and c.arity==0]
            # If a generic overload exists, or more than one ordinary candidate,
            # we leave the call unresolved rather than selecting by spelling.
            all_candidates = method_index.get((owner,name),[])
            arguments = field(n,"arguments")
            arg_count = sum(a.type=="argument" for a in arguments.named_children) if arguments else -1
            if (len(candidates)==1 and len(all_candidates)==1 and arg_count==len(candidates[0].params)
                    and not m.owner.project.startswith("<ambiguous>")):
                out.edges.append(Edge(m.id,candidates[0].id,"calls","INFERRED",m.owner.file,True,f"L{line(n)}"))
                inferred_calls += 1
            else:
                unresolved_calls += 1
    return {"csharp_inferred_type_edges":relation_count,"csharp_unresolved_types":unresolved_types,
            "csharp_inferred_calls":inferred_calls,"csharp_unresolved_calls":unresolved_calls,
            "csharp_inferred_dispatch":dispatch_count}
