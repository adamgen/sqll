"""The S7 case runner (sqll_harness/s7_tests/runner.py): the checks of a case
and the runs through a binary. The binaries here are small shell scripts, so
these tests need no installed tool."""

import json
import stat
from pathlib import Path

import pytest

from sqll_harness.adapters.base import Adapter, FixResult, LintResult
from sqll_harness.adapters.sqlfluff_rs import RustConfigConflict
from sqll_harness.cases import ERROR, FAIL, PASS
from sqll_harness.s7_tests import runner
from sqll_harness.s7_tests.caseformat import Case, Node, file_content
from sqll_harness.s7_tests.runner import (
    CaseOutcome,
    NodeOutcome,
    ToolRun,
    check_files,
    check_violations,
    match_text,
)

V1 = {"code": "AL04", "description": "Duplicate table alias 'a'.", "start_line_no": 5}
V2 = {"code": "AL04", "description": "Duplicate table alias 'a'.", "start_line_no": 6}
V3 = {"code": "LT01", "description": "Expected single whitespace.", "warning": False}


# Text checks.


def test_match_text_passes():
    text = "== [a.sql] FAIL\nL:   2 | P:   1 | LT02\n"
    matcher = {
        "equals": text,
        "startswith": "== [a.sql]",
        "contains": ["LT02", "FAIL"],
        "not_contains": ["Traceback"],
    }
    assert match_text("stdout", text, matcher) == []
    assert match_text("stdout", '{"a": [1]}', {"json": {"a": [1]}}) == []


@pytest.mark.parametrize(
    ("matcher", "error"),
    [
        ({"equals": "x"}, "stdout.equals: the text is"),
        ({"startswith": "L:"}, "stdout.startswith: the text starts with"),
        ({"contains": ["LT02", "CP01"]}, "stdout.contains[1]: 'CP01' is not in"),
        ({"not_contains": ["FAIL"]}, "stdout.not_contains[0]: 'FAIL' is in"),
        ({"json": {"a": 1}}, "stdout.json: the text is not JSON"),
    ],
)
def test_match_text_fails(matcher, error):
    out = match_text("stdout", "== [a.sql] FAIL\nL:   2 | P:   1 | LT02\n", matcher)
    assert len(out) == 1 and out[0].startswith(error), out


# T21 (trace oracle and case runner, extension 6; goal: the trace oracle maps
# and proves the other calls of the CLI nodes, and fails closed on each other
# call): the structural matcher "parsed" and the line count "lines". The
# matcher does what the Python statements of the source test do, for example
# len({r["file"] for r in json.loads(payload)}) == 2 (assert L2257 of
# test__cli__command_lint_serialize_multiple_files).
FILES = {"format": "json", "path": "[*].file", "distinct": True, "length": 2}
TWO_FILES = json.dumps(
    [
        {"file": "a.sql", "line": 1},
        {"file": "a.sql", "line": 2},
        {"file": "b.sql", "line": 1},
    ]
)


@pytest.mark.parametrize(
    ("text", "matcher"),
    [
        (TWO_FILES, FILES),
        # With no distinct, the number of the values.
        (TWO_FILES, {**FILES, "distinct": False, "length": 3}),
        (TWO_FILES, {"format": "json", "path": "[*].file", "length": 3}),
        # With no path, len(value): the records of a list, the keys of a
        # mapping.
        (TWO_FILES, {"format": "json", "length": 3}),
        ('{"a": 1, "b": 2}', {"format": "json", "length": 2}),
        # A path with no [*]: the length of the value at the path.
        (
            '{"runs": [{"results": [1, 2, 3]}]}',
            {"format": "json", "path": ".runs[0].results", "length": 3},
        ),
        (
            '{"runs": [{"results": [1, 2, 3]}]}',
            {"format": "json", "path": "[runs][0][results]", "length": 3},
        ),
        # A path with 2 [*].
        (
            '[{"l": [{"p": "a"}, {"p": "b"}]}, {"l": [{"p": "a"}]}]',
            {"format": "json", "path": "[*].l[*].p", "distinct": True, "length": 2},
        ),
        # YAML (yaml.safe_load).
        ("- file: a.sql\n- file: b.sql\n", {"format": "yaml", "length": 2}),
        (
            "- file: a.sql\n- file: a.sql\n",
            {"format": "yaml", "path": "[*].file", "distinct": True, "length": 1},
        ),
    ],
)
def test_parsed_matcher_passes(text, matcher):
    assert match_text("f", text, {"parsed": matcher}) == []


@pytest.mark.parametrize(
    ("text", "matcher", "error"),
    [
        # The mutations of the review of T21: a third file, and a text that
        # is not JSON (cut).
        (
            json.dumps([*json.loads(TWO_FILES), {"file": "c.sql"}]),
            FILES,
            "f.parsed: the length is 3, not 2",
        ),
        (TWO_FILES[:-10], FILES, "f.parsed: the text is not JSON"),
        # One file.
        (json.dumps([{"file": "a.sql"}]), FILES, "f.parsed: the length is 1, not 2"),
        # A record with no "file" key (KeyError in Python).
        (
            '[{"file": "a.sql"}, {"path": "b.sql"}]',
            FILES,
            "f.parsed: ['file'] of {'path': 'b.sql'}: KeyError",
        ),
        # A record that is not a mapping (TypeError in Python).
        (
            '[{"file": "a.sql"}, "b.sql"]',
            FILES,
            "f.parsed: ['file'] of 'b.sql': TypeError",
        ),
        # [*] of a value that is not iterable.
        ("1", FILES, "f.parsed: [*] of 1: TypeError"),
        # A value of a distinct set that is not hashable.
        (
            '[{"file": ["a.sql"]}, {"file": "b.sql"}]',
            FILES,
            "f.parsed: no length: unhashable type",
        ),
        # len() of a value with no length.
        ("1", {"format": "json", "length": 1}, "f.parsed: no length"),
        # An index that is not there.
        (
            '{"runs": []}',
            {"format": "json", "path": ".runs[0]", "length": 0},
            "f.parsed: [0] of []: IndexError",
        ),
        ("a: [b", {"format": "yaml", "length": 1}, "f.parsed: the text is not YAML"),
    ],
)
def test_parsed_matcher_fails(text, matcher, error):
    out = match_text("f", text, {"parsed": matcher})
    assert len(out) == 1 and out[0].startswith(error), out


