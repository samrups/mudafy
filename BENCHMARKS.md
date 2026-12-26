# Benchmark protocol

The unit suite checks implemented source and graph semantics and guardrails. It is not a calibrated production accuracy benchmark.

1. Python and C# synthetic source repositories with labelled known usage, duplicated bodies, legitimate duplication, dynamic lookup, circular imports and skewed structural metrics.
2. Adversarial fixtures: public exports, decorators, plugins, dependency injection, reflection, generated code, ambiguous module names, nested functions, malformed syntax, symlinks, partial source coverage and deep graphs.
3. Public Python and C# repositories pinned to immutable commits. Scan source directly; manually adjudicate a stratified sample of findings and nonfindings. Do not treat another tool's output as truth.
4. Measure precision, recall against adjudicated labels, uncertainty, unavailable-detector rate, execution time, memory and repeatability.
5. Validate interventions in an isolated disposable checkout with a clean baseline, build and required behavioural checks, external contract review and human approval.

No claim about production accuracy or savings is made in the alpha release.

C# alpha tests cover partial classes, project boundaries, overloaded methods, explicit field receivers, direct interface dispatch, shadowing, syntax failures, generated files and conditional directives. They are not a compiler equivalence or production accuracy benchmark.

The v0.4 test suite adds project-reference conditions and boundaries, generic arity, typed and shadowed receivers, nested partials, extension ambiguity, Razor/config/DI hints, XML rejection, source deletion and cache invalidation, corruption fallback, root isolation and byte-identical warm/cold reports. Cache reuse is measured by provider hits, not a claimed production speedup.
