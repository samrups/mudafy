"""Local-first command line."""
import argparse
import json
import math
from pathlib import Path
import sys
import subprocess
from . import __version__
from .graphify import load_graph
from .analysis import diagnose
from .report import file_hash, write_report
from .economics import blocked_time
from .git_evidence import churn
from .diagnosis import correlate

def parser():
    p = argparse.ArgumentParser(prog="mudafy", description="Evidence-first Lean engineering intelligence")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("scan", help="Read an existing Graphify node-link graph")
    s.add_argument("repository", nargs="?", type=Path, default=Path("."))
    s.add_argument("--graph", type=Path, help="Defaults to REPOSITORY/graphify-out/graph.json")
    s.add_argument("--out", type=Path, default=Path("mudafy-out"))
    s.add_argument("--root", action="append", default=[], help="Declared entry point node ID; repeatable")
    s.add_argument("--fan-threshold", type=int, default=8)
    s.add_argument("--imbalance-ratio", type=float, default=3.0)
    s.add_argument("--git-history", action="store_true", help="Read recent non-merge Git commits")
    s.add_argument("--max-commits", type=int, default=100)
    e = sub.add_parser("explain", help="Inspect one recorded hypothesis")
    e.add_argument("id")
    e.add_argument("--report", type=Path, default=Path("mudafy-out/findings.json"))
    k = sub.add_parser("kaizen", help="Generate a non-executing improvement plan")
    k.add_argument("--report", type=Path, default=Path("mudafy-out/findings.json"))
    c = sub.add_parser("economics", help="Estimate theoretical blocked-time cost")
    for key in ("runs-per-day", "minutes", "people", "working-days", "hourly-rate"):
        c.add_argument("--" + key, type=float, required=True)
    c.add_argument("--currency", required=True)
    return p

def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "scan":
            path = args.graph or args.repository / "graphify-out" / "graph.json"
            if not math.isfinite(args.imbalance_ratio):
                raise ValueError("imbalance ratio must be finite")
            # Reject using the source graph as an output artifact.
            if path.resolve() in {(args.out / n).resolve() for n in ("findings.json", "LEAN_REPORT.md")}:
                raise ValueError("Output would overwrite the input graph")
            digest = file_hash(path)
            graph = load_graph(path)
            if digest != file_hash(path):
                raise ValueError("Graph changed during scan; retry with a stable export")
            graph.roots = set(args.root)
            graph.coverage = "user-declared; completeness unverified" if args.root else "unknown"
            findings, unavailable = diagnose(graph, fan_threshold=args.fan_threshold,
                                             imbalance_ratio=args.imbalance_ratio)
            history = churn(args.repository, args.max_commits) if args.git_history else None
            hypotheses = correlate(graph, findings, history)
            write_report(args.out, graph, findings, unavailable, digest,
                         {"roots": sorted(graph.roots), "fan_threshold": args.fan_threshold,
                          "imbalance_ratio": args.imbalance_ratio, "git_history": args.git_history,
                          "max_commits": args.max_commits}, history, hypotheses)
            print(f"{len(findings)} hypotheses; {len(unavailable)} unavailable detectors. See {args.out / 'LEAN_REPORT.md'}")
        elif args.command == "economics":
            print(json.dumps(blocked_time(args.runs_per_day, args.minutes, args.people,
                                          args.working_days, args.hourly_rate, args.currency), indent=2))
        else:
            report = json.loads(args.report.read_text(encoding="utf-8"))
            if report.get("schema_version") != "1.0":
                raise ValueError("Unsupported report schema")
            if args.command == "explain":
                match = next((f for f in report["findings"] if f["id"] == args.id), None)
                if match is None:
                    raise ValueError(f"Finding not found: {args.id}")
                print(json.dumps(match, indent=2))
            else:
                plan = [{"finding_id": f["id"], "hypothesis": f["hypothesis"],
                         "baseline": "Measure current relevant behaviour and maintenance burden.",
                         "investigate": f["counter_evidence"],
                         "intervention": "Propose one bounded change after confirming need.",
                         "validation": "Run agreed build, tests and behaviour checks in an isolated workspace.",
                         "decision": "pending human review", "measured_outcome": None} for f in report["findings"]]
                print(json.dumps({"status": "proposed", "experiments": plan}, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as exc:
        print(f"mudafy: {exc}", file=sys.stderr)
        return 2