def test_lines_matcher():
    # len(text.split("\n")): a text with no newline has 1 line, and a
    # newline at the end adds an empty line.
    assert match_text("f", "", {"lines": 1}) == []
    assert match_text("f", "a\nb", {"lines": 2}) == []
    assert match_text("f", "a\nb\n", {"lines": 3}) == []
    assert match_text("f", "a\nb\n", {"lines": 2}) == ["f.lines: the text has 3 lines"]
    assert match_text("f", "\n", {"lines": 1}) == ["f.lines: the text has 2 lines"]
    # A stream (the stdout of CliRunner) is not changed: only "\n" splits.
    assert match_text("f", "a\rb\r", {"lines": 1}) == []
    assert match_text("f", "a\r\nb", {"lines": 2}) == []


@pytest.mark.parametrize(
    "data", [b"a\rb\r", b"a\r\nb\r\n", b"a\nb\n", b"a\r\nb\rc", b"a\r\r\nb"]
)
def test_lines_matcher_of_a_file_reads_as_python_open(tmp_path, data):
    # A source test reads a file with open() in text mode (universal
    # newlines), so `lines` of a file counts the lines of that text.
    path = tmp_path / "out.txt"
    path.write_bytes(data)
    with open(path) as handle:
        count = len(handle.read().split("\n"))
    after = {"out.txt": file_content(data)}
    case = cli_case(tmp_folder=True, checks={"files": {"out.txt": {"lines": count}}})
    assert check_files(case, after) == []
    case.checks["files"]["out.txt"] = {"lines": count + 1}
    assert check_files(case, after) == [
        f"files.out.txt.lines: the text has {count} lines"
    ]
    # The other matchers of a file read the text as it is.
    case.checks["files"]["out.txt"] = {"equals": data.decode("utf8")}
    assert check_files(case, after) == []


# Violation checks.


def test_violation_checks_pass():
    found = [V1, V3, V2]
    assert check_violations("v", found, {"count": 3}) == []
    assert (
        check_violations("v", found, {"select": {"code": "LT01"}, "min_count": 1}) == []
    )
    assert check_violations("v", found, {"select": {"code": "RF02"}, "count": 0}) == []
    check = {
        "select": {"code": "AL04", "description": {"contains": "alias 'a'"}},
        "records": [{"start_line_no": 5}, {"start_line_no": 6}],
    }
    assert check_violations("v", found, check) == []
    exact = {"select": {"code": "LT01"}, "exact": True, "records": [dict(V3)]}
    assert check_violations("v", found, exact) == []


@pytest.mark.parametrize(
    ("check", "error"),
    [
        ({"count": 2}, "v.count: 3 violations, not 2"),
        ({"select": {"code": "RF02"}, "min_count": 1}, "v.min_count: 0 violations"),
        (
            {"select": {"code": "AL04"}, "records": [{}]},
            "v.records: 2 violations, not 1",
        ),
        (
            {"select": {"code": "AL04"}, "records": [{"start_line_no": 6}, {}]},
            "v.records[0]: the violation is",
        ),
        (
            {"select": {"code": "LT01"}, "exact": True, "records": [{"code": "LT01"}]},
            "v.records[0]: more keys ['description', 'warning']",
        ),
        # A key that the violation does not have does not match.
        ({"select": {"fixes": []}, "min_count": 1}, "v.min_count: 0 violations"),
        # The type must be the same: 0 is not False.
        ({"select": {"warning": 0}, "min_count": 1}, "v.min_count: 0 violations"),
    ],
)
def test_violation_checks_fail(check, error):
    out = check_violations("v", [V1, V3, V2], check)
    assert out and out[0].startswith(error), out


def test_cli_violations_reads_lint_json():
    stdout = json.dumps(
        [
            {"filepath": "a.sql", "violations": [V1]},
            {"filepath": "b.sql", "violations": [V3]},
        ]
    )
    assert runner.cli_violations(stdout, "b.sql") == [V3]
    with pytest.raises(runner.CheckFailed, match="2 files in the output, not 1"):
        runner.cli_violations(stdout, None)
    with pytest.raises(runner.CheckFailed, match="no output for the file c.sql"):
        runner.cli_violations(stdout, "c.sql")
    with pytest.raises(runner.CheckFailed, match="not lint JSON output"):
        runner.cli_violations("All Finished!", None)


# Files of a tmp case.


def test_check_files():
    case = Case(
        "c",
        "cli",
        {"exit_code": 0, "files": {"a.sql": "SELECT 1\n", "out.txt": "x"}},
        cwd="tmp",
        files={"a.sql": "select 1\n", "b.sql": "select 2\n"},
    )
    good = {"a.sql": "SELECT 1\n", "b.sql": "select 2\n", "out.txt": "x"}
    assert check_files(case, good) == []
    assert check_files(case, good | {"a.sql": "select 1\n"}) == [
        "files.a.sql: not the changed content: 'select 1\\n'"
    ]
    assert check_files(case, good | {"b.sql": "SELECT 2\n"}) == [
        "files.b.sql: not the unchanged content: 'SELECT 2\\n'"
    ]
    assert check_files(case, good | {"new.sql": ""}) == [
        "files.new.sql: a new file that the case does not give"
    ]
    assert check_files(case, {k: v for k, v in good.items() if k != "out.txt"}) == [
        "files.out.txt: the file does not exist"
    ]


# T21 (trace oracle and case runner, extension 6; goal: the trace oracle maps
# and proves the other calls of the CLI nodes, and fails closed on each other
# call): a check of a file is its content (a text, or the bytes of a file that
# is not UTF-8 text), or a text matcher on its content.
UTF32 = file_content("SELECT 1\n".encode("utf-32"))
UTF32_OTHER = file_content("SELECT 2\n".encode("utf-32"))


