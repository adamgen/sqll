"""The recorded baselines and the drift check of a run against them
(harness/bench.md, "Baseline"): results/s2/baseline.json (the S2 baseline:
the dialect benchmarks) and results/S6/bench-baseline.json (the templater
benchmarks of S6 T10).

recorded() returns each reason why a report cannot be a baseline: it must
be a full run of all tools on all benchmarks of one family of the
definitions (FAMILIES). combine() makes one baseline of the baselines of a
check; they must not have the same group, and must have the same tool
records. drift()
compares the stable data of a run with the baseline: the sqlfluff ref, the
tool versions and settings, the input records, and for each result its
benchmark and status (and, if both are valid, its work). It does not
compare timings ("Noise control"). A result, tool, or input that the
baseline does not have is a difference, so the check fails closed.
missing() is the check of a full run (the CI job bench-merge): it must have
the profile and each result of the baseline.
"""

from collections.abc import Mapping
from typing import Any

from ..paths import REPO_ROOT
from . import registry, report
from . import run as bench_run
from .inputs import SIZES
from .templaters import is_group
from .timer import VALID

BASELINE = REPO_ROOT / "results" / "s2" / "baseline.json"
TEMPLATER_BASELINE = REPO_ROOT / "results" / "S6" / "bench-baseline.json"
BASELINES = (BASELINE, TEMPLATER_BASELINE)
DIALECTS = "dialects"
TEMPLATERS = "templaters"
FAMILIES = (DIALECTS, TEMPLATERS)
PROFILE = "full"
# The fields of a result that give its benchmark.
BENCHMARK = ("command", "dialect", "size", "input")


def family(group: str) -> str:
    """Return the family of a group: TEMPLATERS or DIALECTS."""
    return TEMPLATERS if is_group(group) else DIALECTS


def groups_of(defs: Mapping[str, Any], name: str) -> list[str]:
    """Return the groups (dialects or templater groups) of a family."""
    return sorted(
        {b["dialect"] for b in defs["benchmarks"] if family(b["dialect"]) == name}
    )


def recorded(base: Mapping[str, Any], defs: Mapping[str, Any]) -> list[str]:
    """Return each error that stops this report from being a baseline: a
    schema error, a scope that is not all tools of the registry on all
    benchmarks of one family of the definitions, another profile or
    sqlfluff ref, a worktree with changes, or a result or input that is not
    complete."""
    errors = report.check(base)
    if errors:
        return [f"schema: {e}" for e in errors]
    dialects = base["scope"]["dialects"]
    name = family(dialects[0]) if dialects else DIALECTS
    want_scope = report.scope(
        registry.names(),
        groups_of(defs, name),
        report.ALL_COMMANDS,
        tuple(SIZES),
        None,
    )
    if base["scope"] != want_scope:
        errors.append(
            "the scope is not all tools of the registry on all benchmarks "
            f"of the {name} of the definitions: {base['scope']}"
        )
    if base["profile"] != PROFILE:
        errors.append(f"profile {base['profile']}, not {PROFILE}")
    if base["sqlfluff_ref"] != defs["sqlfluff_ref"]:
        errors.append(
            f"sqlfluff_ref {base['sqlfluff_ref']} is not that of the definitions"
        )
    if not base["harness"]["clean"]:
        errors.append("the harness worktree had changes")
    errors += bench_run.incomplete(base, defs)
    groups = set(want_scope["dialects"])
    want = sorted(b["id"] for b in defs["benchmarks"] if b["dialect"] in groups)
    for tool in base["scope"]["tools"]:
        have = sorted(r["id"] for r in base["results"] if r["tool"] == tool)
        if have != want:
            errors.append(f"{tool}: the benchmark ids are not those of the definitions")
    return errors


def combine(bases: list[tuple[str, Mapping[str, Any]]]) -> tuple[dict, list[str]]:
    """Return (one baseline, errors) of the (name, baseline) pairs of a
    check: the union of their inputs and results. Each must have the same
    sqlfluff ref and the same record of each tool, and no 2 may have the
    same group. Call it on baselines that recorded() accepts."""
    if not bases:
        raise ValueError("no baseline")
    first_name, first = bases[0]
    errors = []
    seen: dict[str, str] = {}
    inputs: dict[str, Any] = {}
    results: list[Any] = []
    for name, base in bases:
        if base["sqlfluff_ref"] != first["sqlfluff_ref"]:
            errors.append(f"{name}: the sqlfluff ref is not that of {first_name}")
        if base["tools"] != first["tools"]:
            errors.append(
                f"{name}: the tool versions or settings are not those of {first_name}"
            )
        for group in base["scope"]["dialects"]:
            if group in seen:
                errors.append(f"{name}: group {group} is also in {seen[group]}")
            seen[group] = name
        for key, record in base["inputs"].items():
            if inputs.setdefault(key, record) != record:
                errors.append(f"{name}: the record of input {key} differs")
        results += base["results"]
    merged = {
        "sqlfluff_ref": first["sqlfluff_ref"],
        "profile": first["profile"],
        "tools": first["tools"],
        "inputs": inputs,
        "results": results,
    }
    return merged, errors


def _key(r: Mapping[str, Any]) -> tuple[str, str]:
    return r["id"], r["tool"]


def drift(rep: Mapping[str, Any], base: Mapping[str, Any]) -> list[str]:
    """Return each difference of the stable data of rep from base. Call it
    on reports with no schema error."""
    errors = []
    if rep["sqlfluff_ref"] != base["sqlfluff_ref"]:
        errors.append(
            f"sqlfluff_ref {rep['sqlfluff_ref']}, baseline {base['sqlfluff_ref']}"
        )
    for tool, record in sorted(rep["tools"].items()):
        want = base["tools"].get(tool)
        if want is None:
            errors.append(f"tool {tool}: not in the baseline")
            continue
        if record["version"] != want["version"]:
            errors.append(
                f"tool {tool}: version {record['version']}, baseline {want['version']}"
            )
        if record["settings"] != want["settings"]:
            errors.append(f"tool {tool}: the settings are not those of the baseline")
    for name, record in sorted(rep["inputs"].items()):
        want = base["inputs"].get(name)
        if want != record:
            errors.append(f"input {name}: {record}, baseline {want}")
    by_key = {_key(r): r for r in base["results"]}
    for r in sorted(rep["results"], key=_key):
        b = by_key.get(_key(r))
        where = f"{r['tool']} {r['id']}"
        if b is None:
            errors.append(f"{where}: no result in the baseline")
            continue
        for field in BENCHMARK:
            if r[field] != b[field]:
                errors.append(f"{where}: {field} {r[field]!r}, baseline {b[field]!r}")
        if r["status"] != b["status"]:
            errors.append(
                f"{where}: status {r['status']} ({r['reason']}), baseline "
                f"{b['status']} ({b['reason']})"
            )
        elif r["status"] == VALID and r["work"] != b["work"]:
            errors.append(f"{where}: work {r['work']}, baseline {b['work']}")
    return errors


def missing(rep: Mapping[str, Any], base: Mapping[str, Any]) -> list[str]:
    """Return each reason why rep is not a run of all benchmarks of base:
    another profile, or a result of base that rep does not have."""
    errors = []
    if rep["profile"] != base["profile"]:
        errors.append(f"profile {rep['profile']}, baseline {base['profile']}")
    have = {_key(r) for r in rep["results"]}
    lost = sorted(
        f"{t} {i}" for i, t in map(_key, base["results"]) if (i, t) not in have
    )
    if lost:
        errors.append(
            f"no result for {len(lost)} results of the baseline: {bench_run.few(lost)}"
        )
    return errors
