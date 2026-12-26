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
            unavailable[key] = "No parsed non-test executable declarations."
        return findings, unavailable
    inv = snapshot.inventory
    python_functions = [f for f in functions if f.language == "python"]
    if not python_functions or "csharp" in inv["providers"] or inv["errors"] or inv["skipped"] or inv["unsupported_source_counts"] or snapshot.dynamic_signals:
        unavailable["MUDA-002"] = "Requires Python-only parsed function evidence without partial coverage or dynamic lookup signals; C# unused detection is not implemented."
    else:
        for f in python_functions:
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
            groups[(f.language,f.body_hash)].append(f)
    for (language,fingerprint), group in sorted(groups.items()):
        if len(group) > 1:
            findings.append(finding("muda","MUDA-003",[f.id for f in group],
                "Executable declarations have matching normalized syntax fingerprints.",
                "Potential duplicated implementation; investigate whether sharing it is appropriate.",
                {"language":language,"body_sha256":fingerprint,"occurrences":len(group),
                 "locations":[{"file":f.file,"line":f.line} for f in group]},
                ("Different scopes, contracts or intentional isolation may justify duplication.",)))
    # Compare aggregate branch score of modules containing functions.
    module_scores = defaultdict(int)
    for f in functions:
        module_scores[(f.language,f.file)] += f.branch_score
        if f.branch_score >= complexity_threshold:
            findings.append(finding("muri","MURI-004",[f.id],
                f"Function has structural branch score {f.branch_score}.",
                "Potential comprehension or testing burden.",
                {"language":f.language,"branch_score":f.branch_score,"threshold":complexity_threshold,
                 "source_file":f.file,"line":f.line},
                ("Branch score is a structural proxy, not measured cognitive load or runtime cost.",)))
    comparable = False
    for language in sorted({lang for lang,_ in module_scores}):
        scores = {file:score for (lang,file),score in module_scores.items() if lang==language}
        if len(scores)<4:
            continue
        comparable = True
        ref = median(scores.values())
        for file,score in sorted(scores.items()):
            if score >= complexity_threshold and score >= ref * imbalance_ratio:
                findings.append(finding("mura","MURA-002",[f"module:{file}"],
                    "Module aggregate branch score is above its language cohort threshold.",
                    "Possible uneven distribution of responsibilities.",
                    {"language":language,"score":score,"median":ref,"cohort_size":len(scores),"ratio_threshold":imbalance_ratio},
                    ("Module size, responsibility and domain complexity may justify variation.",)))
    if not comparable:
        unavailable["MURA-002"] = "Requires at least four non-test modules in a single language cohort."
    return findings, unavailable
