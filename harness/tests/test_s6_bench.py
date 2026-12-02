"""The baseline of the templater benchmarks in the status file.

T10 (goal of the task: each templater benchmark measures sqlfluff, sqruff,
and sqll on the same input; sqll is faster than sqlfluff on each and not
slower than sqruff on any, and a slower benchmark has its reason) of S6
(templater parity: sqll passes 100% of the placeholder and Python
format-string templater fixtures that do not need a Python runtime).

status/S6.md, "Templater benchmarks", has the facts of the controlled run
and the tables of results/S6/bench-baseline.json
(scripts/s6/bench_tables.py). tests/test_bench_templaters.py has the
checks of the baseline itself.
"""

import copy
import importlib.util
import re

from sqll_harness.bench import baseline, report
from sqll_harness.bench.timer import STATUSES, UNSUPPORTED, VALID
from sqll_harness.paths import REPO_ROOT


def _load_script(name: str):
    path = REPO_ROOT / "scripts" / "s6" / name
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bench_tables = _load_script("bench_tables.py")
STATUS_FILE = REPO_ROOT / "status" / "S6.md"
STATUS = STATUS_FILE.read_text(encoding="utf8")
BASE = report.load(baseline.TEMPLATER_BASELINE)
TOOLS = BASE["scope"]["tools"]
TABLES = bench_tables.tables(BASE)


def _section() -> str:
    text = STATUS[STATUS.index("\n## Templater benchmarks\n") :]
    end = text.find("\n## ", 1)
    return text if end < 0 else text[:end]


def _flat(text: str) -> str:
    return " ".join(text.split())


def test_status_has_the_tables_of_the_baseline():
    """The tables of the status file are those of the generator, made from
    the recorded baseline."""
    assert bench_tables.in_status(STATUS) == TABLES
    assert TABLES in _section()


def test_the_tables_have_a_table_for_each_tool():
    for tool in TOOLS:
        name = f"{tool} {BASE['tools'][tool]['version']}"
        assert f"\n{name}, for each command and size (13 groups):\n" in TABLES
        mine = [r for r in BASE["results"] if r["tool"] == tool]
        counts = " | ".join(str(sum(r["status"] == s for r in mine)) for s in STATUSES)
        assert f"\n| {name} | 117 | {counts} | " in TABLES
    assert TABLES.count("| Command | Size | Valid | Invalid |") == len(TOOLS) == 4
    assert "Each tool (the 117 templater benchmarks):" in TABLES


def test_each_result_that_is_not_valid_has_its_reason():
    found = [r for r in BASE["results"] if r["status"] != VALID]
    assert found
    for r in found:
        assert r["reason"]
        assert f"| {r['tool']} | {r['status']} | {r['reason']} | " in TABLES, r["id"]
    # The benchmark counts of the reason rows are those of the results.
    rows = re.findall(r"^\| [\w-]+ \| \w+ \| .* \| (.*) \|$", TABLES, re.MULTILINE)
    counted = 0
    for cell in rows:
        m = re.match(r"(\d+): ", cell)
        counted += int(m[1]) if m else cell.count("`") // 2
    assert counted == len(found)


def test_the_tables_have_no_time_of_sqll():
    """sqll does not run a templater benchmark: each sqll row has no time."""
    mine = [r for r in BASE["results"] if r["tool"] == "sqll"]
    assert {r["status"] for r in mine} == {UNSUPPORTED}
    name = f"sqll {BASE['tools']['sqll']['version']}"
    assert f"\n| {name} | 117 | 0 | 0 | 117 | 0 | no time | no time |\n" in TABLES
    table = TABLES.split(f"\n{name}, for each command and size (13 groups):\n\n")[1]
    rows = table.split("\n\n")[0].splitlines()[2:]
    assert len(rows) == 9
    for row in rows:
        assert row.endswith("| 0 | 0 | 13 | 0 | no time | no time |"), row
    pairs = [line for line in TABLES.splitlines() if f"/ {name} |" in line]
    pairs += [line for line in TABLES.splitlines() if f"| {name} / " in line]
    assert len(pairs) == 3
    for row in pairs:
        assert row.endswith("| 0 | no time | no pair |"), row


def test_a_changed_result_changes_the_tables():
    changed = copy.deepcopy(BASE)
    r = next(x for x in changed["results"] if x["status"] == VALID)
    r["status"], r["reason"], r["stats"] = "invalid", "invalid: a | b", None
    text = bench_tables.tables(changed)
    assert text != TABLES
    assert f"| {r['tool']} | invalid | invalid: a \\| b | `{r['id']}` |" in text
    assert bench_tables.in_status(STATUS.replace(bench_tables.END, "")) is None


def test_status_gives_the_facts_of_the_run():
    section = _flat(_section())
    machine = BASE["machine"]
    overhead = BASE["timer"]["overhead"]["stats"]["wall_s"]["median"]
    facts = [
        f"harness commit `{BASE['harness']['commit'][:7]}` "
        f"(`{BASE['harness']['commit']}`)",
        '`"clean": true` in the report',
        "exit code 0",
        "`flock /tmp/sqll-machine.lock`",
        "`docker run --network none`",
        f"Machine: {machine['cpu_model']}, {machine['cpu_count']} CPUs",
        f"Timer overhead (`/bin/true`): median {overhead * 1000:.1f} ms",
        "`scripts/bench --profile full`",
        f"sqlfluff {BASE['tools']['sqlfluff']['version']} "
        f"(commit `{BASE['sqlfluff_ref'][:8]}`)",
    ]
    for fact in facts:
        assert fact in section, fact
    assert BASE["harness"]["clean"] is True and BASE["profile"] == "full"
    assert re.search(r"The CI image `sqll-ci:[0-9a-f]{20}`", section)
