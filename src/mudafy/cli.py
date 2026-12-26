"""Local-first command line."""
import argparse
import json
import math
from pathlib import Path
import sys
import subprocess
from . import __version__
from .source import scan_repository
from .lean import diagnose_source
from .analysis import diagnose
from .csharp_analysis import diagnose_csharp
from .report import write_report
from .economics import blocked_time
from .git_evidence import churn
from .diagnosis import correlate

def parser():
    p = argparse.ArgumentParser(prog="mudafy", description="Evidence-first Lean engineering intelligence")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("scan", help="Analyse repository source directly")
    s.add_argument("repository", nargs="?", type=Path, default=Path("."))
    s.add_argument("--out", type=Path, default=Path("mudafy-out"))
    s.add_argument("--max-file-bytes", type=int, default=2000000)
    s.add_argument("--complexity-threshold", type=int, default=12)
    s.add_argument("--duplicate-min-statements", type=int, default=3)
    s.add_argument("--fan-threshold", type=int, default=8)
    s.add_argument("--imbalance-ratio", type=float, default=3.0)
    s.add_argument("--cache", action="store_true", help="Reuse unchanged language cohorts in the dedicated output directory")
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
            if not math.isfinite(args.imbalance_ratio):
                raise ValueError("imbalance ratio must be finite")
            out = args.out
            snapshot = scan_repository(args.repository, max_file_bytes=args.max_file_bytes, output_dir=out,
                                       cache_dir=out / ".cache" if args.cache else None)
            graph = snapshot.graph
            findings, unavailable = diagnose(graph, fan_threshold=args.fan_threshold,
                                             imbalance_ratio=args.imbalance_ratio)
            native_findings, native_unavailable = diagnose_source(snapshot,
                complexity_threshold=args.complexity_threshold,
                duplicate_min_statements=args.duplicate_min_statements,
                imbalance_ratio=args.imbalance_ratio)
            cs_findings, cs_unavailable = diagnose_csharp(graph, fan_threshold=args.fan_threshold, imbalance_ratio=args.imbalance_ratio)
            unavailable.update(cs_unavailable)
            findings = sorted(findings + native_findings + cs_findings, key=lambda f: (f.principle,f.detector,f.id))
            unavailable.update(native_unavailable)
            history = churn(args.repository, args.max_commits) if args.git_history else None
            hypotheses = correlate(graph, findings, history)
            write_report(out, graph, findings, unavailable, snapshot.digest,
                         {"fan_threshold": args.fan_threshold, "complexity_threshold": args.complexity_threshold,
                          "duplicate_min_statements": args.duplicate_min_statements,
                          "max_file_bytes": args.max_file_bytes, "imbalance_ratio": args.imbalance_ratio,
                          "git_history": args.git_history, "max_commits": args.max_commits},
                         history, hypotheses, inventory=snapshot.inventory)
            if snapshot.cache_stats is not None:
                print("Cache: " + json.dumps(snapshot.cache_stats, sort_keys=True))
            print(f"{len(findings)} hypotheses; {len(unavailable)} unavailable detectors. See {args.out / 'LEAN_REPORT.md'}")
        elif args.command == "economics":
            print(json.dumps(blocked_time(args.runs_per_day, args.minutes, args.people,
                                          args.working_days, args.hourly_rate, args.currency), indent=2))
        else:
            report = json.loads(args.report.read_text(encoding="utf-8"))
            if report.get("schema_version") not in {"1.0", "2.0", "3.0", "4.0"}:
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
