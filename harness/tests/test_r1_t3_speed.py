"""Tests of the 2 speed records of HEAD against BASE of task T3 (goal of the
task: in the default mode, the default config `rules = all` lints with the
rules that sqll has and names each other selected rule; the strict mode does
not change) of R1 (first usable release: a released, installable sqll binary
that the human owner can run on real SQL projects now, and a release process
for each later version):

- results/S3b/speed/R1-T3.json: scripts/speed-check, the start and parse
  benchmarks.
- results/S5/speed/R1-T3.json: scripts/s5/speed, the lint and fix benchmarks
  with only the rules that sqll has.

The speed goal G3 (speed: no benchmark becomes slower without a reason;
CONSTITUTION.md) is the reason of the records. The tests make sure that the
2 records are of the binaries of the proof of the task, that no benchmark of
HEAD is slower than BASE, and that status/R1.md has the numbers of the
records."""

import importlib.machinery
import importlib.util
import json

from sqll_harness.paths import REPO_ROOT

TASK = "R1-T3"
BASE_COMMIT = "dc360b79b26025ab7e16aeabee2e9cca5adf59e1"
STATUS = (REPO_ROOT / "status" / "R1.md").read_text("utf8")


def load(name: str, rel: str):
    loader = importlib.machinery.SourceFileLoader(name, str(REPO_ROOT / rel))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


sc = load("r1_t3_speed_check", "scripts/speed-check")
sp = load("r1_t3_s5_speed", "scripts/s5/speed")
START_PARSE = json.loads(sc.task_file(TASK).read_text("utf8"))
LINT_FIX = json.loads(sp.label_file(TASK).read_text("utf8"))
MODE_SPEED = json.loads((REPO_ROOT / "results/R1/t3-mode-speed.json").read_text("utf8"))
FAIL_CLOSED = json.loads((REPO_ROOT / "results/R1/fail-closed.json").read_text("utf8"))


def words(text: str) -> str:
    return " ".join(text.split())


def t3_data() -> str:
    return words(STATUS.split("\n## T3 data\n", 1)[1].split("\n## ", 1)[0])


def test_each_record_is_the_summary_of_its_data(capsys):
    assert sc.main(["report", "--task", TASK, "--check"]) == 0
    assert "results/S3b/speed/R1-T3.json is up to date" in capsys.readouterr().out
    code = sp.main(["report", "--label", TASK, "--check"])
    assert "results/S5/speed/R1-T3.json is up to date" in capsys.readouterr().out
    assert code == LINT_FIX["summary"]["exit_code"]


def test_the_2_records_are_of_the_binaries_of_the_proof():
    # BASE is the main of the pull request, and its binary is the BASE
    # binary of the list of the fail-closed points. HEAD is the binary of
    # the record of the 2 modes.
    for record in (START_PARSE, LINT_FIX):
        assert record["base"]["commit"] == BASE_COMMIT
        assert record["base"]["binary_sha256"] == FAIL_CLOSED["base"]["build"]["sha256"]
        assert record["head"]["binary_sha256"] == MODE_SPEED["sqll"]["sha256"]
        assert record["head"]["version"] == MODE_SPEED["sqll"]["version"]
        assert record["summary"]["same_source"] is False
    for role in ("base", "head"):
        assert START_PARSE[role]["source_sha256"] == LINT_FIX[role]["source_sha256"], (
            role
        )
    assert START_PARSE["base"]["source_sha256"] != START_PARSE["head"]["source_sha256"]


def test_no_start_or_parse_benchmark_is_slower():
    summary = START_PARSE["summary"]
    assert summary["ok"] is True and summary["exit_code"] == 0
    slow = summary["slowdowns"]
    assert slow["benchmarks"] == len(summary["benchmarks"]) == 112
    assert slow["counts"]["slower"] == slow["counts"]["failure"] == 0
    assert slow["counts"]["not_valid"] == slow["counts"]["status"] == 0
    assert slow["slower"] == [] and slow["failure"] == []
    for tool in ("sqruff", "sqlfluff"):
        g3 = summary["g3"][tool]
        assert g3["ok"] is True, tool
        assert g3["head_slower"] == [] and g3["head_not_valid"] == [], tool
        assert g3["head_faster"] == g3["pairs"], tool
    assert START_PARSE["report"]["profile"] == "full"