def test_check_files_with_a_text_matcher():
    matcher = {"startswith": "[", "contains": ['"a.sql"'], "not_contains": ["x.sql"]}
    case = Case(
        "c",
        "cli",
        {"exit_code": 0, "files": {"out.json": matcher}},
        argv=["lint", "{tmp}/out.json"],
        tmp_folder=True,
    )
    assert check_files(case, {"out.json": '[{"file": "a.sql"}]'}) == []
    assert check_files(case, {"out.json": '{"file": "x.sql"}'}) == [
        'files.out.json.startswith: the text starts with \'{"file": "x.sql"}\'',
        "files.out.json.contains[0]: '\"a.sql\"' is not in the text",
        "files.out.json.not_contains[0]: 'x.sql' is in the text",
    ]
    # The matcher is for a new or changed file: the file must exist.
    assert check_files(case, {}) == ["files.out.json: the file does not exist"]
    assert check_files(case, {"out.json": "[", "b.json": ""}) == [
        "files.b.json: a new file that the case does not give",
        "files.out.json.contains[0]: '\"a.sql\"' is not in the text",
    ]
    # A file that is not UTF-8 text has no text for the matcher.
    assert check_files(case, {"out.json": UTF32}) == [
        "files.out.json: the content is not UTF-8 text"
    ]
    case.checks["files"]["out.json"] = {"json": [{"file": "a.sql"}]}
    assert check_files(case, {"out.json": '[{"file": "a.sql"}]'}) == []


def test_check_files_with_bytes():
    assert set(UTF32) == {"base64"} and UTF32 != UTF32_OTHER
    case = Case(
        "c",
        "cli",
        {"exit_code": 0, "files": {"a.sql": UTF32_OTHER}},
        cwd="tmp",
        files={"a.sql": UTF32, "b.sql": UTF32},
    )
    assert check_files(case, {"a.sql": UTF32_OTHER, "b.sql": UTF32}) == []
    assert check_files(case, {"a.sql": UTF32, "b.sql": UTF32_OTHER}) == [
        f"files.a.sql: not the changed content: {runner._short(UTF32)}",
        f"files.b.sql: not the unchanged content: {runner._short(UTF32_OTHER)}",
    ]
    # The text of the same SQL is not the bytes of the UTF-32 file.
    assert check_files(case, {"a.sql": "SELECT 2\n", "b.sql": UTF32}) == [
        "files.a.sql: not the changed content: 'SELECT 2\\n'"
    ]


# Node status.


@pytest.mark.parametrize(
    ("statuses", "status"),
    [
        ([PASS], PASS),
        ([PASS, PASS], PASS),
        ([PASS, FAIL], FAIL),
        ([FAIL, ERROR, PASS], ERROR),
        ([], FAIL),
    ],
)
def test_a_node_passes_only_if_each_case_passes(statuses, status):
    cases = [
        CaseOutcome(f"c{i}", s, "" if s == PASS else "r")
        for i, s in enumerate(statuses)
    ]
    assert NodeOutcome("n", "sqlfluff", cases).status == status


# Runs through a binary: a shell script that prints its argv, cwd, and stdin.

SCRIPT = """#!/bin/sh
echo "cwd=$(pwd)"
printf 'arg=%s\\n' "$@"
cat > /dev/null
echo "err" >&2
if [ "$1" = fix ] && [ -f a.sql ]; then printf 'SELECT 1\\n' > a.sql; fi
exit "${EXIT_CODE:-0}"
"""


class FakeAdapter(Adapter):
    name = "fake"
    lint_fields = None

    def __init__(self, violations=None, fixed=None, errors=()):
        self.violations = violations or []
        self.fixed = fixed
        self.errors = list(errors)
        self.calls = []

    def version(self):
        return "0"

    def parse(self, *args, **kwargs):
        raise NotImplementedError

    def parse_file(self, *args, **kwargs):
        raise NotImplementedError

    def fix_file(self, *args, **kwargs):
        raise NotImplementedError

    def lint(self, sql_paths, rules, dialect, config, workdir):
        self.calls.append(("lint", sql_paths[0].read_text(), rules, dialect, config))
        return LintResult({sql_paths[0]: self.violations}, list(self.errors))

    def fix(self, sql_path, rules, dialect, config, workdir):
        self.calls.append(("fix", sql_path.read_text(), rules, dialect, config))
        return FixResult(self.fixed, list(self.errors))


def fake_run(
    tmp_path: Path, name: str = "sqlfluff", exit_code: int = 0, script: str = SCRIPT
) -> ToolRun:
    binary = tmp_path / "bin" / "tool"
    binary.parent.mkdir(exist_ok=True)
    binary.write_text(script)
    binary.chmod(binary.stat().st_mode | stat.S_IEXEC)
    env = {"PATH": "/usr/bin:/bin", "EXIT_CODE": str(exit_code)}
    return ToolRun(name, FakeAdapter(), binary, env)


def cli_case(**kwargs) -> Case:
    checks = kwargs.pop("checks", {"exit_code": 0})
    return Case("c", "cli", checks, **{"argv": ["lint", "-"], **kwargs})


def test_cli_case_passes_and_fails(tmp_path):
    run = fake_run(tmp_path, exit_code=1)
    case = cli_case(checks={"exit_code": 1, "stderr": {"equals": "err\n"}})
    assert runner.run_case(run, case) == CaseOutcome("c", PASS)
    case = cli_case(checks={"exit_code": 0, "stdout": {"contains": ["nothing"]}})
    out = runner.run_case(run, case)
    assert out.status == FAIL
    assert out.reason == (
        "exit_code: 1, not 0; stdout.contains[0]: 'nothing' is not in the text"
    )


def test_cli_case_cwd_and_placeholders(tmp_path):
    from sqll_harness.paths import SQLFLUFF_ROOT

    run = fake_run(tmp_path)
    # The default cwd is the root of the submodule: the fixtures are read in
    # place.
    case = cli_case(
        checks={"exit_code": 0, "stdout": {"startswith": f"cwd={SQLFLUFF_ROOT}\n"}}
    )
    assert runner.run_case(run, case).status == PASS
    # A tmp case: its files, the placeholders, and a changed file. The
    # output gives the temporary folder as {tmp}, as the trace oracle does.
    case = cli_case(
        argv=["fix", "{tmp}/a.sql", "{sqlfluff}/x"],
        cwd="tmp",
        files={"a.sql": "select 1\n"},
        checks={
            "exit_code": 0,
            "stdout": {
                "equals": (
                    f"cwd={{tmp}}\narg=fix\narg={{tmp}}/a.sql\narg={SQLFLUFF_ROOT}/x\n"
                ),
            },
            "files": {"a.sql": "SELECT 1\n"},
        },
    )
    assert runner.run_case(run, case) == CaseOutcome("c", PASS)
    assert runner._substitute(["{tmp}/a", "b{sqlfluff}", "{x}"], Path("/t")) == [
        "/t/a",
        f"b{SQLFLUFF_ROOT}",
        "{x}",
    ]


