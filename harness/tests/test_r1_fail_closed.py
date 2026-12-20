"""Tests of the list of the fail-closed points of sqll and their behavior
in the 2 modes (scripts/release/fail_closed.py; results/R1/fail-closed.json;
docs/decisions/r1-release.md, item 1). Task T3 (goal of the task: in the
default mode, the default config `rules = all` lints with the rules that
sqll has and names each other selected rule; the strict mode does not
change) of R1 (first usable release: a released, installable sqll binary
that the human owner can run on real SQL projects now, and a release
process for each later version).

crates/sqll/tests/cli.rs runs each case of the record with the sqll binary
in the 2 modes. These tests check the list against the code and the record
against the list."""

import importlib.util
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "release" / "fail_closed.py"
CLI_TEST = REPO_ROOT / "crates" / "sqll" / "tests" / "cli.rs"


def load():
    spec = importlib.util.spec_from_file_location("fail_closed", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["fail_closed"] = module
    spec.loader.exec_module(module)
    return module


fc = load()
RECORD = json.loads(fc.RECORD_FILE.read_text("utf8"))
C13 = json.loads((REPO_ROOT / "results" / "S3b" / "C13-cli.json").read_text("utf8"))
# The rules of the BASE binary, and the rules that sqll has after BASE.
BASE_RULES = ("CP01", "CP03", "CP04")
AFTER_BASE = tuple(RECORD["rules_after_base"])
SQLL_RULES = tuple(sorted(BASE_RULES + AFTER_BASE))


def cases():
    for p in RECORD["points"]:
        for c in p["cases"]:
            default = c["strict"] if c["default"] == "strict" else c["default"]
            yield p, c, c["strict"], default


def case_of(name: str) -> tuple[dict, dict]:
    """(strict result, default result) of a case."""
    found = [(s, d) for _, c, s, d in cases() if c["name"] == name]
    assert len(found) == 1, name
    return found[0]


def test_each_fail_closed_site_of_the_code_is_in_the_list():
    found = fc.scan()
    listed = fc.site_points()
    new = sorted(set(found) - set(listed) - set(fc.PLUMBING))
    gone = sorted((set(listed) | set(fc.PLUMBING)) - set(found))
    assert not new, f"new fail-closed sites: add each to a point of POINTS: {new}"
    assert not gone, f"the list has sites that the code does not have: {gone}"
    # The count of each site: a new point in a function of the list changes it.
    assert found == RECORD["sites"]
    assert sum(found.values()) == 51


def test_the_scan_finds_a_new_site(tmp_path):
    for folder in fc.SCAN_DIRS:
        (tmp_path / folder).mkdir(parents=True)
    source = tmp_path / "crates" / "sqll_cli" / "src" / "new.rs"
    source.write_text(
        "// unsupported( in a comment is no site\n"
        "pub fn unsupported(item: &str) -> Error {\n    todo!()\n}\n"
        "fn first() -> Result<(), Error> {\n"
        '    Err(unsupported("x", "y"))\n}\n'
        "impl Run {\n    pub(crate) fn second(&self) -> Result<(), LintError> {\n"
        '        Err(LintError::Unsupported("x".into()))\n    }\n}\n'
        "const OPTS: &[Opt] = &[\n"
        '    args::not_yet(&["--x"], Kind::Flag),\n'
        '    args::not_yet_verbosity(&["-v"], "why"),\n];\n'
        "fn mode(m: Mode) -> bool {\n    m == Mode::Default\n}\n"
        "#[cfg(test)]\nmod tests {\n    fn t() {\n"
        '        unsupported("in a test", "no site");\n    }\n}\n',
        "utf8",
    )
    rel = "crates/sqll_cli/src/new.rs"
    assert fc.scan(tmp_path) == {
        f"{rel}:first": 1,
        f"{rel}:second": 1,
        f"{rel}:OPTS": 2,
    }
    assert fc.scan_modes(tmp_path) == {f"{rel}:mode": 1}
    assert not set(fc.scan(tmp_path)) & (set(fc.site_points()) | set(fc.PLUMBING))


def test_each_place_that_reads_the_mode_is_in_the_list():
    """The default mode can change the behavior only where the code reads
    the mode. A point of the class "error" has no such place."""
    found = fc.scan_modes()
    assert sorted(found) == sorted(fc.MODE_SITES)
    assert RECORD["mode_sites"] == fc.MODE_SITES
    mode_files = {key.split(":")[0] for key in found}
    # A point with no case: its sites do not read the mode.
    for p in fc.POINTS:
        if p["no_case"]:
            assert p["class"] == fc.ERROR, p["id"]
            for site in p["sites"]:
                assert site not in found, (p["id"], site)
    assert mode_files == {
        "crates/sqll_cli/src/args.rs",
        "crates/sqll_cli/src/info.rs",
        "crates/sqll_cli/src/lint/file.rs",
        "crates/sqll_cli/src/strict.rs",
    }


def test_the_record_has_each_point_and_case_of_the_script():
    assert RECORD["kind"] == fc.KIND and RECORD["format"] == fc.FORMAT
    assert fc.dumps(RECORD) == fc.RECORD_FILE.read_text("utf8")
    assert RECORD["classes"] == fc.CLASSES
    assert RECORD["plumbing"] == fc.PLUMBING
    assert [p["id"] for p in RECORD["points"]] == [p["id"] for p in fc.POINTS]
    assert len({p["id"] for p in fc.POINTS}) == len(fc.POINTS)
    n = 0
    for got, want in zip(RECORD["points"], fc.POINTS, strict=True):
        for key in ("id", "what", "class", "sites", "message", "note", "no_case"):
            assert got[key] == want[key], (want["id"], key)
        assert len(got["cases"]) == len(want["cases"]), want["id"]
        for g, w in zip(got["cases"], want["cases"], strict=True):
            n += 1
            for key in ("name", "files", "cwd", "args", "stdin", "raw"):
                assert g[key] == w[key], (want["id"], w["name"], key)
    assert RECORD["cases"] == n == 105
    names = [c["name"] for p in fc.POINTS for c in p["cases"]]
    assert len(set(names)) == len(names)


def test_each_point_has_a_case_for_the_2_modes_or_a_reason():
    for p in RECORD["points"]:
        assert p["class"] in fc.CLASSES, p["id"]
        assert bool(p["cases"]) != bool(p["no_case"]), p["id"]
        if p["class"] != fc.NONE and p["id"] != "sqlfluff-refuses":
            assert p["sites"], p["id"]
            assert p["message"], p["id"]
    without = sorted(p["id"] for p in RECORD["points"] if not p["cases"])
    assert without == [
        "file-4-gib",
        "rule-alias-no-code",
        "rule-fix-of-node",
        "runaway-limit",
    ]


def test_each_recorded_case_obeys_the_class_of_its_point():
    problems = []
    counts = {}
    for p, c, strict, default in cases():
        problems += fc.class_problems(p, c, strict, default)
        counts[p["class"]] = counts.get(p["class"], 0) + 1
        if p["class"] in (fc.ERROR, fc.NONE):
            assert c["default"] == "strict", c["name"]
        else:
            assert c["default"] != "strict", c["name"]
    assert not problems, problems
    assert counts == {fc.NOT_CHECKED: 26, fc.WARNING: 10, fc.ERROR: 53, fc.NONE: 16}


def test_the_rules_after_base_are_the_other_rules_of_sqll():
    """The record gives the rules that sqll has and BASE does not have.
    `sqll rules` in the default mode gives each rule of sqll."""
    _, default = case_of("rules, default rules")
    have = re.findall(r"^([A-Z]{2}\d\d): ", default["stdout"], re.M)
    assert have == list(SQLL_RULES)
    assert sorted(set(have) - set(BASE_RULES)) == RECORD["rules_after_base"]
    # A strict result names no rule of sqll in a list of the rules that
    # sqll does not have.
    lists = 0
    for _, c, strict, _ in cases():
        for found in fc.RULE_LIST.findall(strict["stderr"]):
            lists += 1
            assert not set(found.split(", ")) & set(SQLL_RULES), c["name"]
    assert lists >= 15


def test_the_rule_codes_after_base_leave_a_list_of_the_base_output():
    base = {
        "exit_code": 2,
        "stdout": "",
        "stderr": "Error: unsupported: rules AL01, CP02, CP05, CV01: sqll does not "
        "have them yet (S5)\n",
        "after": {},
    }
    assert fc.less_rules(base, []) == base
    got = fc.less_rules(base, ["CP02", "CP05"])
    assert got == {
        **base,
        "stderr": "Error: unsupported: rules AL01, CV01: sqll does not have them "
        "yet (S5)\n",
    }
    # Only a list of the strict error changes.
    other = {
        **base,
        "stderr": "sqll: not checked: CP02 (a reason).\n",
        "stdout": "CP02",
    }
    assert fc.less_rules(other, ["CP02"]) == other


def test_the_strict_results_are_the_output_of_main():
    assert RECORD["base"]["commit"] == fc.BASE_COMMIT == "c652430"
    assert RECORD["base"]["built_at"] == fc.BUILT_AT
    assert RECORD["base"]["build"]["sqlfluff"] == "4.4.0"
    assert len(RECORD["base"]["build"]["sha256"]) == 64
    c13 = RECORD["c13"]
    assert c13["count"] == C13["count"] == 144
    assert c13["strict_equal_to_base"] == 144
    marks = {s["name"]: s["sqll"] for s in C13["scenarios"]}
    # Each scenario that is not the sqlfluff result has the result of main.
    assert sorted(s["name"] for s in c13["scenarios"]) == sorted(
        name for name, mark in marks.items() if mark is not None
    )
    assert len(c13["scenarios"]) == 24
    for s in c13["scenarios"]:
        assert s["mark"] == marks[s["name"]]
        assert s["strict"]["exit_code"] == 2, s["name"]
        if s["mark"] == "unsupported":
            assert "unsupported: " in s["strict"]["stderr"], s["name"]


def test_the_default_mode_changes_only_8_c13_scenarios():
    c13 = RECORD["c13"]
    assert c13["default"] == fc.C13_DEFAULT
    changed = {s["name"]: s for s in c13["scenarios"] if s["default"] != "strict"}
    assert sorted(changed) == sorted(fc.C13_DEFAULT)
    ids = {p["id"]: p for p in fc.POINTS}
    for name, s in changed.items():
        assert s["mark"] == "unsupported"
        point = ids[s["point"]]
        assert s["point"] == fc.C13_DEFAULT[name]
        scenario = {"name": name}
        assert not fc.class_problems(point, scenario, s["strict"], s["default"]), name


def rules_of_sqlfluff() -> list[str]:
    """The 79 rule codes of the pinned sqlfluff (`sqlfluff rules`, C13)."""
    stdout = next(s for s in C13["scenarios"] if s["name"] == "rules default")["stdout"]
    return re.findall(r"^([A-Z]{2}\d\d): ", stdout, re.M)


def test_the_lines_and_the_keys_are_those_of_item_3():
    codes = rules_of_sqlfluff()
    assert len(codes) == 79
    missing = [c for c in codes if c not in SQLL_RULES]
    line = (
        f"sqll: not checked: {len(missing)} of 79 selected rules "
        "(sqll does not have them yet): "
        + ", ".join(missing)
        + ". Use --strict to stop instead.\n"
    )
    for name, code in (
        ("lint, default rules", 1),
        ("fix, default rules", 0),
        ("rules, default rules", 0),
        ("lint stdin, default rules", 1),
        ("lint json, default rules", 1),
        ("lint yaml, default rules", 1),
        ("lint github-annotation, default rules", 1),
        ("lint github-annotation-native, default rules", 1),
        ("lint none, default rules", 1),
    ):
        strict, default = case_of(name)
        assert strict["exit_code"] == 2, name
        assert strict["stdout"] in ("", "==== finding fixable violations ====\n"), name
        assert strict["stderr"].startswith(
            "Error: unsupported: rules " + ", ".join(missing[:2]) + ", "
        ), name
        assert default["exit_code"] == code, name
        # One line for each run.
        assert default["stderr"] == line, name
    # The strict mode writes none of the lines and none of the keys.
    for _, c, strict, _ in cases():
        text = strict["stdout"] + strict["stderr"]
        for marker in ("not checked", "rules_not_checked", "sqll: warning", "::notice"):
            assert marker not in text, (c["name"], marker)

    # json: the sqlfluff keys do not change. The record with the default
    # rules is the record with --rules CP01,CP03,CP04, the timings of the
    # rules after BASE (no violation in a.sql), and the new key, last.
    _, with_all = case_of("lint json, default rules")
    _, with_three = case_of("lint json, a violation")
    got = json.loads(with_all["stdout"])
    want = json.loads(with_three["stdout"])
    assert len(got) == len(want) == 1
    assert list(got[0]) == [*want[0], "rules_not_checked"]
    assert got[0].pop("rules_not_checked") == sorted(missing)
    rule_timings = [k for k in got[0]["timings"] if re.fullmatch(r"[A-Z]{2}\d\d", k)]
    assert rule_timings == list(SQLL_RULES)
    for code in AFTER_BASE:
        assert got[0]["timings"].pop(code) == 0.0
    assert got == want
    assert "rules_not_checked" not in with_three["stdout"]

    # yaml: the same.
    _, with_all = case_of("lint yaml, default rules")
    _, with_three = case_of("lint yaml, a violation")
    tail = "  rules_not_checked:\n" + "".join(f"  - {c}\n" for c in sorted(missing))
    assert with_three["stdout"].endswith("\n\n")
    stdout = with_all["stdout"]
    for code in AFTER_BASE:
        assert stdout.count(f"    {code}: 0.0\n") == 1
        stdout = stdout.replace(f"    {code}: 0.0\n", "")
    assert stdout == with_three["stdout"][:-1] + tail + "\n"

    # github-annotation-native: one notice line with no file, last.
    _, with_all = case_of("lint github-annotation-native, default rules")
    _, with_three = case_of("lint github-annotation-native, a violation")
    notice = (
        "::notice title=sqll rules not checked::" + ", ".join(sorted(missing)) + "\n"
    )
    assert with_all["stdout"] == with_three["stdout"] + notice

    # human, github-annotation, and none: stderr only.
    for name, plain in (
        ("lint, default rules", "lint, a violation"),
        ("fix, default rules", "fix"),
    ):
        assert case_of(name)[1]["stdout"] == case_of(plain)[1]["stdout"], name
        assert case_of(name)[1]["after"] == case_of(plain)[1]["after"], name
    assert case_of("fix, default rules")[1]["after"] == {"a.sql": "SELECT a FROM b\n"}
    _, default = case_of("lint github-annotation, default rules")
    assert "not checked" not in default["stdout"]
    assert case_of("lint none, default rules")[1]["stdout"] == ""


def test_the_config_of_each_file_gives_its_own_rules_not_checked():
    _, default = case_of("lint json, 2 configs select other rules")
    records = {r["filepath"]: r for r in json.loads(default["stdout"])}
    assert records["a.sql"]["rules_not_checked"] == ["LT01"]
    # The config of d selects CP01, AL01, and LT02.
    other = [c for c in ("AL01", "LT02") if c not in SQLL_RULES]
    assert records["d/b.sql"]["rules_not_checked"] == other
    # No key if each selected rule is checked.
    assert "rules_not_checked" not in records["e/c.sql"]
    assert default["stderr"].splitlines() == [
        "sqll: not checked: 1 of 2 selected rules (sqll does not have them yet): LT01. "
        "Use --strict to stop instead.",
        f"sqll: not checked: {len(other)} of 3 selected rules (sqll does not have them "
        f"yet): {', '.join(other)}. Use --strict to stop instead.",
    ]
    _, default = case_of("lint github-annotation-native, 2 configs select other rules")
    assert default["stdout"].endswith(
        "::endgroup::\n::notice title=sqll rules not checked::"
        + ", ".join(sorted(["LT01", *other]))
        + "\n"
    )
    assert default["stdout"].count("::notice") == 1


def test_a_rule_that_sqll_cannot_run_with_its_config_has_its_reason():
    why = (
        "setting ignore_words_regex = '^sel': sqll does not have the Python regex "
        "module (S5)"
    )
    line = f"sqll: not checked: CP01 ({why}).\n"
    for name in (
        "lint, ignore_words_regex",
        "fix, ignore_words_regex",
        "rules, ignore_words_regex",
        "lint json, ignore_words_regex",
    ):
        strict, default = case_of(name)
        assert strict["stderr"] == f"Error: unsupported: {why}\n", name
        assert strict["exit_code"] == 2
        assert default["exit_code"] == 0, name
        assert default["stderr"] == line, name
    _, default = case_of("lint json, ignore_words_regex")
    (record,) = json.loads(default["stdout"])
    # CP01 is not checked: its violation of the control case is not there.
    assert record["violations"] == []
    assert record["rules_not_checked"] == ["CP01"]
    assert sorted(set(record["timings"]) & set(SQLL_RULES)) == ["CP03", "CP04"]
    (control,) = json.loads(case_of("lint json, a violation")[1]["stdout"])
    assert [v["code"] for v in control["violations"]] == ["CP01"]
    # `sqll rules` gives the rules that sqll can run.
    _, default = case_of("rules, ignore_words_regex")
    assert re.findall(r"^([A-Z]{2}\d\d): ", default["stdout"], re.M) == ["CP03"]
    # With the default rules: the 2 kinds of line, and one sorted key.
    _, default = case_of("lint yaml, default rules and ignore_words_regex")
    first, second = default["stderr"].splitlines()
    missing = 79 - len(SQLL_RULES)
    assert first.startswith(f"sqll: not checked: {missing} of 79 selected rules ")
    assert second == line.strip()
    codes = re.findall(r"^  - ([A-Z]{2}\d\d)$", default["stdout"], re.M)
    assert len(codes) == missing + 1 and codes == sorted(codes) and "CP01" in codes


def test_a_rule_code_that_sqlfluff_refuses_keeps_the_sqlfluff_behavior():
    for name in (
        "lint, a rule code that sqlfluff does not have",
        "lint, only a rule code that sqlfluff does not have",
        "rules, a rule code that sqlfluff does not have",
    ):
        strict, default = case_of(name)
        assert default == strict, name
        text = default["stdout"] + default["stderr"]
        assert "Tried to allowlist unknown rule references: ['XX99']" in text, name
        assert "not checked" not in text and "rules_not_checked" not in text, name
    strict, default = case_of("lint, a bad value for a rule that sqll does not have")
    first = next(c for c in rules_of_sqlfluff() if c not in SQLL_RULES)
    assert strict["stderr"].startswith(f"Error: unsupported: rules {first}, ")
    assert default["exit_code"] == 2
    assert default["stderr"] == (
        "\nUser Error: Invalid option 'maybe' for ignore_comment_lines configuration. "
        "Must be one of [True, False]\n"
    )


def test_a_speed_or_verbosity_setting_is_a_warning_in_the_default_mode_only():
    end = " Use --strict to stop instead.\n"
    for name, item, why in (
        (
            "lint, processes = 2",
            "2 processes",
            "sqll lints one file at a time (processes 1)",
        ),
        ("lint, -p 2", "2 processes", "sqll lints one file at a time (processes 1)"),
        (
            "lint, -v",
            "option -v",
            "sqll lint and fix write no verbose output (verbose 0 only)",
        ),
        (
            "fix, --verbose",
            "option --verbose",
            "sqll lint and fix write no verbose output (verbose 0 only)",
        ),
        (
            "lint, verbose = 2",
            "setting core:verbose = 2",
            "sqll lint and fix write no verbose output (verbose 0 only)",
        ),
    ):
        strict, default = case_of(name)
        assert strict["exit_code"] == 2 and strict["stdout"] == "", name
        assert strict["stderr"].startswith(f"Error: unsupported: {item}. "), name
        assert "warning" not in strict["stderr"], name
        assert default["stderr"] == f"sqll: warning: {item}. {why}.{end}", name
        assert default["exit_code"] in (0, 1), name
    # The output of the run is that of a run with no such setting.
    assert case_of("lint, -v")[1]["stdout"] == case_of("lint, a violation")[1]["stdout"]
    assert (
        case_of("lint, verbose = 2")[1]["stdout"]
        == (case_of("lint, a violation")[1]["stdout"])
    )


def test_the_design_record_has_the_table_of_the_points():
    text = fc.DOC.read_text("utf8")
    assert fc.table() in text
    for p in fc.POINTS:
        if p["class"] != fc.NONE:
            assert f"| `{p['id']}` |" in text, p["id"]


def test_the_cli_test_runs_each_case_of_the_record():
    text = CLI_TEST.read_text("utf8")
    for name in (
        "each_case_of_the_fail_closed_list_gives_its_record_in_each_mode",
        "the_strict_mode_of_a_c13_scenario_is_the_output_of_main",
        "each_c13_scenario_in_the_default_mode_is_the_strict_mode_or_its_record",
        "the_strict_mode_keeps_each_fail_closed_point_of_the_start_data",
    ):
        assert f"fn {name}()" in text, name
    assert "results/R1/fail-closed.json" in text
