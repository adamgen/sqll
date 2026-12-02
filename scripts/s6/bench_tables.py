#!/usr/bin/env python3
"""The tables of the templater benchmark baseline in status/S6.md.

T10 (goal of the task: each templater benchmark measures sqlfluff, sqruff,
and sqll on the same input; sqll is faster than sqlfluff on each and not
slower than sqruff on any, and a slower benchmark has its reason) of S6
(templater parity: sqll passes 100% of the placeholder and Python
format-string templater fixtures that do not need a Python runtime).

tables() makes the text from results/S6/bench-baseline.json. The status
file has this text between BEGIN and END; harness/tests/test_s6_bench.py
compares them. To write the text again after a new baseline:

    uv run --frozen --project harness python scripts/s6/bench_tables.py

A time is the sum of the median times of the valid benchmarks of the row.
A tool with fewer valid benchmarks has a smaller sum, so the pair table
compares 2 tools only on the benchmarks where the 2 are valid.
"""

import sys
from collections.abc import Mapping
from itertools import combinations
from pathlib import Path
from typing import Any

from sqll_harness.bench import baseline, report
from sqll_harness.bench.inputs import SIZES
from sqll_harness.bench.timer import STATUSES, VALID
from sqll_harness.paths import REPO_ROOT

STATUS_FILE = REPO_ROOT / "status" / "S6.md"
BEGIN = "<!-- The tables of results/S6/bench-baseline.json: begin -->"
END = "<!-- The tables of results/S6/bench-baseline.json: end -->"
COMMANDS = ("parse", "lint", "fix")
# A row of the reason table lists its benchmarks if it has no more than this.
LIST_LIMIT = 9
NO_TIME = "no time"


def _row(cells: list[Any]) -> str:
    return "| " + " | ".join(str(c) for c in cells) + " |"


def _table(head: list[str], rows: list[list[Any]]) -> list[str]:
    return [_row(head), "|" + "---|" * len(head), *(_row(r) for r in rows)]


def _sum(results: list[Mapping], key: str) -> float:
    return sum(r["stats"][key]["median"] for r in results if r["status"] == VALID)


def _counts(results: list[Mapping]) -> list[int]:
    return [sum(r["status"] == s for r in results) for s in STATUSES]


def _name(rep: Mapping, tool: str) -> str:
    return f"{tool} {rep['tools'][tool]['version']}"


def _times(results: list[Mapping]) -> list[str]:
    """The wall and CPU time cells. A row with no valid result has no time."""
    if not any(r["status"] == VALID for r in results):
        return [NO_TIME, NO_TIME]
    return [f"{_sum(results, 'wall_s'):.3f}", f"{_sum(results, 'cpu_s'):.3f}"]


def _status_head() -> list[str]:
    return [s.capitalize() for s in STATUSES]


def tool_rows(rep: Mapping) -> list[str]:
    """One row for each tool: the count of each status and the times."""
    rows = []
    for tool in rep["scope"]["tools"]:
        mine = [r for r in rep["results"] if r["tool"] == tool]
        rows.append([_name(rep, tool), len(mine), *_counts(mine), *_times(mine)])
    head = ["Tool", "Benchmarks", *_status_head(), "Wall time (s)", "CPU time (s)"]
    return _table(head, rows)


def tool_table(rep: Mapping, tool: str) -> list[str]:
    """The table of one tool: a row for each command and size."""
    rows = []
    for command in COMMANDS:
        for size in SIZES:
            mine = [
                r
                for r in rep["results"]
                if (r["tool"], r["command"], r["size"]) == (tool, command, size)
            ]
            rows.append([command, size, *_counts(mine), *_times(mine)])
    head = ["Command", "Size", *_status_head(), "Wall time (s)", "CPU time (s)"]
    return _table(head, rows)


