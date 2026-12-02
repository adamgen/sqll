"""The G3 check of the templater benchmarks (S6 T10; harness/bench.md,
"Templater benchmarks").

For each templater benchmark of a report where sqll is supported, sqll must
be valid, faster than sqlfluff (G3.4), and not slower than sqruff (G3.5),
or the benchmark must have a recorded reason in results/S6/bench-slower.txt
(G3.6). "Slower than sqruff" uses the noise limit of "bench compare"
(compare.metric). If one of the 2 results has fewer than MIN_RUNS timed
runs (the smoke profile: 1 run), the limit is at least ONE_RUN_LIMIT: a
report with 1 timed run has more noise (harness/bench.md, "Slowdowns"). A
result of sqll that is unsupported (no templater in sqll, or a rule that
sqll does not have) is not compared. A comparison with a tool that is not
valid is skipped (harness/bench.md, "Validity").

The reasons file fails closed: each entry needs a reason, must be a
templater benchmark, and must not be a benchmark of the report that sqll
does not run with a valid result (such a benchmark has no sqll time, so it
is not slower).
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .. import known_failures
from ..paths import REPO_ROOT
from .compare import FASTER, SAME, SLOWER, metric
from .timer import PROFILES, UNSUPPORTED, VALID

REASONS = REPO_ROOT / "results" / "S6" / "bench-slower.txt"
TOOL = "sqll"
FASTER_THAN = "sqlfluff"
NOT_SLOWER_THAN = "sqruff"
# The smallest count of timed runs of the full profile.
MIN_RUNS = PROFILES["full"].min_runs
# The noise limit of a comparison with fewer timed runs. Measured: 2 smoke
# runs of the same tools in sequence gave wall time ratios up to 2.18
# (harness/bench.md, "Slowdowns").
ONE_RUN_LIMIT = 1.18


class GateError(Exception):
    """The reasons file is not valid."""


@dataclass
class GateResult:
    errors: list[str] = field(default_factory=list)
    compared: list[str] = field(default_factory=list)
    not_compared: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def load_reasons(path: Path) -> dict[str, str]:
    """Return {benchmark id: reason}. GateError for an entry with no reason."""
    try:
        entries = known_failures.parse(path.read_text(encoding="utf8"), str(path))
    except known_failures.KnownFailuresError as exc:
        raise GateError(str(exc)) from None
    empty = [i for i, reason in entries.items() if not reason]
    if empty:
        raise GateError(f"{path}: no reason for {', '.join(empty)}")
    return entries


def _median(r: Mapping[str, Any]) -> float:
    return r["stats"]["wall_s"]["median"]


def check(
    rep: Mapping[str, Any], defs: Mapping[str, Any], reasons: Mapping[str, str]
) -> GateResult:
    """Return the result of the check of a report with no schema error."""
    out = GateResult()
    ids = {b["id"] for b in defs.get("templater_benchmarks", [])}
    for bench_id in sorted(set(reasons) - ids):
        out.errors.append(f"{bench_id}: a reason, but not a templater benchmark")
    by_key = {(r["tool"], r["id"]): r for r in rep["results"]}
    mine = [r for r in rep["results"] if r["tool"] == TOOL and r["id"] in ids]
    if not mine:
        out.errors.append(f"the report has no templater benchmark of {TOOL}")
    for r in mine:
        bench_id = r["id"]
        if bench_id in reasons and r["status"] != VALID:
            out.errors.append(
                f"{bench_id}: a reason, but {TOOL} has no valid result of it "
                f"({r['status']}), so it is not slower"
            )
        if r["status"] == UNSUPPORTED:
            out.not_compared.append(f"{bench_id}: {r['reason']}")
            continue
        if r["status"] != VALID:
            out.errors.append(
                f"{bench_id}: {TOOL} runs it, but its status is {r['status']}: "
                f"{r['reason']}"
            )
            continue
        out.compared.append(bench_id)
        _faster(out, bench_id, r, by_key.get((FASTER_THAN, bench_id)))
        _not_slower(out, bench_id, r, by_key.get((NOT_SLOWER_THAN, bench_id)), reasons)
    return out


def _faster(out: GateResult, bench_id: str, r, other) -> None:
    if other is None:
        out.errors.append(f"{bench_id}: the report has no {FASTER_THAN} result")
    elif other["status"] != VALID:
        out.notes.append(f"{bench_id}: {FASTER_THAN} is {other['status']}; skipped")
    elif _median(r) >= _median(other):
        out.errors.append(
            f"{bench_id}: {TOOL} {_median(r):.4f} s is not faster than "
            f"{FASTER_THAN} {_median(other):.4f} s (G3.4)"
        )


def _not_slower(out: GateResult, bench_id: str, r, other, reasons) -> None:
    if other is None:
        out.errors.append(f"{bench_id}: the report has no {NOT_SLOWER_THAN} result")
        return
    if other["status"] != VALID:
        out.notes.append(f"{bench_id}: {NOT_SLOWER_THAN} is {other['status']}; skipped")
        return
    m = slower_than(other["stats"]["wall_s"], r["stats"]["wall_s"])
    if m["change"] != SLOWER:
        if bench_id in reasons:
            out.notes.append(
                f"{bench_id}: a recorded reason, but {TOOL} is not slower than "
                f"{NOT_SLOWER_THAN} in this report (ratio {m['ratio']}, limit "
                f"{m['limit']})"
            )
        return
    text = (
        f"{bench_id}: {TOOL} {m['new']:.4f} s is slower than {NOT_SLOWER_THAN} "
        f"{m['base']:.4f} s (ratio {m['ratio']}, limit {m['limit']})"
    )
    if bench_id in reasons:
        out.notes.append(f"{text}; recorded reason: {reasons[bench_id]}")
    else:
        out.errors.append(f"{text} and has no recorded reason (G3.5, G3.6)")


def slower_than(base: Mapping[str, Any], new: Mapping[str, Any]) -> dict:
    """Return the wall time metric of "bench compare" for 2 valid results
    (new / base). If one of them has fewer than MIN_RUNS timed runs, the
    limit is at least ONE_RUN_LIMIT, and "change" follows the new limit."""
    m = metric("wall", base, new)
    if min(base["n"], new["n"]) >= MIN_RUNS or m["ratio"] is None:
        return m
    limit = max(m["limit"], ONE_RUN_LIMIT)
    if m["ratio"] > 1 + limit:
        change = SLOWER
    elif m["ratio"] < 1 / (1 + limit):
        change = FASTER
    else:
        change = SAME
    return {**m, "limit": limit, "change": change}


def lines(result: GateResult) -> list[str]:
    out = [
        f"templater benchmarks of {TOOL}: {len(result.compared)} compared, "
        f"{len(result.not_compared)} not compared (unsupported)"
    ]
    by_reason: dict[str, int] = {}
    for line in result.not_compared:
        reason = line.split(": ", 1)[1]
        by_reason[reason] = by_reason.get(reason, 0) + 1
    out += [f"  not compared ({n}): {reason}" for reason, n in by_reason.items()]
    out += [f"  note: {line}" for line in result.notes]
    out += [f"  error: {line}" for line in result.errors]
    if result.ok:
        out.append("The G3 check of the templater benchmarks passes.")
    else:
        out.append(f"FAIL: {len(result.errors)} errors (G3).")
    return out
