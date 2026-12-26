"""Stable output artifacts; write no source code and never run input commands."""
from dataclasses import asdict
import json
from pathlib import Path
import tempfile
from . import __version__

def atomic_write(path: Path, content: str):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(content)
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)

def dump(path, obj):
    atomic_write(path, json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n")

def render(report):
    counts = report["counts"]
    lines = ["# Mudafy Lean assessment", "",
             "These are investigation hypotheses, not confirmed waste or permission to delete code.", "",
             f"Input: {report['input_sha256']}", "",
             f"Nodes: {counts['nodes']} · Edges: {counts['edges']} · Hypotheses: {counts['findings']}", "",
             "## Coverage and limitations", ""]
    inventory = report.get("inventory", {})
    lines += [f"- Parsed Python files: {inventory.get('python_parsed', 0)}", f"- Parsed C# files: {inventory.get('csharp_parsed', 0)}", f"- Unsupported source files: {inventory.get('unsupported_source_counts', {})}"]
    lines += ["- " + w for w in report["warnings"]]
    lines += ["", "## Unavailable detectors", ""]
    lines += [f"- {key}: {reason}" for key, reason in report["unavailable"].items()] or ["- None"]
    for principle in ("muda", "mura", "muri"):
        lines += ["", "## " + principle.title(), ""]
        findings = [f for f in report["findings"] if f["principle"] == principle]
        if not findings:
            lines += ["No hypotheses emitted; this is not proof of absence of waste."]
        for f in findings:
            lines += [f"### {f['id']}", "", f["observation"], "", f["hypothesis"],
                      "", "Subjects: " + ", ".join(f["subject"]), "",
                      "Counter-evidence to investigate:", *("- " + c for c in f["counter_evidence"]), ""]
    lines += ["", "## Correlated hypotheses", ""]
    for h in report.get("correlated_hypotheses", []):
        lines += [f"- {h['source_file']}: {h['change_commits']} change commits; {h['hypothesis']}"]
    if not report.get("correlated_hypotheses"):
        lines.append("No correlations emitted; Git evidence may be absent.")
    return "\n".join(lines) + "\n"

def write_report(out, graph, findings, unavailable, digest, settings, history=None, hypotheses=None, *, inventory=None):
    out.mkdir(parents=True, exist_ok=True)
    report = {"schema_version": "4.0", "tool_version": __version__, "provider": graph.provider,
              "input_sha256": digest, "configuration": settings,
              "counts": {"nodes": len(graph.nodes), "edges": len(graph.edges), "findings": len(findings)},
              "warnings": graph.warnings, "unavailable": unavailable,
              "findings": [f.to_dict() for f in findings],
              "git_evidence": history, "correlated_hypotheses": hypotheses or [], "inventory": inventory or {}}
    dump(out / "evidence.json", {"schema_version":"4.0", "provider":graph.provider, "input_sha256":digest,
        "coverage":graph.coverage, "inventory":inventory or {}, "nodes":[asdict(n) for n in sorted(graph.nodes.values(), key=lambda n:n.id)],
        "edges":[asdict(e) for e in sorted(graph.edges,key=lambda e:(e.source,e.target,e.relation,e.location or "",e.confidence))]})
    dump(out / "manifest.json", {"schema_version":"4.0","tool_version":__version__,"input_sha256":digest,"inventory":inventory or {}})
    dump(out / "findings.json", report)
    atomic_write(out / "LEAN_REPORT.md", render(report))
    return report