# T21 (trace oracle and case runner, extension 6): a binary that prints its
# working folder and its arguments, prints the bytes of the file of "show",
# and writes the file of "fix" (a text), of "bytes" (bytes that are not UTF-8
# text: ff fe 53 00), and of "out" (a new file).
FILE_SCRIPT = """#!/bin/sh
echo "cwd=$(pwd)"
printf 'arg=%s\\n' "$@"
cat > /dev/null
case "$1" in
  show) od -An -tx1 "$2" | tr -d ' \\n'; echo ;;
  fix) printf 'SELECT 1\\n' > "$2" ;;
  bytes) printf '\\377\\376S\\000' > "$2" ;;
  out) printf '[{"file": "a.sql"}]' > "$2"; echo "wrote $2" >&2 ;;
esac
"""


def test_cli_case_in_the_sqlfluff_root_with_a_temporary_folder(tmp_path):
    from sqll_harness.paths import SQLFLUFF_ROOT

    run = fake_run(tmp_path, script=FILE_SCRIPT)
    # The case runs in the sqlfluff root; {tmp} is its temporary folder with
    # its files. The output gives the folder as {tmp}, and the files of the
    # folder after the run are the outputs of the files check.
    case = cli_case(
        argv=["fix", "{tmp}/a.sql"],
        tmp_folder=True,
        files={"a.sql": "select 1\n"},
        checks={
            "exit_code": 0,
            "stdout": {"equals": f"cwd={SQLFLUFF_ROOT}\narg=fix\narg={{tmp}}/a.sql\n"},
            "files": {"a.sql": "SELECT 1\n"},
        },
    )
    assert runner.run_case(run, case) == CaseOutcome("c", PASS)
    # A changed file that the case does not give is a failed check, as for a
    # case in its folder.
    del case.checks["files"]
    out = runner.run_case(run, case)
    assert out == CaseOutcome(
        "c", FAIL, "files.a.sql: not the unchanged content: 'SELECT 1\\n'"
    )
    # A new file in the folder: a text matcher on its content, and the folder
    # as {tmp} in stderr.
    case = cli_case(
        argv=["out", "{tmp}/out.json"],
        tmp_folder=True,
        checks={
            "exit_code": 0,
            "stderr": {"equals": "wrote {tmp}/out.json\n"},
            "files": {"out.json": {"startswith": '[{"file": "a.sql"'}},
        },
    )
    assert runner.run_case(run, case) == CaseOutcome("c", PASS)
    case.checks["files"]["out.json"] = {"contains": ['"b.sql"']}
    out = runner.run_case(run, case)
    assert out == CaseOutcome(
        "c", FAIL, "files.out.json.contains[0]: '\"b.sql\"' is not in the text"
    )
    # A new file with no check is a failed check.
    del case.checks["files"]
    out = runner.run_case(run, case)
    assert out.reason == "files.out.json: a new file that the case does not give"
    # A case with no temporary folder has no files check: the runner does not
    # read the folder.
    assert not cli_case(argv=["out", "x"]).has_tmp


def test_a_config_file_above_the_temporary_folder_is_an_error(tmp_path, monkeypatch):
    # T21 (trace oracle and case runner, extension 6; goal: the trace oracle
    # maps and proves the other calls of the CLI nodes, and fails closed on
    # each other call), review finding N1: a case in the sqlfluff root with
    # its temporary folder in the argv. sqlfluff reads the config files of
    # each folder from the root of the file system to a path in the folder,
    # so a config or ignore file above the folder of the runner is an error.
    run = fake_run(tmp_path, script=FILE_SCRIPT)
    temp = tmp_path / "outer" / "temp"
    temp.mkdir(parents=True)
    monkeypatch.setattr(runner.tempfile, "tempdir", str(temp))
    ok = {"exit_code": 0}
    with_file = cli_case(
        argv=["show", "{tmp}/a.sql"], tmp_folder=True, files={"a.sql": "s"}, checks=ok
    )
    # A case with no files can also give its folder as a path to lint
    # (sqlfluff then reads the folders above it), so the check is for each
    # case in the sqlfluff root with a folder, also for a case with only an
    # output file in the folder.
    no_files = cli_case(argv=["lint", "{tmp}"], tmp_folder=True, checks=ok)
    output_only = cli_case(
        argv=["out", "{tmp}/out.json"],
        tmp_folder=True,
        checks={"exit_code": 0, "files": {"out.json": {"lines": 1}}},
    )
    root_cases = (with_file, no_files, output_only)
    # A case that runs in its folder does not read the folders above it:
    # sqlfluff reads the config files from the working folder to the path,
    # and between the path and the common folder of the path and the home
    # (the home of the runner and the folder of the case are in one folder).
    in_folder = cli_case(
        argv=["show", "{tmp}/a.sql"], cwd="tmp", files={"a.sql": "s"}, checks=ok
    )
    for case in (*root_cases, in_folder):
        assert runner.run_case(run, case) == CaseOutcome("c", PASS)
    for name in runner.OUTER_FILES:
        for folder in (tmp_path / "outer", temp):
            config = folder / name
            config.write_text("[sqlfluff]\n")
            for case in root_cases:
                out = runner.run_case(run, case)
                assert out.status == ERROR, (name, case.argv, out)
                assert out.reason == (
                    "OuterConfig: a folder above the temporary folder has a config"
                    f" or ignore file: {config}"
                )
            assert runner.run_case(run, in_folder) == CaseOutcome("c", PASS)
            config.unlink()
    assert set(runner.OUTER_FILES) == {
        ".sqlfluff",
        "setup.cfg",
        "tox.ini",
        "pep8.ini",
        "pyproject.toml",
        ".sqlfluffignore",
    }
    # A config folder (not a file) is not a config file.
    (temp / ".sqlfluff").mkdir()
    for case in root_cases:
        assert runner.run_case(run, case) == CaseOutcome("c", PASS)


