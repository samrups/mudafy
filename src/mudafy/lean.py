"""Source-level Lean detectors: observations, not removal recommendations."""
from collections import defaultdict
from statistics import median
from .model import finding

def diagnose_source(snapshot, *, complexity_threshold=12, duplicate_min_statements=3, imbalance_ratio=3.0):
    if complexity_threshold < 2 or duplicate_min_statements < 1 or imbalance_ratio <= 1:
        raise ValueError("Invalid source detector thresholds")
    findings, unavailable = [], {}
    # Test code has different conventions; exclude from these production cohorts.
    functions = [f for f in snapshot.functions if not f.test_file]
    if not functions:
        for key in ("MUDA-002","MUDA-003","MURA-002","MURI-004"):
            unavailable[key] = "No parsed non-test Python functions."
        return findings, unavailable
    inv = snapshot.inventory
    if inv["errors"] or inv["skipped"] or inv["unsupported_source_counts"] or snapshot.dynamic_signals:
        unavailable["MUDA-002"] = "Incomplete language coverage or dynamic lookup signals; no negative usage conclusions."
    else:
        for f in functions:
            if (f.module_level and f.name.startswith("_") and not f.name.startswith("__")
                    and not f.decorated and f.name not in snapshot.reference_names):
                findings.append(finding("muda", "MUDA-002", [f.id],
                    "Private module-level function name has no recorded lexical reference in parsed Python files.",
                    "Potential unused implementation requiring evidence review.",
                    {"source_file":f.file, "line":f.line, "name":f.name, "runtime_usage":"unknown"},
                    ("Configuration, external callers, generated code and indirect lookup may still use the function.",)))
    groups = defaultdict(list)
    for f in functions:
        if f.statements >= duplicate_min_statements and not f.decorated:
            groups[f.body_hash].append(f)
    for fingerprint, group in sorted(groups.items()):
        if len(group) > 1:
            findings.append(finding("muda","MUDA-003",[f.id for f in group],
                "Functions have identical parameter ASTs and executable body ASTs (excluding docstrings).",
                "Potential duplicated implementation; investigate whether sharing it is appropriate.",
                {"body_sha256":fingerprint,"occurrences":len(group),
                 "locations":[{"file":f.file,"line":f.line} for f in group]},
                ("Different scopes, contracts or intentional isolation may justify duplication.",)))
    # Compare aggregate branch score of modules containing functions.
    module_scores = defaultdict(int)
    for f in functions:
        module_scores[f.file] += f.branch_score
        if f.branch_score >= complexity_threshold:
            findings.append(finding("muri","MURI-004",[f.id],
                f"Function has structural branch score {f.branch_score}.",
                "Potential comprehension or testing burden.",
                {"branch_score":f.branch_score,"threshold":complexity_threshold,
                 "source_file":f.file,"line":f.line},
                ("Branch score is a structural proxy, not measured cognitive load or runtime cost.",)))
    ref = median(module_scores.values())
    if len(module_scores) < 4 or ref <= 0:
        unavailable["MURA-002"] = "Requires at least four non-test modules with parsed functions."
    else:
        for file, score in sorted(module_scores.items()):
            if score >= complexity_threshold and score >= ref * imbalance_ratio:
                findings.append(finding("mura","MURA-002",[f"module:{file}"],
                    "Module aggregate branch score is above the configured cohort comparison threshold.",
                    "Possible uneven distribution of responsibilities.",
                    {"score":score,"median":ref,"cohort_size":len(module_scores),"ratio_threshold":imbalance_ratio},
                    ("Module size, responsibility and domain complexity may justify variation.",)))
    return findings, unavailable
