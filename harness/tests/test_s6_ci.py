"""The CI jobs, the known failures, and the recorded results of S6 (templater
parity: sqll passes 100% of the placeholder and Python format-string
templater fixtures that do not need a Python runtime).

T5 (CI runs the cases of this stone for each tool, records the results, and
lints scripts/s6) of S6: the matrix fragment ci/matrix.d/S6.json, the jobs
s6 and s6-report of .github/workflows/ci.yml, the known-failure lists
results/S6/known_failures/<tool>.txt, the 43 Jinja templater suite cases of
known_failures/sqll.txt, the recorded results of results/S6/ (report.json,
summary.json, oracle.json), scripts/s6/record.py, the S6 checks of
scripts/verify, and status/S6.md (docs/decisions/s6-templaters.md, "CI").
"""

import copy
import importlib.util
import json
import re
import subprocess
import sys
from collections import Counter

import pytest
import yaml

from sqll_harness import cli, known_failures, merge, verify
from sqll_harness.cases import FAIL, PASS
from sqll_harness.paths import REPO_ROOT
from sqll_harness.s6 import scope as s6scope
from sqll_harness.s7_tests import known, report
from sqll_harness.s7_tests import summary as s7_summary

RESULTS = REPO_ROOT / "results" / "S6"
KNOWN = RESULTS / "known_failures"
RECORDED = json.loads((RESULTS / "report.json").read_text("utf8"))
SUMMARY_FILE = RESULTS / "summary.json"
ORACLE_FILE = RESULTS / "oracle.json"
S6_DATA = json.loads((RESULTS / "scope.json").read_text("utf8"))
SCOPE = s6scope.load()
CASES = s6scope.load_cases()
MATRIX_DIR = REPO_ROOT / "ci" / "matrix.d"
CI = yaml.safe_load((REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text())
STATUS_FILE = REPO_ROOT / "status" / "S6.md"
# The reason of each sqll node: the task of S6 that removes it. T6 (sqll
# passes the 26 placeholder cases), T8 (sqll passes the 24 black-box python
# nodes that give a templated file), and T15 (the TMP violation of a
# templater error: sqll passes the 4 black-box python nodes that give a
# templater error).
SQLL_REASONS = {
    "placeholder": "unsupported: templater placeholder (S6 T6)",
    "python": "unsupported: templater python (S6 T8)",
    "python error": "unsupported: templater python (S6 T15)",
}


def _gives_a_templater_error(node) -> bool:
    """True if a case of the node checks the TMP violation of lint."""
    return any(
        v.get("select") == {"code": "TMP"}
        for case in node.cases
        for v in case.checks.get("violations", [])
    )


SQRUFF_REASON = re.compile(
    r"unsupported: the case has no sqruff translation \(sqlfluff CLI commands? "
    r"'\w+'( and '\w+')*\); no task of S6 removes it: the harness only records "
    r"the sqruff results"
)
JINJA_REASON = S6_DATA["templater_suite"][0]["known_failure"]


def _load_script(name: str):
    path = REPO_ROOT / "scripts" / "s6" / name
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _parts(data=RECORDED):
    """The report of each suite and tool, as the s6 jobs write them."""
    parts = [
        (f"{s}-{t}", report.select_suites(report.select_tools(data, [t]), [s], SCOPE))
        for s in data["suites"]
        for t in data["tools"]
    ]
    return json.loads(json.dumps(parts))


def _failed(tool: str) -> set[str]:
    return {n["id"] for n in RECORDED["nodes"] if n["results"][tool]["status"] != PASS}


# The known failures of the S6 suites.


def test_the_known_failures_are_the_failures_of_the_recorded_report():
    for tool in s6scope.TOOLS:
        assert (KNOWN / f"{tool}.txt").exists(), tool
        listed = known.load(KNOWN, tool, SCOPE)
        assert set(listed) == _failed(tool), tool
        assert all(listed.values()), tool
    assert known.check(RECORDED, KNOWN, SCOPE) == []


def test_sqlfluff_passes_each_node_and_has_no_known_failure():
    assert known.load(KNOWN, "sqlfluff", SCOPE) == {}
    parity = RECORDED["parity"]["sqlfluff"]
    assert (parity["passed"], parity["nodes"]) == (54, 54)


def test_each_sqll_failure_fails_closed_and_names_its_task():
    listed = known.load(KNOWN, "sqll", SCOPE)
    group = {n.id: n.group for n in CASES.nodes}
    errors = {n.id for n in CASES.nodes if _gives_a_templater_error(n)}
    assert len(errors) == 4 and {group[i] for i in errors} == {"python"}
    assert sorted(listed) == sorted(group)
    for node_id, why in listed.items():
        key = "python error" if node_id in errors else group[node_id]
        assert why == SQLL_REASONS[key], node_id
    tasks = Counter(why for why in listed.values())
    assert tasks == {
        SQLL_REASONS["placeholder"]: 26,
        SQLL_REASONS["python"]: 24,
        SQLL_REASONS["python error"]: 4,
    }
    # sqll refuses the placeholder and python templaters (exit code 2): no
    # sqll failure is a wrong result.
    for node in RECORDED["nodes"]:
        for case in node["results"]["sqll"]["failed_cases"]:
            assert case["reason"].startswith("exit_code: 2, not "), node["id"]


def test_each_sqruff_failure_is_a_case_with_no_sqruff_translation():
    for node_id, why in known.load(KNOWN, "sqruff", SCOPE).items():
        assert SQRUFF_REASON.fullmatch(why), node_id
    for node in RECORDED["nodes"]:
        for case in node["results"]["sqruff"]["failed_cases"]:
            assert re.fullmatch(
                r"unsupported: sqlfluff CLI command '\w+' \(the case has no sqruff "
                r"translation\)",
                case["reason"],
            ), node["id"]


def test_no_node_id_has_the_comment_mark():
    # The list format cuts each line at "#".
    assert not [n["id"] for n in SCOPE["nodes"] if "#" in n["id"]]


def test_a_new_failure_and_an_unexpected_pass_are_found():
    data = copy.deepcopy(RECORDED)
    first, second = data["nodes"][0], data["nodes"][1]
    first["results"]["sqlfluff"] = {
        "status": FAIL,
        "failed_cases": [{"name": "templated", "status": FAIL, "reason": "r"}],
    }
    second["results"]["sqll"] = {"status": PASS, "failed_cases": []}
    assert known.check(data, KNOWN, SCOPE) == [
        f"sqlfluff: new failure: {first['id']}: templated: r",
        f"sqll: unexpected pass: {second['id']}",
    ]


# The 43 Jinja cases of the templater suite (S11: Jinja templater, the last
# stone).


def test_each_jinja_templater_suite_case_is_a_known_failure_of_s11():
    assert JINJA_REASON == "jinja: S11"
    listed = known_failures.load(REPO_ROOT / "known_failures", "sqll")
    suite = S6_DATA["templater_suite"]
    assert len(suite) == S6_DATA["counts"]["templater_suite"]["total"] == 43
    for case in suite:
        assert case["known_failure"] == JINJA_REASON
        why = listed[case["id"]]
        assert why.startswith("unsupported: templater jinja"), case["id"]
        assert why.endswith(f"; {JINJA_REASON}"), case["id"]
    ids = {c["id"] for c in suite}
    other = [i for i, why in listed.items() if JINJA_REASON in why and i not in ids]
    assert other == []
    assert {i for i in listed if i.startswith("templater/")} == ids


# The recorded results of results/S6/.


def test_the_recorded_counts_agree_with_the_scope_file():
    counts = S6_DATA["counts"]
    got = RECORDED["counts"]
    assert got["in_scope"] == got["converted"] == counts["s6_black_box"] == 54
    assert got["excluded"] == got["not_yet_converted"] == got["needs_jinja"] == 0
    for group, key in s6scope.COUNT_KEYS.items():
        assert got["groups"][group]["in_scope"] == counts[key]["black_box"], group
        assert got["groups"][group]["converted"] == counts[key]["black_box"], group
    assert [n["id"] for n in RECORDED["nodes"]] == [n.id for n in CASES.nodes]
    for tool, parity in RECORDED["parity"].items():
        assert parity["nodes"] == counts["s6_black_box"], tool
        assert parity["passed"] + parity["failed"] + parity["error"] == 54, tool
    assert RECORDED["sqlfluff"] == {
        "version": S6_DATA["sqlfluff"],
        "commit": S6_DATA["commit"],
    }
    assert list(RECORDED["tools"]) == list(s6scope.TOOLS)
    report.check(RECORDED, SCOPE)


def test_the_recorded_summary_is_the_summary_of_the_recorded_report():
    result = s7_summary.summarize(RECORDED, SCOPE, s7_summary.kind_of("s6"))
    assert result["kind"] == "sqll-s6-summary"
    assert s7_summary.text(result) == SUMMARY_FILE.read_text("utf8")
    assert result["known_failures"] == {
        t: len(known.load(KNOWN, t, SCOPE)) for t in s6scope.TOOLS
    }
    by_suite = result["suite_results"]
    assert set(by_suite) == set(s6scope.SUITES)
    counts = S6_DATA["counts"]
    assert (
        by_suite["s6_placeholder"]["in_scope"]
        == counts["placeholder_nodes"]["black_box"]
    )
    assert by_suite["s6_python"]["in_scope"] == counts["python_nodes"]["black_box"]
    assert sum(s["in_scope"] for s in by_suite.values()) == counts["s6_black_box"]


def test_the_recorded_oracle_agrees_with_each_node():
    data = json.loads(ORACLE_FILE.read_text("utf8"))
    assert list(data["tools"]) == ["sqlfluff"]
    result = data["tools"]["sqlfluff"]
    assert result["counts"]["nodes"] == result["counts"]["agree"] == 54
    assert result["counts"]["pass"] == 54 and result["errors"] == []
    assert [n["id"] for n in result["nodes"]] == [n["id"] for n in RECORDED["nodes"]]
    trace = json.loads((RESULTS / "oracle-trace-sqlfluff.json").read_text("utf8"))
    assert trace


def test_the_merge_of_the_job_reports_is_the_recorded_report():
    parts = _parts()
    assert len(parts) == 6
    cases = s6scope.load_cases()
    assert report.merge(parts, cases) == RECORDED
    assert report.merge(list(reversed(parts)), cases) == RECORDED


# The commands with --scope s6.


def _write_parts(tmp_path, parts):
    paths = []
    for name, part in parts:
        path = tmp_path / "shards" / f"{name}.json"
        report.write(part, path)
        paths.append(str(path))
    return paths


def test_s7_merge_command_with_the_scope_s6(tmp_path, capsys):
    paths = _write_parts(tmp_path, _parts())
    out = tmp_path / "report.json"
    argv = ["s7", "merge", "--scope", "s6", "--expect", str(MATRIX_DIR), *paths]
    assert cli.main([*argv, "--out", str(out), "--known-failures", str(KNOWN)]) == 0
    assert json.loads(out.read_text()) == RECORDED
    text = capsys.readouterr().out
    assert "S6 suites: s6_placeholder s6_python" in text
    assert "The results are the known failures" in text
    # A missing job report.
    assert cli.main([*argv[:-1], "--out", str(out)]) == 2
    assert "no report of the tools ['sqll']" in capsys.readouterr().err
    # The S7 scope does not read the S6 reports.
    s7 = ["s7", "merge", "--expect", str(MATRIX_DIR), *paths, "--out", str(out)]
    assert cli.main(s7) == 2
    capsys.readouterr()
    # A list that is not the results: a sqll failure that is not listed.
    lists = tmp_path / "known"
    lists.mkdir()
    for tool in s6scope.TOOLS:
        text = (KNOWN / f"{tool}.txt").read_text()
        if tool == "sqll":
            text = "".join(text.splitlines(keepends=True)[:-1])
        (lists / f"{tool}.txt").write_text(text)
    assert cli.main([*argv, "--out", str(out), "--known-failures", str(lists)]) == 1
    assert "sqll: new failure: " in capsys.readouterr().out


def test_s7_merge_with_the_scope_s6_expects_the_s6_entries(tmp_path, capsys):
    paths = _write_parts(tmp_path, _parts())
    folder = tmp_path / "matrix.d"
    folder.mkdir()
    entries = json.loads((MATRIX_DIR / "S6.json").read_text())
    (folder / "S6.json").write_text(json.dumps(entries[:-1]))
    argv = ["s7", "merge", "--scope", "s6", "--expect", str(folder), *paths]
    assert cli.main([*argv, "--out", str(tmp_path / "r.json")]) == 2
    assert "not those of" in capsys.readouterr().err
    entries[0]["shards"] = 2
    (folder / "S6.json").write_text(json.dumps(entries))
    assert cli.main([*argv, "--out", str(tmp_path / "r.json")]) == 2
    assert "an S6 entry must have 1 shard" in capsys.readouterr().err


def test_s7_summarize_command_with_the_scope_s6(tmp_path, capsys):
    src = tmp_path / "report.json"
    report.write(RECORDED, src)
    out = tmp_path / "summary.json"
    argv = ["s7", "summarize", "--scope", "s6", str(src), "--out", str(out)]
    assert cli.main([*argv, "--check", str(SUMMARY_FILE)]) == 0
    assert out.read_text() == SUMMARY_FILE.read_text()
    report.write(report.select_tools(RECORDED, ["sqll"]), src)
    assert cli.main(argv) == 2
    report.write(report.select_suites(RECORDED, ["s6_python"], SCOPE), src)
    assert cli.main(argv) == 2
    capsys.readouterr()


def test_s7_known_failures_command_with_the_scope_s6(tmp_path, capsys):
    src = tmp_path / "report.json"
    report.write(RECORDED, src)
    argv = ["s7", "known-failures", "--scope", "s6", str(src), "--tool", "sqll"]
    assert cli.main(argv) == 0
    text = capsys.readouterr().out
    assert set(known.parse(text, "x", SCOPE)) == _failed("sqll")


# The matrix and the CI jobs.


def test_the_s6_fragment_runs_each_suite_for_each_tool():
    entries = json.loads((MATRIX_DIR / "S6.json").read_text())
    assert entries == [
        {"suite": s, "tool": t, "shards": 1}
        for s in s6scope.SUITES
        for t in s6scope.TOOLS
    ]
    want = [(e["suite"], e["tool"], 1) for e in entries]
    assert merge.load_expected(MATRIX_DIR, s6=True) == want
    done = subprocess.run(
        [sys.executable, str(REPO_ROOT / "ci" / "matrix.py"), "--s6"],
        capture_output=True,
        text=True,
        check=True,
    )
    include = json.loads(done.stdout)["include"]
    assert [(i["suite"], i["tool"], 1) for i in include] == want
    assert not [e for e in merge.load_expected(MATRIX_DIR) if e[0] in s6scope.SUITES]


def _steps(job: str) -> dict[str, dict]:
    return {verify.step_label(s): s for s in CI["jobs"][job]["steps"]}


def _words(text: str) -> list[str]:
    return " ".join(text.split()).split()


def test_the_s6_jobs_run_the_suites_and_check_the_records():
    s6 = CI["jobs"]["s6"]
    assert s6["needs"] == ["changes", "image", "build"]
    assert s6["strategy"]["matrix"] == "${{ fromJSON(needs.image.outputs.s6_matrix) }}"
    run = _steps("s6")["Run the S6 suite"]["run"]
    assert _words(run) == _words(
        "uv run --frozen --project harness sqll-harness s7 run --scope s6"
        " --suite ${{ matrix.suite }} --tool ${{ matrix.tool }}"
        " --known-failures results/S6/known_failures --check results/S6/report.json"
        " --out out/s6-shards/${{ matrix.name }}.json"
    )
    steps = _steps("s6-report")
    assert "--known-failures results/S6/known_failures" in " ".join(
        steps["Merge the S6 reports"]["run"].split()
    )
    assert "--check results/S6/summary.json" in " ".join(
        steps["Check the recorded S6 summary"]["run"].split()
    )
    oracle = " ".join(
        steps["Compare the S6 cases with the sqlfluff tests"]["run"].split()
    )
    assert "scripts/s7-tests/oracle --scope s6 " in oracle
    assert "--check results/S6/oracle.json" in oracle
    assert CI["jobs"]["s6-report"]["needs"] == ["changes", "image", "s6"]
    assert "s6" in verify.SQLL_BINARY_JOBS


def test_the_lint_job_checks_the_s6_scripts():
    files = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", "scripts/s6"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    assert "scripts/s6/record.py" in files
    # The folder gives each .py file to ruff; an S6 script with no extension
    # needs its own entry.
    assert [f for f in files if not f.endswith(".py")] == []
    lint = _steps("lint")["Lint"]
    assert lint["env"]["S6_SCRIPTS"] == "scripts/s6" == verify.S6_SCRIPTS
    lines = [line for line in lint["run"].splitlines() if line.strip()]
    assert len(lines) == 2
    assert re.search(r"ruff check .* \$S6_SCRIPTS ", lines[0]), lines[0]
    assert re.search(r"ruff format --check .* \$S6_SCRIPTS ", lines[1]), lines[1]
    assert f" {verify.S6_SCRIPTS} " in f" {verify.LINTED} "


def test_scripts_verify_runs_the_s6_checks():
    by_name = {c.name: c for c in verify.checks()}
    reports = {
        "s6-run": "out/s6/report.json",
        "s6-summary": "out/s6/summary.json",
        "s6-oracle": "out/s6/oracle.json",
    }
    for name, path in reports.items():
        assert by_name[name].s6, name
        assert by_name[name].report == path, name
    # The S6 run needs the sqll binary of the build.
    assert by_name["build-sqll"].s6


# scripts/s6/record.py


def test_the_record_runs_the_commands_of_the_ci_jobs():
    record = _load_script("record.py")
    run, summarize = record.harness_commands(3)
    assert run[:4] == ["s7", "run", "--scope", "s6"]
    assert "--known-failures" in run and "--out" in run
    assert run[run.index("--out") + 1] == str(RESULTS / "report.json")
    assert summarize[:4] == ["s7", "summarize", "--scope", "s6"]
    assert summarize[-1] == str(SUMMARY_FILE)
    oracle = record.oracle_command()
    assert oracle[1:4] == [str(record.ORACLE), "--scope", "s6"]
    assert oracle[-1] == "--write"


# status/S6.md


def test_status_file_gives_the_ci_jobs_and_the_known_failures():
    status = STATUS_FILE.read_text("utf8")
    section = status[status.index("\n## CI and recorded results\n") :]
    end = section.find("\n## ", 1)
    section = section if end < 0 else section[:end]
    for job in ("`s6`", "`s6-report`", "`lint`"):
        assert job in section, job
    counts = json.loads(SUMMARY_FILE.read_text("utf8"))["known_failures"]
    parity = RECORDED["parity"]
    for tool, count in counts.items():
        p = parity[tool]
        row = f"\n| {tool} | {p['passed']} of {p['nodes']} | {count} | "
        assert row in section, tool
    assert "| sqll (S1 list: the templater suite) | 0 of 43 | 43 | " in section


@pytest.mark.parametrize("name", ["sqlfluff", "sqruff", "sqll"])
def test_each_list_names_the_stone(name):
    text = (KNOWN / f"{name}.txt").read_text("utf8")
    assert text.startswith(f"# The known failures of {name} in the S6 suites (S6:")