def test_a_config_file_above_a_link_to_the_temporary_folder_is_an_error(
    tmp_path, monkeypatch
):
    # T21: sqlfluff reads the parents of a path as given, not of the
    # resolved path (data of 2026-12-19: with a/link -> b/real, "lint
    # a/link/temp/q.sql" in the sqlfluff root reads a/pyproject.toml and not
    # b/pyproject.toml). The runner examines the parents of the two paths.
    run = fake_run(tmp_path, script=FILE_SCRIPT)
    (tmp_path / "a").mkdir()
    (tmp_path / "b" / "real" / "temp").mkdir(parents=True)
    (tmp_path / "a" / "link").symlink_to(tmp_path / "b" / "real")
    temp = tmp_path / "a" / "link" / "temp"
    monkeypatch.setattr(runner.tempfile, "tempdir", str(temp))
    case = cli_case(
        argv=["show", "{tmp}/a.sql"],
        tmp_folder=True,
        files={"a.sql": "s"},
        checks={"exit_code": 0},
    )
    assert runner.run_case(run, case) == CaseOutcome("c", PASS)
    for folder in (tmp_path / "a", tmp_path / "b", tmp_path / "b" / "real"):
        config = folder / "pyproject.toml"
        config.write_text("[tool.other]\n")
        out = runner.run_case(run, case)
        assert out.status == ERROR, (folder, out)
        assert out.reason.startswith(
            "OuterConfig: a folder above the temporary folder has a config or"
            " ignore file: "
        )
        found = out.reason.partition("file: ")[2].split(", ")
        assert {Path(p).resolve() for p in found} == {config.resolve()}
        config.unlink()
    assert runner.run_case(run, case) == CaseOutcome("c", PASS)


def test_cli_case_with_a_file_that_is_not_utf8_text(tmp_path):
    run = fake_run(tmp_path, script=FILE_SCRIPT)
    # The binary gets the bytes of the file of the case.
    case = cli_case(
        argv=["show", "u.sql"],
        cwd="tmp",
        files={"u.sql": {"base64": "//5zAA=="}},
        checks={"exit_code": 0, "stdout": {"contains": ["\nfffe7300\n"]}},
    )
    assert runner.run_case(run, case) == CaseOutcome("c", PASS)
    # The bytes of a changed file: the check gives them, and a text or a
    # text matcher is not these bytes.
    case = cli_case(
        argv=["bytes", "u.sql"],
        cwd="tmp",
        files={"u.sql": {"base64": "//5zAA=="}},
        checks={"exit_code": 0, "files": {"u.sql": {"base64": "//5TAA=="}}},
    )
    assert runner.run_case(run, case) == CaseOutcome("c", PASS)
    case.checks["files"]["u.sql"] = {"base64": "//5zAA=="}
    out = runner.run_case(run, case)
    assert out.status == FAIL
    assert out.reason == (
        "files.u.sql: not the changed content: {'base64': '//5TAA=='}"
    )
    case.checks["files"]["u.sql"] = "S"
    assert runner.run_case(run, case).status == FAIL
    case.checks["files"]["u.sql"] = {"contains": ["S"]}
    out = runner.run_case(run, case)
    assert out == CaseOutcome("c", FAIL, "files.u.sql: the content is not UTF-8 text")
    # The read of the folder gives each content in the one form of the case
    # format: before T21 it replaced the bytes that are not UTF-8.
    (tmp_path / "t").mkdir()
    (tmp_path / "t" / "a.sql").write_bytes(b"\xff\xfeS\x00")
    (tmp_path / "t" / "b.sql").write_bytes("select \u00e9\n".encode())
    assert runner.read_tree(tmp_path / "t") == {
        "a.sql": {"base64": "//5TAA=="},
        "b.sql": "select \u00e9\n",
    }


def test_cli_case_changed_file_that_the_case_does_not_give(tmp_path):
    run = fake_run(tmp_path)
    case = cli_case(
        argv=["fix", "a.sql"],
        cwd="tmp",
        files={"a.sql": "select 1\n"},
        checks={"exit_code": 0},
    )
    out = runner.run_case(run, case)
    assert out == CaseOutcome(
        "c", FAIL, "files.a.sql: not the unchanged content: 'SELECT 1\\n'"
    )


def test_sqruff_needs_a_translation(tmp_path):
    run = fake_run(tmp_path, name="sqruff")
    out = runner.run_case(run, cli_case())
    assert out == CaseOutcome(
        "c",
        FAIL,
        "unsupported: sqlfluff CLI command 'lint' (the case has no sqruff translation)",
    )
    case = cli_case(sqruff=["lint", "-"], checks={"exit_code": 0})
    assert runner.run_case(run, case).status == PASS
    case = cli_case(
        sqruff=["lint", "-"], checks={"exit_code": 0, "violations": [{"count": 0}]}
    )
    out = runner.run_case(run, case)
    assert out.reason == "unsupported: violations check on the sqruff CLI output"


def test_sqlfluff_rs_layer(tmp_path):
    run = fake_run(tmp_path, name="sqlfluff-rs")
    run.layer_file = tmp_path / "layer.toml"
    case = cli_case(
        argv=["lint", "a.sql"],
        cwd="tmp",
        files={"a.sql": "select 1\n"},
        checks={"exit_code": 0},
    )
    case.checks["stdout"] = {
        "contains": [f"arg=lint\narg=--config\narg={run.layer_file}\narg=a.sql\n"]
    }
    # The layer goes after the command.
    assert runner.run_case(run, case) == CaseOutcome("c", PASS)
    # A command that reads no config file gets no layer.
    case = cli_case(argv=["version"], checks={"exit_code": 0})
    assert runner.run_case(run, case).status == PASS
    # T21 (trace oracle and case runner, extension 6): a case in the sqlfluff
    # root with a temporary folder, and a file that is not UTF-8 text with no
    # layer key, get the layer.
    case = cli_case(
        argv=["lint", "{tmp}/a.sql"],
        tmp_folder=True,
        files={"a.sql": file_content("select 1\n".encode("utf-32"))},
        checks={"exit_code": 0},
    )
    case.checks["stdout"] = {
        "contains": [
            f"arg=lint\narg=--config\narg={run.layer_file}\narg={{tmp}}/a.sql\n"
        ]
    }
    assert runner.run_case(run, case) == CaseOutcome("c", PASS)