def pair_rows(rep: Mapping) -> list[str]:
    """One row for each pair of tools: the sums over the benchmarks where
    the 2 tools are valid, and the ratio of the sums."""
    by_key = {(r["tool"], r["id"]): r for r in rep["results"]}
    ids = sorted({r["id"] for r in rep["results"]})
    rows = []
    for a, b in combinations(rep["scope"]["tools"], 2):
        both = [
            i
            for i in ids
            if by_key[(a, i)]["status"] == VALID and by_key[(b, i)]["status"] == VALID
        ]
        wall_a = _sum([by_key[(a, i)] for i in both], "wall_s")
        wall_b = _sum([by_key[(b, i)] for i in both], "wall_s")
        names = f"{_name(rep, a)} / {_name(rep, b)}"
        if both and wall_b:
            times, ratio = f"{wall_a:.3f} / {wall_b:.3f}", f"{wall_a / wall_b:.3f}"
        else:
            times, ratio = NO_TIME, "no pair"
        rows.append([names, len(both), times, ratio])
    head = ["Tools", "Benchmarks", "Wall time (s)", "Wall time ratio"]
    return _table(head, rows)


def _benchmarks(results: list[Mapping]) -> str:
    """The benchmarks of a reason row: the list, or the commands, groups,
    and sizes if the row has each combination of them."""
    ids = sorted(r["id"] for r in results)
    if len(ids) <= LIST_LIMIT:
        return ", ".join(f"`{i}`" for i in ids)
    commands = [c for c in COMMANDS if any(r["command"] == c for r in results)]
    groups = sorted({r["dialect"] for r in results})
    sizes = [s for s in SIZES if any(r["size"] == s for r in results)]
    product = sorted(f"{c}/{g}/{s}" for c in commands for g in groups for s in sizes)
    if product != ids:
        return ", ".join(f"`{i}`" for i in ids)
    names = ", ".join(f"`{g}`" for g in groups)
    return (
        f"{len(ids)}: {', '.join(commands)}; {', '.join(sizes)}; "
        f"{len(groups)} groups ({names})"
    )


def reason_rows(rep: Mapping) -> list[str]:
    """One row for each tool, status, and reason of the results that are
    not valid, with the full reason."""
    found: dict[tuple[str, str, str], list[Mapping]] = {}
    for r in rep["results"]:
        if r["status"] != VALID:
            key = (r["tool"], r["status"], r["reason"].replace("|", "\\|"))
            found.setdefault(key, []).append(r)
    rows = [[*key, _benchmarks(results)] for key, results in sorted(found.items())]
    if not rows:
        return ["Each result is `valid`."]
    return _table(["Tool", "Status", "Reason", "Benchmarks"], rows)


def tables(rep: Mapping) -> str:
    """Return the text of the tables of a templater baseline."""
    count = len({r["id"] for r in rep["results"]})
    groups = len(rep["scope"]["dialects"])
    out = [BEGIN, "", f"Each tool (the {count} templater benchmarks):", ""]
    out += tool_rows(rep)
    for tool in rep["scope"]["tools"]:
        title = f"{_name(rep, tool)}, for each command and size ({groups} groups):"
        out += ["", title, ""]
        out += tool_table(rep, tool)
    out += ["", "Pairs: the sums of the benchmarks where the 2 tools are `valid`.", ""]
    out += pair_rows(rep)
    out += ["", "Results that are not `valid`, with the reason of each:", ""]
    out += reason_rows(rep)
    out += ["", END]
    return "\n".join(out)


def in_status(text: str) -> str | None:
    """Return the text of the tables in a status file, or None."""
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        return None
    return text[text.index(BEGIN) : text.index(END) + len(END)]


def main(path: Path = STATUS_FILE) -> int:
    rep = report.load(baseline.TEMPLATER_BASELINE)
    text = path.read_text(encoding="utf8")
    old = in_status(text)
    if old is None:
        print(f"error: {path} does not have the 2 marks of the tables", file=sys.stderr)
        return 2
    path.write_text(text.replace(old, tables(rep)), encoding="utf8")
    print(f"wrote the tables of {baseline.TEMPLATER_BASELINE} to {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