def test_no_lint_or_fix_benchmark_is_slower_than_base_or_sqlfluff():
    summary = LINT_FIX["summary"]
    assert LINT_FIX["rules"] == summary["rules"] == ["CP01", "CP03", "CP04"]
    assert len(summary["benchmarks"]) == 168
    slower = summary["slower"]
    assert slower["head_base"] == [] and slower["failure"] == []
    assert slower["head_not_valid"] == [] and slower["sqlfluff"] == []
    assert slower["sqruff_total"] is False
    for row in summary["benchmarks"]:
        assert row["status"]["sqll"] == row["status"]["sqll-base"] == "valid", row["id"]
        assert row["head_base"]["change"] != "slower", row["id"]
        assert row["ratio"]["head_sqlfluff"] < 1, row["id"]
    assert LINT_FIX["report"]["profile"] == "full"


def test_each_benchmark_slower_than_sqruff_has_the_reason_of_main():
    # The reason (status/S5.md, "Speed script"): the fix loop of main
    # parses the full fixed source again after each rule that changes it.
    # Thus each such benchmark is a fix benchmark, HEAD is not slower than
    # BASE on it, and the status file gives the reason.
    summary = LINT_FIX["summary"]
    rows = {row["id"]: row for row in summary["benchmarks"]}
    for bid in summary["slower"]["sqruff"]:
        assert bid.startswith("fix/"), bid
        assert rows[bid]["head_base"]["change"] != "slower", bid
        assert rows[bid]["ratio"]["head_sqruff"] > 1, bid
    text = t3_data()
    if summary["slower"]["sqruff"]:
        assert summary["exit_code"] == 1
        assert f"slower than sqruff on {len(summary['slower']['sqruff'])} fix" in text
        assert "This is the state of main" in text
    else:
        assert summary["exit_code"] == 0


def group(record_groups: list[dict], name: str) -> dict:
    (found,) = [g for g in record_groups if g["group"] == name]
    return found


def test_the_status_file_has_the_numbers_of_the_2_records():
    text = t3_data()
    assert "`results/S3b/speed/R1-T3.json`" in text
    assert "`results/S5/speed/R1-T3.json`" in text
    for record in (START_PARSE, LINT_FIX):
        assert f"`{record['head']['commit'][:7]}`" in text
        assert f"`{record['head']['binary_sha256'][:16]}...`" in text
        assert f"`{record['base']['binary_sha256'][:16]}...`" in text
    # Start and parse: one row for each group.
    summary = START_PARSE["summary"]
    for g in summary["slowdowns"]["groups"]:
        ratio = g["ratio"]
        name = "Total" if g["group"] == "total" else g["group"]
        row = (
            f"| {name} | {g['benchmarks']} | {g['wall_s']['base']:.4f} "
            f"| {g['wall_s']['head']:.4f} | {ratio['total']:.4f} "
            f"| {ratio['min']:.4f} to {ratio['max']:.4f} | {g['slower']} |"
        )
        assert row in text, row
    for tool in ("sqruff", "sqlfluff"):
        g3 = summary["g3"][tool]
        total = group(g3["groups"], "total")["ratio"]["total"]
        assert f"{g3['head_faster']} of {g3['pairs']} pairs" in text, tool
        assert f"{total:.4f}" in text, tool
    # Lint and fix: one row for each group.
    summary = LINT_FIX["summary"]
    for g in summary["groups"]:
        name = "Total" if g["group"] == "total" else g["group"]
        row = (
            f"| {name} | {g['benchmarks']} | {g['head_base']['ratio']['total']:.4f} "
            f"| {g['head_sqlfluff']['ratio']['total']:.4f} "
            f"| {g['head_sqruff']['ratio']['total']:.4f} "
            f"({g['head_sqruff']['pairs']}) |"
        )
        assert row in text, row


def test_the_status_file_has_no_open_speed_run():
    text = words(STATUS)
    for phrase in ("are in work behind", "is in work behind", "not there yet"):
        assert phrase not in text, phrase