@pytest.mark.parametrize(
    "case",
    [
        cli_case(argv=["lint", "--config", "x.cfg", "-"]),
        cli_case(argv=["lint", "-"], stdin="-- sqlfluff:use_rust_rules:False\n"),
        cli_case(
            argv=["lint", "a.sql"],
            cwd="tmp",
            files={
                "a.sql": "select 1\n",
                ".sqlfluff": "[sqlfluff]\nuse_rust_parser=1\n",
            },
        ),
        cli_case(
            argv=["lint", "d"],
            cwd="tmp",
            files={"d/a.sql": "-- sqlfluff:use_rust_parser:False\nselect 1\n"},
        ),
        # T21 (trace oracle and case runner, extension 6): a layer key in a
        # file that is not UTF-8 text (UTF-16 and UTF-32 have a zero byte
        # between the letters), and in the folder of a case in the sqlfluff
        # root.
        cli_case(
            argv=["lint", "a.sql"],
            cwd="tmp",
            files={
                "a.sql": file_content(
                    "-- sqlfluff:use_rust_parser:False\nselect 1\n".encode("utf-16")
                )
            },
        ),
        cli_case(
            argv=["lint", "a.sql"],
            cwd="tmp",
            files={
                "a.sql": file_content(
                    "-- sqlfluff:use_rust_rules:False\nselect 1\n".encode("utf-32")
                )
            },
        ),
        cli_case(
            argv=["lint", "{tmp}/a.sql"],
            tmp_folder=True,
            files={
                "a.sql": "select 1\n",
                ".sqlfluff": "[sqlfluff]\nuse_rust_parser=1\n",
            },
        ),
    ],
)
def test_sqlfluff_rs_layer_conflict_is_an_error(tmp_path, case):
    run = fake_run(tmp_path, name="sqlfluff-rs")
    run.layer_file = tmp_path / "layer.toml"
    out = runner.run_case(run, case)
    assert out.status == ERROR
    assert out.reason.startswith("RustConfigConflict: ")
    assert RustConfigConflict.__name__ in out.reason


# T20 (trace oracle and case runner, extension 5; goal: the trace oracle maps
# and proves the CLI calls of the CLI nodes that do not use CliRunner.invoke,
# and fails closed on each other call): a case that gives "--config FILE" gets
# the sqlfluff-rs layer in a copy of FILE, in a folder that is not a case
# folder. The binary prints the name and the text of the copy, and "outside" if
# the copy is not in the working folder (the folder of the case).
CONFIG_SCRIPT = """#!/bin/sh
while [ $# -gt 0 ]; do
  if [ "$1" = --config ]; then
    echo "file=$(basename "$2")"
    case "$2" in "$PWD"/*) echo where=inside ;; /*) echo where=outside ;; esac
    cat "$2"
  fi
  shift
done
"""
# The binary prints the path of its --config file, as sqlfluff does in some
# messages (for example "Config file '<path>' set an outdated config value").
CONFIG_PATH_SCRIPT = """#!/bin/sh
while [ $# -gt 0 ]; do
  if [ "$1" = --config ]; then echo "Config file '$2' set a value" >&$FD; fi
  shift
done
"""


@pytest.mark.parametrize(
    ("name", "text", "want"),
    [
        (
            "pyproject.toml",
            '[tool.sqlfluff.core]\nnocolor = true\nrules = ["LT03"]\n',
            {"nocolor": True, "rules": ["LT03"]},
        ),
        ("pyproject.toml", "[tool.other]\nx = 1\n", {}),
        ("x.cfg", "[sqlfluff]\nnocolor = True\n\n[sqlfluff:rules]\na = 1\n", None),
        ("x.cfg", "[sqlfluff:rules]\na = 1\n", None),
    ],
)
def test_sqlfluff_rs_layer_in_the_config_file_of_the_case(tmp_path, name, text, want):
    import configparser
    import tomllib

    run = fake_run(tmp_path, name="sqlfluff-rs")
    run.binary.write_text(CONFIG_SCRIPT)
    run.layer_file = tmp_path / "layer.toml"
    case = cli_case(
        argv=["lint", "--config", name, "-"],
        cwd="tmp",
        files={name: text},
        checks={
            "exit_code": 0,
            "stdout": {
                "contains": [f"file={name}\n", "where=outside\n"],
                "not_contains": ["{tmp}"],
            },
        },
    )
    assert runner.run_case(run, case) == CaseOutcome("c", PASS)
    # The copy: the text of the case file with the 2 keys of the layer.
    source = tmp_path / "in"
    source.mkdir()
    (source / name).write_text(text)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    layered = runner.layered_config(source / name, out_dir)
    assert layered == out_dir / name
    assert (source / name).read_text() == text
    layer = {"use_rust_parser": True, "use_rust_rules": True}
    if name == "pyproject.toml":
        data = tomllib.loads(layered.read_text())
        original = tomllib.loads(text)
        core = data["tool"]["sqlfluff"]["core"]
        assert core == {**want, **layer}
        assert {k: v for k, v in data["tool"].items() if k != "sqlfluff"} == {
            k: v for k, v in original["tool"].items() if k != "sqlfluff"
        }
    else:
        parser = configparser.ConfigParser(interpolation=None)
        parser.read_string(layered.read_text())
        assert parser["sqlfluff"]["use_rust_parser"] == "True"
        assert parser["sqlfluff"]["use_rust_rules"] == "True"
        assert parser["sqlfluff:rules"]["a"] == "1"
        if "nocolor" in text:
            assert parser["sqlfluff"]["nocolor"] == "True"


