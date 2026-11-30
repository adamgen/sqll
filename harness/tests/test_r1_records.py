"""The records of R1 (first usable release: a released, installable sqll
binary that the human owner can run on real SQL projects now, and a release
process for each later version): the stone in STONES.md, the index row and
the approval of GitHub Releases in STATUS.md, the plan in status/R1.md, and
the design record docs/decisions/r1-release.md."""

import re

from sqll_harness.paths import REPO_ROOT

STONES = (REPO_ROOT / "STONES.md").read_text("utf8")
INDEX = (REPO_ROOT / "STATUS.md").read_text("utf8")
STATUS = (REPO_ROOT / "status" / "R1.md").read_text("utf8")
DESIGN = (REPO_ROOT / "docs" / "decisions" / "r1-release.md").read_text("utf8")
TASKS = [f"T{n}" for n in range(1, 15)]
STATES = ("Not started", "In work", "In review", "Done")
CHOICE = "Choice (2026-11-30, standing delegation)"
ITEMS = [
    "The lenient default and the strict option",
    "The per-file skip reasons",
    "The messages and the machine-readable fields",
    "The exit codes and the count of a skipped file",
    "The dialect tables for `cargo install --git`",
    "The targets and the musl speed check",
    "The version scheme and the release notes",
]
SKIP_REASONS = {"jinja", "noqa", "inline-config", "templater", "unsupported"}


def words(text: str) -> str:
    return " ".join(text.split())


def section(text: str, title: str) -> str:
    return text.split(f"\n## {title}\n", 1)[1].split("\n## ", 1)[0]


def rows(text: str) -> list[list[str]]:
    return [
        [c.strip() for c in line.strip().strip("|").split("|")]
        for line in text.splitlines()
        if line.startswith("| ") and not line.startswith("| ---")
    ]


def stone() -> str:
    return STONES.split("\n## R1. First usable release\n", 1)[1].split("\n## ", 1)[0]


def test_the_stone_needs_s4_and_has_the_date_and_6_exit_rules():
    body = stone()
    assert "\nNeeds: S4 (approved 2026-11-17). Start: 2026-11-30.\n" in body
    assert "highest priority and does not wait for S5" in words(body)
    assert len(re.findall(r"(?m)^- Exit: ", body)) == 6
    # R1 is the first stone: it has the highest priority.
    assert re.findall(r"(?m)^## (\w+)\. ", STONES)[0] == "R1"


def test_the_stone_quotes_the_request_of_the_human_owner():
    quoted = re.search(
        r'Request of the human owner \(2026-11-30[^)]*\): "(.+?)"', words(stone())
    )
    assert quoted, stone()
    request = words(
        re.sub(r"(?m)^> ?", "", section(STATUS, "Request of the human owner"))
    )
    assert quoted.group(1) in request
    assert request.startswith("Monday, 2026-11-30, the full text: We are on a Monday.")
    assert "be production and ready to use. There is a special milestone" in request
    assert request.split(" Approval of the human owner", 1)[0].endswith(
        "and you continue and do your great job."
    )


def test_the_index_has_the_row_and_the_approval_of_github_releases():
    (row,) = [line for line in INDEX.splitlines() if line.startswith("| R1 |")]
    cells = [c.strip() for c in row.strip("|").split("|")]
    assert cells[1] == "release"
    assert cells[2].startswith(
        "In work (track release: the track that does R1). R1 (first"
    )
    assert cells[3] == "[status/R1.md](status/R1.md)"
    text = words(INDEX)
    for part in (
        "Approval of the human owner (2026-11-30): GitHub Releases of sqll,",
        "a tag `v*` and a GitHub release with binaries and notes.",
        "The orchestrator can publish them.",
        "a registry (crates.io, PyPI, Homebrew, and others) still needs the human"
        " owner.",
    ):
        assert part in text, part


def test_the_status_file_has_the_plan_t1_to_t14_with_a_goal_and_a_state():
    table = rows(section(STATUS, "Tasks"))
    assert table[0] == ["Task", "Description", "Goal of the task", "State"]
    assert [r[0] for r in table[1:]] == TASKS
    for task, description, goal, state in table[1:]:
        assert description and goal, task
        assert state.startswith(STATES), (task, state)
    t1 = table[1]
    assert t1[2] == (
        "The stone, the track, the status file, and the design record of this"
        " stone are recorded and tested"
    )


def test_each_exit_rule_has_tasks_and_each_task_has_an_exit_rule():
    table = rows(section(STATUS, "Exit rules"))
    assert table[0] == ["Exit rule", "Tasks"]
    assert [r[0].split(".", 1)[0] for r in table[1:]] == [str(n) for n in range(1, 7)]
    seen = set()
    for _, tasks in table[1:]:
        names = [t.strip() for t in tasks.split(",")]
        assert names and set(names) <= set(TASKS), tasks
        seen.update(names)
    assert seen == set(TASKS[1:])


def test_the_status_file_has_the_start_data_with_the_commands():
    data = words(section(STATUS, "Start data"))
    for part in (
        "Main `821a799`",
        "scripts/build-sqll",
        "`$B rules`",
        "76 codes",
        "CP01, CP03, and CP04",
        "85 files, 58871770 bytes",
        "`crates/sqll_cli/src/lint/mod.rs:32`",
        "gh api repos/adamgen/sqll/releases --jq length`: 0",
    ):
        assert part in data, part


def test_the_design_record_has_each_item_with_its_options_and_choice():
    titles = re.findall(r"(?m)^## (\d+)\. (.+)$", DESIGN)
    assert titles == [(str(n), t) for n, t in enumerate(ITEMS, 1)]
    parts = re.split(r"(?m)^## \d+\. .+$", DESIGN)[1:]
    for title, part in zip(ITEMS, parts, strict=True):
        assert part.count(CHOICE) == 1, title
        assert "option" in part.lower(), title
    assert (
        "standing delegation of the human\nowner (CONSTITUTION.md, section 5)" in DESIGN
    )


def test_the_design_record_gives_the_strict_option_and_the_skip_reasons():
    strict = words(re.split(r"(?m)^## \d+\. .+$", DESIGN)[1])
    for part in ("`--strict`", "`SQLL_STRICT=1`", "`isolated_env`", "byte for byte"):
        assert part in strict, part
    skips = re.split(r"(?m)^## \d+\. .+$", DESIGN)[2]
    codes = {r[0].strip("`") for r in rows(skips)[1:]}
    assert codes == SKIP_REASONS