@pytest.mark.parametrize(
    ("argv", "files"),
    [
        (["lint", "--config=x.cfg", "-"], {"x.cfg": "[sqlfluff]\n"}),
        (["lint", "--config", "x.cfg", "--config", "x.cfg", "-"], {"x.cfg": ""}),
        (["lint", "--config", "missing.cfg", "-"], {}),
        (["lint", "-", "--config"], {}),
        (
            ["lint", "--config", "x.cfg", "-"],
            {"x.cfg": "[sqlfluff]\nuse_rust_rules=0\n"},
        ),
        (["lint", "--config", "x.cfg", "-"], {"x.cfg": "[sqlfluff]\n[sqlfluff]\n"}),
        # A file that is not INI, and a [sqlfluff] line that is the text of a
        # value: the copy would not be the file with only the layer added.
        (["lint", "--config", "x.cfg", "-"], {"x.cfg": "nocolor = True\n"}),
        (
            ["lint", "--config", "x.cfg", "-"],
            {"x.cfg": "[sqlfluff:rules]\na = 1\n  [sqlfluff]\n"},
        ),
        # A TOML file with a value at a table of tool.sqlfluff.core.
        (
            ["lint", "--config", "pyproject.toml", "-"],
            {"pyproject.toml": "[tool]\nsqlfluff = 1\n"},
        ),
    ],
)
def test_sqlfluff_rs_layer_in_the_config_file_fails_closed(tmp_path, argv, files):
    run = fake_run(tmp_path, name="sqlfluff-rs")
    run.layer_file = tmp_path / "layer.toml"
    case = cli_case(argv=argv, cwd="tmp", files=files)
    out = runner.run_case(run, case)
    assert out.status == ERROR, out
    assert out.reason.startswith("RustConfigConflict: ")


# An output that names the copy of the --config file is an error: the output
# of the case names the file of the case. The other tools get the file of the
# case, and their output names it.
@pytest.mark.parametrize("stream", [1, 2])
def test_sqlfluff_rs_layer_refuses_an_output_with_the_path_of_the_copy(
    tmp_path, stream
):
    run = fake_run(tmp_path, name="sqlfluff-rs")
    run.binary.write_text(CONFIG_PATH_SCRIPT)
    run.env["FD"] = str(stream)
    run.layer_file = tmp_path / "layer.toml"
    name = ("stdout", "stderr")[stream - 1]
    case = cli_case(
        argv=["lint", "--config", "{tmp}/x.cfg", "-"],
        cwd="tmp",
        files={"x.cfg": "[sqlfluff]\nnocolor = True\n"},
        checks={
            "exit_code": 0,
            name: {"equals": "Config file '{tmp}/x.cfg' set a value\n"},
        },
    )
    out = runner.run_case(run, case)
    assert out.status == ERROR, out
    assert out.reason == (
        "RustConfigConflict: the output names the copy of the --config file of the"
        " case, which has the sqlfluff-rs layer; the output of the case names the"
        " file of the case"
    )
    other = fake_run(tmp_path)
    other.binary.write_text(CONFIG_PATH_SCRIPT)
    other.env["FD"] = str(stream)
    assert runner.run_case(other, case) == CaseOutcome("c", PASS)


# sqlfluff reads the value of a key that ends with "_path" or "_dir" as a path
# from the folder of its config file (sqlfluff.core.config.file). The copy of
# the --config file is in another folder: such a file is an error, also with
# an absolute path and in the Jinja context section.
@pytest.mark.parametrize(
    ("name", "text", "keys"),
    [
        (
            "x.cfg",
            "[sqlfluff:templater:jinja]\nlibrary_path = lib\n",
            "['sqlfluff:templater:jinja:library_path']",
        ),
        (
            "x.cfg",
            "[sqlfluff]\nnocolor = True\n[sqlfluff:templater:jinja]\n"
            "Load_Macros_From_Path = a,b\n[sqlfluff:templater:dbt]\n"
            "project_dir = /abs\n",
            "['sqlfluff:templater:dbt:project_dir',"
            " 'sqlfluff:templater:jinja:Load_Macros_From_Path']",
        ),
        (
            "x.cfg",
            "[sqlfluff:templater:jinja:context]\na.my_dir = x\n",
            "['sqlfluff:templater:jinja:context:a.my_dir']",
        ),
        (
            "x.cfg",
            "[DEFAULT]\nsome_path = x\n[sqlfluff]\nnocolor = True\n",
            "['sqlfluff:some_path']",
        ),
        (
            "pyproject.toml",
            '[tool.sqlfluff.templater.jinja]\nlibrary_path = "lib"\n',
            "['templater:jinja:library_path']",
        ),
        (
            "pyproject.toml",
            '[tool.sqlfluff.core]\nnocolor = true\n"x_DIR" = "d"\n',
            "['core:x_DIR']",
        ),
    ],
)
def test_sqlfluff_rs_layer_refuses_a_path_key_of_the_config_file(
    tmp_path, name, text, keys
):
    run = fake_run(tmp_path, name="sqlfluff-rs")
    run.layer_file = tmp_path / "layer.toml"
    case = cli_case(argv=["lint", "--config", name, "-"], cwd="tmp", files={name: text})
    out = runner.run_case(run, case)
    assert out.status == ERROR, out
    assert out.reason.startswith("RustConfigConflict: the --config file ")
    assert f" of the case has the keys {keys}, which sqlfluff reads as paths" in (
        out.reason
    )
    # The other tools get the file of the case: no layer and no copy.
    assert runner.run_case(fake_run(tmp_path), case) == CaseOutcome("c", PASS)


# A key with that end in a section that sqlfluff does not read is not a path
# of sqlfluff: the case gets the layer.
@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("tox.ini", "[tool:pytest]\ncache_dir = x\n\n[sqlfluff]\nnocolor = True\n"),
        ("pyproject.toml", '[tool.other]\ncache_dir = "x"\n'),
    ],
)
def test_sqlfluff_rs_layer_with_a_path_key_of_another_tool(tmp_path, name, text):
    run = fake_run(tmp_path, name="sqlfluff-rs")
    run.binary.write_text(CONFIG_SCRIPT)
    run.layer_file = tmp_path / "layer.toml"
    case = cli_case(
        argv=["lint", "--config", name, "-"],
        cwd="tmp",
        files={name: text},
        checks={
            "exit_code": 0,
            "stdout": {"contains": [f"file={name}\n", "use_rust_parser = "]},
        },
    )
    assert runner.run_case(run, case) == CaseOutcome("c", PASS)


RUST_KEYS = "[sqlfluff]\ndialect=ansi\nuse_rust_parser=False\nuse_rust_rules=True\n"


def test_sqlfluff_rs_case_that_sets_the_layer_gets_no_layer(tmp_path):
    # T8: the .sqlfluff file of the case sets each key of the layer. The
    # trace oracle puts the layer under the case config (force_rust), so the
    # layer changes nothing and the run gets no --config.
    run = fake_run(tmp_path, name="sqlfluff-rs")
    run.layer_file = tmp_path / "layer.toml"
    case = cli_case(
        argv=["lint", "-"],
        cwd="tmp",
        files={".sqlfluff": RUST_KEYS},
        checks={
            "exit_code": 0,
            "stdout": {
                "contains": ["\narg=lint\narg=-\n"],
                "not_contains": ["--config"],
            },
        },
    )
    assert runner.case_sets_the_layer(case)
    assert runner.run_case(run, case) == CaseOutcome("c", PASS)
    # The same file in a case in the sqlfluff root is not a case file.
    assert not runner.case_sets_the_layer(cli_case(files={".sqlfluff": RUST_KEYS}))


@pytest.mark.parametrize(
    ("files", "stdin"),
    [
        # Only 1 key of the layer: the layer would change the other key.
        ({".sqlfluff": "[sqlfluff]\nuse_rust_rules=True\n"}, None),
        # The keys in another section, or with other letters.
        ({".sqlfluff": "[sqlfluff:x]\nuse_rust_parser=1\nuse_rust_rules=1\n"}, None),
        ({".sqlfluff": "[sqlfluff]\nUSE_RUST_PARSER=1\nUSE_RUST_RULES=1\n"}, None),
        # Not a config file that configparser reads.
        ({".sqlfluff": "use_rust_parser=1\nuse_rust_rules=1\n"}, None),
        # Another input also has a key of the layer.
        ({".sqlfluff": RUST_KEYS}, "-- sqlfluff:use_rust_rules:False\n"),
        (
            {".sqlfluff": RUST_KEYS, "d/.sqlfluff": "[sqlfluff]\nuse_rust_rules=1\n"},
            None,
        ),
    ],
)
def test_sqlfluff_rs_case_that_sets_the_layer_fails_closed(tmp_path, files, stdin):
    run = fake_run(tmp_path, name="sqlfluff-rs")
    run.layer_file = tmp_path / "layer.toml"
    argv = ["lint", "d", "-"] if "d/.sqlfluff" in files else ["lint", "-"]
    case = cli_case(argv=argv, cwd="tmp", files=files, stdin=stdin)
    out = runner.run_case(run, case)
    assert out.status == ERROR
    assert out.reason.startswith("RustConfigConflict: ")


def test_sqlfluff_rs_fallback_warning_is_an_error(tmp_path):
    run = fake_run(tmp_path, name="sqlfluff-rs")
    run.layer_file = tmp_path / "layer.toml"
    run.binary.write_text("#!/bin/sh\necho 'sqlfluffrs not available' >&2\n")
    out = runner.run_case(run, cli_case(checks={"exit_code": 0}))
    assert out == CaseOutcome(
        "c", ERROR, "RustParserNotUsed: sqlfluff logged 'sqlfluffrs not available'"
    )


# api cases through an adapter.


def api_case(function: str, checks: dict, **kwargs) -> Case:
    return Case("c", "api", checks, function=function, sql="select 1\n", **kwargs)


def test_api_lint_defaults_of_the_simple_api(tmp_path):
    run = fake_run(tmp_path)
    run.adapter = FakeAdapter(violations=[V3])
    case = api_case("lint", {"violations": [{"select": {"code": "LT01"}, "count": 1}]})
    assert runner.run_case(run, case).status == PASS
    # No dialect and no rules: the simple API uses ansi and all rules.
    assert run.adapter.calls == [("lint", "select 1\n", ["all"], "ansi", None)]


def test_api_lint_gives_rules_dialect_and_exclude_rules(tmp_path):
    run = fake_run(tmp_path)
    run.adapter = FakeAdapter(violations=[])
    case = api_case(
        "lint",
        {"violations": [{"count": 0}]},
        rules=["CV02"],
        dialect="mysql",
        exclude_rules=["LT01", "LT02"],
        config={"rules": {"x": 1}},
    )
    assert runner.run_case(run, case).status == PASS
    config = {"rules": {"x": 1}, "core": {"exclude_rules": "LT01,LT02"}}
    assert run.adapter.calls == [("lint", "select 1\n", ["CV02"], "mysql", config)]
    # The case config does not change.
    assert case.config == {"rules": {"x": 1}}


def test_api_case_reads_only_the_output_fields_of_the_tool(tmp_path):
    run = fake_run(tmp_path, name="sqruff")
    run.adapter = FakeAdapter(violations=[V3])
    run.adapter.lint_fields = frozenset({"code", "description"})
    case = api_case(
        "lint",
        {"violations": [{"select": {"code": "LT01", "warning": False}, "count": 1}]},
    )
    assert runner.run_case(run, case) == CaseOutcome(
        "c", FAIL, "unsupported: output field warning"
    )


def test_api_fix(tmp_path):
    run = fake_run(tmp_path)
    run.adapter = FakeAdapter(fixed="SELECT 1\n")
    assert runner.run_case(run, api_case("fix", {"fixed": "SELECT 1\n"})).status == PASS
    out = runner.run_case(run, api_case("fix", {"fixed": "select 1\n"}))
    assert out == CaseOutcome("c", FAIL, "fixed: the text is 'SELECT 1\\n'")
    run.adapter = FakeAdapter(errors=["exit code 2: boom"])
    out = runner.run_case(run, api_case("fix", {"fixed": "x"}))
    assert out == CaseOutcome("c", ERROR, "RuntimeError: exit code 2: boom")


def test_run_nodes_keeps_the_order_and_refuses_an_unknown_tool():
    nodes = [Node(f"n{i}", "rules", "f.yml", []) for i in range(5)]
    adapters = {"sqlfluff": FakeAdapter()}
    adapters["sqlfluff"].binary = Path("/bin/true")
    out = runner.run_nodes(nodes, ["sqlfluff"], jobs=3, adapters=adapters)
    assert [n.id for n in out["sqlfluff"]] == [n.id for n in nodes]
    with pytest.raises(ValueError, match="unknown tools"):
        runner.run_nodes(nodes, ["sqll"], adapters=adapters)
