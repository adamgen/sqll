"""The S6 fixture set (docs/decisions/s6-templaters.md, "Set").

S6: templater parity (sqll passes 100% of the placeholder and Python
format-string templater fixtures that do not need a Python runtime).

results/S6/scope.json must be the output of scripts/s6/inventory.py on the
pinned submodule, and the counts in the design record and in status/S6.md
must be its counts.
"""

import ast
import datetime
import importlib.util
import json
import os
import re
import subprocess
import sys
import textwrap
from collections import Counter
from pathlib import Path

import pytest
from conftest import ci_module, needs

from sqll_harness.paths import REPO_ROOT, SQLFLUFF_ROOT, tools_dir
from sqll_harness.s6.scope import load_cases as load_s6_cases

SCRIPTS = REPO_ROOT / "scripts" / "s6"
INVENTORY = SCRIPTS / "inventory.py"
UNIT_NODES = SCRIPTS / "unit_nodes.py"
SCOPE_FILE = REPO_ROOT / "results" / "S6" / "scope.json"
SCOPE = json.loads(SCOPE_FILE.read_text("utf8"))
DESIGN_FILE = REPO_ROOT / "docs" / "decisions" / "s6-templaters.md"
STATUS_FILE = REPO_ROOT / "status" / "S6.md"
SUMMARY = json.loads((REPO_ROOT / "results" / "s1" / "summary.json").read_text("utf8"))
oracle = needs("sqlfluff-oracle/bin/python")


def load_script(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


inventory = load_script("s6_inventory", INVENTORY)
s6common = load_script("s6common", SCRIPTS / "s6common.py")

# The S6 set of sqlfluff 4.4.0.
COUNTS = {
    "templater_suite": {
        "total": 43,
        "jinja": 43,
        "placeholder": 0,
        "python": 0,
        "needs_python": 3,
    },
    "placeholder_nodes": {
        "total": 26,
        "black_box": 26,
        "internal": 0,
        "needs_python_runtime": 0,
    },
    "python_nodes": {
        "total": 53,
        "black_box": 28,
        "internal": 25,
        "needs_python_runtime": 0,
    },
    "rule_cases": {"total": 13, "placeholder": 12, "python": 1},
    "fixtures_not_in_set": 1,
    "fixture_configs": 9,
    "other_tests": 7,
    "s6_black_box": 54,
    "s6_internal": 25,
}


def flat(counts: dict, prefix: str = "") -> dict[str, int]:
    out = {}
    for key, value in counts.items():
        if isinstance(value, dict):
            out |= flat(value, f"{prefix}{key}.")
        else:
            out[f"{prefix}{key}"] = value
    return out


def section(text: str, title: str) -> str:
    """The text of the section "## <title>" or "### <title>"."""
    match = re.search(rf"^#+ {re.escape(title)}\n(.*?)(?=^#+ |\Z)", text, re.M | re.S)
    assert match, title
    return match.group(1)


def doc_counts(text: str) -> dict[str, int]:
    """The rows "| `key` | value |" of the section "Set"."""
    rows = re.findall(r"^\| `([\w.]+)` \| (\d+) \|$", section(text, "Set"), re.M)
    keys = [k for k, _ in rows]
    assert len(keys) == len(set(keys)), "a count is twice in the table"
    return {k: int(v) for k, v in rows}


def differences(recorded: str, output: str) -> list[str]:
    """What is different between the recorded scope and a new output."""
    if recorded == output:
        return []
    a, b = json.loads(recorded), json.loads(output)
    out = [f"key {k}" for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
    ids_a = Counter(n["id"] for n in a.get("nodes", []))
    ids_b = Counter(n["id"] for n in b.get("nodes", []))
    out += [f"only recorded: {i}" for i in sorted((ids_a - ids_b).elements())]
    out += [f"only output: {i}" for i in sorted((ids_b - ids_a).elements())]
    return out or ["the text is different"]


def run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run(
        list(args), capture_output=True, text=True, env=env, cwd=cwd, check=False
    )


ORACLE_PYTHON = str(tools_dir() / "sqlfluff-oracle" / "bin" / "python")


# The recorded scope is the inventory output.


@oracle
def test_recorded_scope_is_the_inventory_output():
    proc = run(sys.executable, str(INVENTORY))
    assert proc.returncode == 0, proc.stderr[-3000:]
    assert differences(SCOPE_FILE.read_text("utf8"), proc.stdout) == []
    check = run(str(REPO_ROOT / "scripts" / "check-submodule"), "after the inventory")
    assert check.returncode == 0, check.stderr


def test_write_needs_the_pinned_submodule(tmp_path):
    proc = run(sys.executable, str(INVENTORY), "--write", "--root", str(tmp_path))
    assert proc.returncode == 2
    assert "--write needs the pinned submodule" in proc.stderr


def test_a_changed_scope_is_not_the_inventory_output():
    text = SCOPE_FILE.read_text("utf8")
    assert differences(text, text) == []
    data = json.loads(text)
    dropped = dict(data, nodes=data["nodes"][1:])
    assert differences(
        text, json.dumps(dropped, ensure_ascii=False, indent=1) + "\n"
    ) == [
        "key nodes",
        f"only recorded: {data['nodes'][0]['id']}",
    ]
    changed = json.loads(text)
    changed["counts"]["s6_black_box"] = 53
    assert differences(
        text, json.dumps(changed, ensure_ascii=False, indent=1) + "\n"
    ) == ["key counts"]
    assert differences(text, text.replace("\n", "\n ", 1)) == ["the text is different"]


# The counts.


def test_counts():
    assert SCOPE["counts"] == COUNTS
    assert inventory.counts(SCOPE) == SCOPE["counts"]
    assert SCOPE["sqlfluff"] == "4.4.0"
    assert SCOPE["commit"] == "0348222a3bcdb0226563f7349c5a39beb0641955"
    assert SCOPE["license"] == {
        "name": "MIT",
        "copyright": "Copyright (c) 2018-2026 Alan Cruickshank",
        "file": "LICENSE.md",
        "record": "THIRD_PARTY.md",
    }
    assert len({n["id"] for n in SCOPE["nodes"]}) == len(SCOPE["nodes"])
    for node in SCOPE["nodes"]:
        assert node["id"].split("::")[0] == node["file"]
        assert node["id"].split("::")[1].split("[")[0] == node["function"]
    functions = Counter(f"{n['file']}::{n['function']}" for n in SCOPE["nodes"])
    assert {k: v["nodes"] for k, v in SCOPE["functions"].items()} == dict(functions)


@pytest.mark.parametrize("path", [DESIGN_FILE, STATUS_FILE], ids=["design", "status"])
def test_documents_give_the_counts(path):
    assert doc_counts(path.read_text("utf8")) == flat(SCOPE["counts"])


def test_a_changed_count_in_a_document_is_found():
    text = STATUS_FILE.read_text("utf8")
    changed = text.replace("| `s6_black_box` | 54 |", "| `s6_black_box` | 55 |")
    assert changed != text
    assert doc_counts(changed) != flat(SCOPE["counts"])
    dropped = text.replace("| `s6_internal` | 25 |\n", "")
    assert dropped != text
    assert doc_counts(dropped) != flat(SCOPE["counts"])


def templater_error_nodes() -> list[str]:
    """The black-box python nodes that give a templater error: a case of
    the node checks the TMP violation of lint. T15 (the TMP violation of a
    templater error) of S6 has them; T8 (sqll passes the 24 black-box
    python nodes that give a templated file) of S6 has the other nodes."""
    return [
        node.id
        for node in load_s6_cases().nodes
        if node.group == "python"
        and any(
            v.get("select") == {"code": "TMP"}
            for case in node.cases
            for v in case.checks.get("violations", [])
        )
    ]


def prose(counts: dict, scope: dict) -> dict[str, list[tuple[str, str]]]:
    """The numbers in the prose of the documents, as (section, phrase)."""
    errors = len(templater_error_nodes())
    suite = counts["templater_suite"]
    ph, py, rc = (
        counts["placeholder_nodes"],
        counts["python_nodes"],
        counts["rule_cases"],
    )
    nodes = ph["total"] + py["total"]
    needs = ph["needs_python_runtime"] + py["needs_python_runtime"]
    yaml_files = sum(1 for f in scope["fixture_configs"] if f["owner"] == "S5")
    return {
        "design": [
            ("Decisions", f"is the {counts['s6_black_box']} black-box nodes of the"),
            ("Decisions", f"The {counts['s6_internal']} internal nodes are a separate"),
            ("Decisions", f"The {rc['total']} rule fixture cases have their exit"),
            ("Decisions", f"The {suite['total']} cases of the templater suite"),
            ("Decisions", f"count only the {counts['s6_black_box']} black-box nodes"),
            ("Decisions", f"classifies {needs} of {nodes} nodes"),
            ("Decisions", f"3. The {counts['s6_internal']} internal nodes."),
            (
                "Set",
                f"{suite['placeholder'] + suite['python']} of {suite['total']} cases"
                " use the placeholder or python templater",
            ),
            ("Set", f"{suite['needs_python']} cases also have the tag"),
            (
                "Set",
                f"The {counts['fixture_configs']} `fixture_configs` are their"
                f" {yaml_files} YAML files",
            ),
            (
                "Needs a Python runtime",
                f"give the same {suite['needs_python']} templater suite cases",
            ),
            ("Internal nodes", f"The {py['internal']} internal nodes call"),
            ("Internal nodes", f"exclude the {py['internal']} nodes"),
        ],
        "status": [
            ("Tasks", f"Convert the {ph['black_box']} placeholder nodes"),
            ("Tasks", f"Convert the {py['black_box']} black-box python nodes"),
            ("Tasks", f"sqll passes the {ph['black_box']} placeholder cases"),
            ("Tasks", f"Rust unit tests of the {py['internal']} internal nodes"),
            ("Tasks", f"The {py['internal']} internal nodes pass"),
            (
                "Tasks",
                f"sqll passes the {py['black_box'] - errors} black-box python nodes "
                "that give a templated file",
            ),
            (
                "Tasks",
                f"sqll passes the {errors} black-box python nodes that give a "
                "templater error",
            ),
            ("Tasks", f"of the {rc['total']} rule fixture cases"),
            ("Parity now", f"All {suite['jinja']} are Jinja cases"),
            ("Known failures", f"Each of the {suite['total']} templater suite cases"),
            ("Known failures", f"{suite['needs_python']} of them also have the tag"),
        ],
    }


def missing_prose(text: str, phrases: list[tuple[str, str]]) -> list[str]:
    return [
        phrase
        for title, phrase in phrases
        if phrase not in " ".join(section(text, title).split())
    ]


@pytest.mark.parametrize("path", [DESIGN_FILE, STATUS_FILE], ids=["design", "status"])
def test_documents_give_the_numbers_in_the_prose(path):
    key = "design" if path == DESIGN_FILE else "status"
    phrases = prose(SCOPE["counts"], SCOPE)[key]
    assert missing_prose(path.read_text("utf8"), phrases) == []


def test_a_changed_number_in_the_prose_is_found():
    phrases = prose(SCOPE["counts"], SCOPE)
    design = DESIGN_FILE.read_text("utf8")
    changed = design.replace(
        "The 25 internal nodes are a separate", "The 26 internal nodes are a separate"
    )
    assert changed != design
    assert missing_prose(changed, phrases["design"]) == [
        "The 25 internal nodes are a separate"
    ]
    status = STATUS_FILE.read_text("utf8")
    changed = status.replace("Convert the 28 black-box", "Convert the 27 black-box")
    assert changed != status
    assert missing_prose(changed, phrases["status"]) == [
        "Convert the 28 black-box python nodes"
    ]
    counts = json.loads(json.dumps(SCOPE["counts"]))
    counts["s6_internal"] = 26
    assert missing_prose(design, prose(counts, SCOPE)["design"]) == [
        "The 26 internal nodes are a separate",
        "3. The 26 internal nodes.",
    ]


# The license record of the test data (G4: external test data has its
# source, version, and license).


def test_license_is_the_license_file_of_the_submodule():
    found, problems = inventory.license_of(SQLFLUFF_ROOT)
    assert problems == []
    assert found == SCOPE["license"]
    text = (SQLFLUFF_ROOT / "LICENSE.md").read_text("utf8")
    assert text.startswith("MIT License\n")
    assert f"\n{found['copyright']}\n" in text


def test_license_fails_closed(tmp_path):
    assert inventory.license_of(tmp_path)[1] == [
        "LICENSE.md: not found in the sqlfluff checkout"
    ]
    (tmp_path / "LICENSE.md").write_text("Apache License\n\nCopyright x\n", "utf8")
    assert inventory.license_of(tmp_path)[1] == [
        "LICENSE.md: not the MIT license with a copyright line"
    ]
    (tmp_path / "LICENSE.md").write_text("MIT License\n\nno line\n", "utf8")
    assert inventory.license_of(tmp_path)[1] == [
        "LICENSE.md: not the MIT license with a copyright line"
    ]


def third_party_record() -> str:
    """The paragraph of THIRD_PARTY.md that names the S6 scripts."""
    text = (REPO_ROOT / "THIRD_PARTY.md").read_text("utf8")
    found = [p for p in text.split("\n\n") if p.startswith("`scripts/s6/inventory.py`")]
    assert len(found) == 1
    return " ".join(found[0].split())


def missing_in_record(record: str) -> list[str]:
    """The facts that the THIRD_PARTY.md record of the S6 scripts does not give."""
    want = [
        "`scripts/s6/inventory.py`",
        "`scripts/s6/unit_nodes.py`",
        "`results/S6/scope.json`",
        "`third_party/sqlfluff/LICENSE.md`",
        "`license`",
        f"sqlfluff {SCOPE['sqlfluff']} tests (MIT)",
        "No sqlfluff code is copied.",
    ]
    # Each test file that unit_nodes.py collects.
    want += [f"`{f}`" for f in sorted({n["file"] for n in SCOPE["nodes"]})]
    return [w for w in want if w not in record]


def test_third_party_md_has_the_record_of_the_s6_scripts_and_results():
    assert missing_in_record(third_party_record()) == []
    unit_nodes = (SCRIPTS / "unit_nodes.py").read_text("utf8")
    files = {n["file"] for n in SCOPE["nodes"]}
    assert files == {
        "test/core/templaters/placeholder_test.py",
        "test/core/templaters/python_test.py",
    }
    for f in files:
        assert Path(f).name in unit_nodes


def test_a_record_with_no_license_is_found():
    record = third_party_record()
    assert missing_in_record(record.replace("(MIT)", "")) == [
        "sqlfluff 4.4.0 tests (MIT)"
    ]
    assert missing_in_record(record.replace("`results/S6/scope.json`", "x")) == [
        "`results/S6/scope.json`"
    ]


# The parts of the set.


def test_harness_known_failures_of_the_templater_suite():
    """The harness reads known_failures/sqll.txt: the reason of the sqll
    failure now, then the reason of this stone (T5 of S6)."""
    from sqll_harness import known_failures

    known = known_failures.load(REPO_ROOT / "known_failures", "sqll")
    reason = "unsupported: templater jinja"
    for case in SCOPE["templater_suite"]:
        assert known[case["id"]].startswith(reason), case["id"]
        assert known[case["id"]].endswith(f"; {inventory.JINJA_REASON}"), case["id"]
    status = " ".join(section(STATUS_FILE.read_text("utf8"), "Known failures").split())
    assert (
        "The list that the harness reads for these cases is `known_failures/sqll.txt`"
        in status
    )
    assert f"starts with `{reason}`" in status
    assert f"ends with `; {inventory.JINJA_REASON}`" in status


def test_templater_suite_is_jinja_and_s11():
    suite = SCOPE["templater_suite"]
    summary = SUMMARY["results"]["sqll"]["suites"]["templater"]
    assert len(suite) == summary["total"] == 43
    assert {c["templater"] for c in suite} == {"jinja"}
    assert {c["config_templater"] for c in suite} == {None}
    assert {c["known_failure"] for c in suite} == {inventory.JINJA_REASON}
    needs_python = sorted(c["id"] for c in suite if c["needs_python"])
    assert {tuple(c["needs_python"]) for c in suite if c["needs_python"]} == {
        ("library_path",)
    }
    status = STATUS_FILE.read_text("utf8")
    known = section(status, "Known failures")
    assert sorted(re.findall(r"`(templater/[\w/]+)`", known)) == needs_python
    assert f"`{inventory.JINJA_REASON}`" in known
    parity = " ".join(section(status, "Parity now").split())
    assert f"sqll {summary['passed']} of {summary['total']}" in parity
    sqlfluff = SUMMARY["results"]["sqlfluff"]["suites"]["templater"]
    assert f"sqlfluff {sqlfluff['passed']} of {sqlfluff['total']}" in parity
    counts = SCOPE["counts"]
    converted = len(load_s6_cases().nodes)
    assert f"{converted} of {counts['s6_black_box']} converted" in parity
    assert f"0 of {counts['s6_internal']}" in parity
    assert f"each of the {counts['rule_cases']['total']}" in parity


def test_functions_in_the_design_record():
    design = DESIGN_FILE.read_text("utf8")
    rows = re.findall(
        r"^\| `(\w+_test\.py::\w+)` \| (\d+) \| (black_box|internal) \| (yes|no) \|$",
        section(design, "Needs a Python runtime"),
        re.M,
    )
    needs_by_function = Counter()
    for n in SCOPE["nodes"]:
        needs_by_function[f"{n['file']}::{n['function']}"] += bool(
            n["needs_python_runtime"]
        )
    want = [
        (
            key.removeprefix("test/core/templaters/"),
            str(v["nodes"]),
            v["kind"],
            "yes" if needs_by_function[key] else "no",
        )
        for key, v in SCOPE["functions"].items()
    ]
    assert sorted(rows) == sorted(want)
    internal = {k for k, v in SCOPE["functions"].items() if v["kind"] == "internal"}
    calls = sorted(c for k in internal for c in SCOPE["functions"][k]["calls"])
    text = section(design, "Internal nodes")
    assert sorted(set(re.findall(r"`(\w+)`", text.split("\n\n")[0]))) == calls


def test_black_box_nodes_call_process_and_internal_nodes_do_not():
    for node in SCOPE["nodes"]:
        assert ("process" in node["calls"]) == (node["kind"] == "black_box"), node["id"]
        if node["kind"] == "black_box":
            assert node["context"], node["id"]
    assert all(not n["needs_python_runtime"] for n in SCOPE["nodes"])


def test_rule_cases():
    rules = Counter(
        (c["rule"], c["templater"]) for c in SCOPE["rule_cases"] if c["owner"] == "S5"
    )
    assert rules == {
        ("AM04", "placeholder"): 3,
        ("AM07", "placeholder"): 1,
        ("CP02", "placeholder"): 4,
        ("CP02,LT01", "placeholder"): 1,
        ("RF03", "placeholder"): 1,
        ("ST10", "placeholder"): 1,
        ("ST11", "placeholder"): 1,
        ("JJ01", "python"): 1,
    }
    python = [c["id"] for c in SCOPE["rule_cases"] if c["templater"] == "python"]
    assert python == ["rules/JJ01/test_pass_python_templater"]
    design = section(DESIGN_FILE.read_text("utf8"), "Set")
    for (rule, name), n in rules.items():
        if name == "placeholder":
            assert f"{rule.replace(',', '_')} {n}" in design, rule


def test_flyway_fixture_is_not_in_the_set():
    assert SCOPE["fixtures"] == [
        {
            "path": "test/fixtures/templater/placeholder_flyway_var/"
            "placeholder_flyway_var_a.sql",
            "in_suite": False,
            "expected_output": False,
            "users": [],
            "reason": (
                "no test of sqlfluff 4.4.0 uses it, and it has no expected output"
            ),
        }
    ]
    for path in (DESIGN_FILE, STATUS_FILE):
        assert "placeholder_flyway_var_a.sql" in path.read_text("utf8")


def test_other_tests_in_the_design_record():
    rows = re.findall(
        r"^\| `(test/[\w/.]+)` \| ([\w ]+) \| ",
        section(DESIGN_FILE.read_text("utf8"), "Other test files"),
        re.M,
    )
    assert sorted(rows) == sorted((e["file"], e["owner"]) for e in SCOPE["other_tests"])
    assert {e["owner"] for e in SCOPE["other_tests"]} == {
        "S7 test conversion",
        "out of scope",
    }


def test_known_styles_of_the_design_record():
    path = SQLFLUFF_ROOT / "src" / "sqlfluff" / "core" / "templaters" / "placeholder.py"
    tree = ast.parse(path.read_text("utf8"))
    styles = [
        n.value
        for n in tree.body
        if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "KNOWN_STYLES"
    ]
    assert len(styles) == 1 and isinstance(styles[0], ast.Dict)
    n = len(styles[0].keys)
    design = " ".join(DESIGN_FILE.read_text("utf8").split())
    assert f"the {n} `KNOWN_STYLES` patterns" in design


# The track paths (tracks.yml).


def test_s6_owns_its_paths():
    ownership = ci_module("ownership")
    tracks = ownership.load()
    for path in (
        "status/S6.md",
        "results/S6/scope.json",
        "docs/decisions/s6-templaters.md",
        "scripts/s6/inventory.py",
        "harness/sqll_harness/s6/cases/x.yml",
        "harness/tests/test_s6_scope.py",
        "harness/tests/fixtures/s6/x.sql",
        "crates/sqll_templater/src/lib.rs",
    ):
        assert ownership.owner(path, tracks) == "S6", path
    for path in ("tracks.yml", "scripts/verify", "harness/sqll_harness/cli.py"):
        assert ownership.owner(path, tracks) == "core", path
    design = DESIGN_FILE.read_text("utf8")
    for pattern in tracks["S6"]["paths"]:
        assert f"`{pattern}`" in section(design, "Paths"), pattern


# Paths that a task changes (the design record, "Port", "Black-box form",
# and "Speed"; the status file, column "Description"). Each task of the
# tasks table has an entry, in the order of the tasks table. The paths of T1
# to T4 are the paths of their pull requests. The file names of the tasks
# after T4 are examples; their owners are the data that the test checks.
CASES = "harness/sqll_harness/s6/cases/core/templaters"
TASK_PATHS = {
    "T1": [
        "THIRD_PARTY.md",
        "tracks.yml",
        "docs/decisions/s6-templaters.md",
        "harness/tests/test_s6_scope.py",
        "results/S6/scope.json",
        "scripts/s6/inventory.py",
        "status/S6.md",
    ],
    # The case runner and the trace oracle of the test conversion of S7
    # (track S7-tests), the scope file, the pilot case files, and the tests
    # of this stone, and the `s7 run` command, its documentation, and the
    # license record (core).
    "T2": [
        "harness/sqll_harness/s7_tests/caseformat.py",
        "harness/sqll_harness/s7_tests/command.py",
        "harness/sqll_harness/s7_tests/known.py",
        "harness/sqll_harness/s7_tests/oracle.py",
        "harness/sqll_harness/s7_tests/report.py",
        "harness/sqll_harness/s7_tests/runner.py",
        "harness/sqll_harness/s7_tests/scopes.py",
        "harness/sqll_harness/s7_tests/suites.py",
        "scripts/s7-tests/oracle",
        "scripts/s7-tests/s7config.py",
        "scripts/s7-tests/trace-nodes",
        "docs/decisions/s7-tests-design.md",
        "harness/tests/test_s7_tests_harness.py",
        "harness/sqll_harness/cli.py",
        "harness/README.md",
        "THIRD_PARTY.md",
        "harness/sqll_harness/s6/__init__.py",
        "harness/sqll_harness/s6/scope.py",
        f"{CASES}/placeholder_test.yml",
        f"{CASES}/python_test.yml",
        "harness/tests/test_s6_harness.py",
        "harness/tests/test_s6_scope.py",
        "harness/tests/fixtures/s6/trace.json",
        "harness/tests/fixtures/s6/tree/templater_calls_test.yml",
        "harness/tests/fixtures/s6/tree/test/templater_calls_test.py",
        "docs/decisions/s6-templaters.md",
        "status/S6.md",
    ],
    "T3": [
        f"{CASES}/placeholder_test.yml",
        "harness/tests/test_s6_cases.py",
        "harness/tests/test_s6_scope.py",
        "status/S6.md",
    ],
    "T4": [
        f"{CASES}/python_test.yml",
        "harness/tests/test_s6_cases.py",
        "harness/tests/test_s6_scope.py",
        "status/S6.md",
    ],
    # The CI jobs, the matrix, the ruff lint step, the local verify, the
    # merge of the S1 harness, and the S1 known failures (core); the
    # commands s7 merge, summarize, and known-failures with --scope s6
    # (track S7-tests); the matrix fragment, the known-failure lists, the
    # results, the record script, and the tests of this stone.
    "T5": [
        ".github/workflows/ci.yml",
        "ci/matrix.py",
        "ci/changes.py",
        "harness/sqll_harness/merge.py",
        "harness/sqll_harness/verify.py",
        "harness/tests/test_ci.py",
        "harness/tests/test_verify.py",
        "harness/README.md",
        "known_failures/sqll.txt",
        "scripts/verify",
        "THIRD_PARTY.md",
        "harness/sqll_harness/s7_tests/command.py",
        "harness/sqll_harness/s7_tests/summary.py",
        "ci/matrix.d/S6.json",
        "results/S6/known_failures/sqlfluff.txt",
        "results/S6/known_failures/sqruff.txt",
        "results/S6/known_failures/sqll.txt",
        "results/S6/report.json",
        "results/S6/summary.json",
        "results/S6/oracle.json",
        "results/S6/oracle-trace-sqlfluff.json",
        "scripts/s6/record.py",
        "docs/decisions/s6-templaters.md",
        "harness/tests/test_s6_ci.py",
        "harness/tests/test_s6_scope.py",
        "status/S6.md",
    ],
    # The benchmarks are paths of the track core (the design record,
    # "Speed"): the benchmark harness, its documents, its tests, the CI
    # workflow, and the license record. The baseline, the reason list, the
    # tables of the status file, and their test are paths of this stone.
    "T10": [
        ".github/workflows/ci.yml",
        "THIRD_PARTY.md",
        "harness/README.md",
        "harness/bench.md",
        "harness/sqll_harness/bench/adapter.py",
        "harness/sqll_harness/bench/baseline.py",
        "harness/sqll_harness/bench/definitions.json",
        "harness/sqll_harness/bench/definitions.py",
        "harness/sqll_harness/bench/gate.py",
        "harness/sqll_harness/bench/inputs.py",
        "harness/sqll_harness/bench/reference.py",
        "harness/sqll_harness/bench/report.py",
        "harness/sqll_harness/bench/run.py",
        "harness/sqll_harness/bench/sqll.py",
        "harness/sqll_harness/bench/templaters.py",
        "harness/sqll_harness/cli.py",
        "harness/sqll_harness/verify.py",
        "harness/tests/fixtures/bench/tool.py",
        "harness/tests/test_bench_adapters.py",
        "harness/tests/test_bench_baseline.py",
        "harness/tests/test_bench_inputs.py",
        "harness/tests/test_bench_run.py",
        "harness/tests/test_bench_templaters.py",
        "harness/tests/test_sqll_bench.py",
        "harness/tests/test_verify.py",
        "scripts/s6/bench_tables.py",
        "harness/tests/test_s6_bench.py",
        "harness/tests/test_s6_ci.py",
        "harness/tests/test_s6_scope.py",
        "results/S6/bench-baseline.json",
        "results/S6/bench-slower.txt",
        "results/S6/known_failures/sqll.txt",
        "status/S6.md",
    ],
    # The source positions of `sqll parse -f json -m`: the record writer of
    # the parse command (track S7-sqll); the test of the sqll binary, the
    # sqll adapter and its document, the tree guard and its record, the
    # record of the speed check, the CI step, and the license record (core);
    # the check with sqlfluff, its records, and their test (this stone).
    "T9": [
        "crates/sqll_cli/src/parse/output.rs",
        ".github/workflows/ci.yml",
        "THIRD_PARTY.md",
        "crates/sqll/tests/cli.rs",
        "harness/sqll.md",
        "harness/sqll_harness/adapters/sqll.py",
        "harness/sqll_harness/verify.py",
        "harness/tests/test_s3_tree_guard.py",
        "harness/tests/test_sqll_lint.py",
        "harness/tests/test_verify.py",
        "results/S3b/speed/S6-T9.json",
        "results/s3/tree-guard.json",
        "scripts/s3/tree_guard.py",
        "scripts/s6/positions.py",
        "docs/decisions/s6-templaters.md",
        "harness/tests/test_s6_positions.py",
        "harness/tests/test_s6_scope.py",
        "results/S6/positions.json",
        "results/S6/positions-templated.json",
        "results/S6/positions-differences.txt",
        "status/S6.md",
    ],
    # The placeholder templater, its port record and its new dependency
    # (core), the templater setting of the config (core), and the templater
    # of the parse command (track S7-sqll).
    "T6": [
        "crates/sqll_templater/src/placeholder.rs",
        "crates/sqll_templater/Cargo.toml",
        "crates/ported.json",
        "THIRD_PARTY.md",
        "crates/sqll_config/src/parse.rs",
        "crates/sqll_cli/src/parse/config.rs",
    ],
    # The lint and fix commands with the templater of the config (track
    # S7-sqll).
    "T13": ["crates/sqll_cli/src/lint/file.rs"],
    "T7": [
        "crates/sqll_templater/src/python.rs",
        "crates/sqll_templater/tests/python_slicer.rs",
        "crates/ported.json",
        "THIRD_PARTY.md",
    ],
    # The Python values of a context (literal_eval, str, repr, ascii).
    "T14": [
        "crates/sqll_templater/src/python_value.rs",
        "crates/ported.json",
        "THIRD_PARTY.md",
    ],
    "T8": [
        "crates/sqll_templater/src/python_format.rs",
        "crates/ported.json",
        "THIRD_PARTY.md",
    ],
    # The TMP violation of a templater error: the error of the python
    # templater, the lint command (track S7-sqll), and the lint error
    # (core).
    "T15": [
        "crates/sqll_templater/src/python.rs",
        "crates/sqll_cli/src/lint/file.rs",
        "crates/sqll_lint/src/lib.rs",
    ],
    # The check of the templated text and the source slices of the 13 rule
    # fixture cases.
    "T12": [
        "harness/sqll_harness/s6/rule_cases.py",
        "harness/tests/test_s6_rule_cases.py",
        "results/S6/rule_cases.json",
    ],
    "T11": [
        "results/S6/exit.json",
        "docs/decisions/s6-exit.md",
        "status/S6.md",
    ],
}


def other_tracks(text: str) -> dict[str, list[tuple[str, list[str]]]]:
    """{task: [(track, [path, ...]), ...]} from the column "Other tracks"."""
    out = {}
    for line in section(text, "Tasks").splitlines():
        if not re.match(r"\| T\d+ \|", line):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        assert len(cells) == 5, line
        entries = []
        for part in filter(None, cells[3].split("; ")):
            name = re.match(r"([\w-]+) \(", part)
            assert name, part
            paths = part.split("): ", 1)[1] if "): " in part else ""
            entries.append((name.group(1), re.findall(r"`([^`]+)`", paths)))
        out[cells[0]] = entries
    return out


def cross_track_gaps(text: str, task_paths=None) -> list[str]:
    task_paths = TASK_PATHS if task_paths is None else task_paths
    ownership = ci_module("ownership")
    tracks = ownership.load()
    found = []
    table = other_tracks(text)
    for task in sorted(set(table) - set(task_paths), key=lambda t: int(t[1:])):
        found.append(f"{task}: no TASK_PATHS entry")
    for task in sorted(set(task_paths) - set(table), key=lambda t: int(t[1:])):
        found.append(f"{task}: not in the tasks table")
    for task, paths in task_paths.items():
        if task not in table:
            continue
        owners = {ownership.owner(p, tracks) for p in paths} - {"S6"}
        named = {name for name, _ in table[task]}
        if owners != named:
            found.append(f"{task}: owners {sorted(owners)}, named {sorted(named)}")
    for task, entries in table.items():
        for name, paths in entries:
            for path in paths:
                if ownership.owner(path, tracks) != name:
                    found.append(f"{task}: {path} is not a path of {name}")
    return found


# The order of the plan (2026-11-30): the cases and the CI first, then the
# benchmarks, the source positions of sqll, the port (each templater before
# the task that uses it in lint and fix or in a later task), the check of
# the rule fixture cases, and the exit. T13 (lint and fix use the templater
# of the config), T14 (the Python values of a context), and T15 (the TMP
# violation of a templater error) are the new tasks of this plan.
DONE = ["T1", "T2", "T3", "T4", "T5", "T10"]
OPEN = ["T9", "T6", "T13", "T7", "T14", "T8", "T15", "T12", "T11"]
PLAN = DONE + OPEN


def test_tasks_table_has_the_order_of_the_plan():
    table = other_tracks(STATUS_FILE.read_text("utf8"))
    assert list(table) == list(TASK_PATHS) == PLAN
    # T9 changes the source positions of `sqll parse -m`, in its real path
    # (track S7-sqll). The test of the binary, the adapter, the tree guard,
    # the record of the speed check, and the CI step are paths of the track
    # core.
    assert TASK_PATHS["T9"][0] == "crates/sqll_cli/src/parse/output.rs"
    for path in TASK_PATHS["T9"]:
        assert (REPO_ROOT / path).is_file(), path
    assert table["T9"] == [
        ("S7-sqll", TASK_PATHS["T9"][:1]),
        ("core", TASK_PATHS["T9"][1:13]),
    ]
    # T12 checks the rule fixture cases; T9 no longer does.
    rows = {
        line.split(" | ")[0].strip("| "): line
        for line in section(STATUS_FILE.read_text("utf8"), "Tasks").splitlines()
        if re.match(r"\| T\d+ \|", line)
    }
    count = SCOPE["counts"]["rule_cases"]["total"]
    assert f"of the {count} rule fixture cases" in rows["T12"]
    assert "rule fixture cases" not in rows["T9"]
    # The states: T1 to T5 and T10 are done, T9 is in review, the others
    # wait.
    states = {
        task: row.strip().strip("|").split("|")[-1].strip()
        for task, row in rows.items()
    }
    for task in DONE:
        assert re.fullmatch(r"Done \(PR #\d+\)", states[task]), task
    assert states["T5"] == "Done (PR #122)"
    assert states["T10"] == "Done (PR #126)"
    assert re.fullmatch(r"In review \(PR #\d+\)", states["T9"])
    assert {states[t] for t in OPEN[1:]} == {"Not started"}
    # The python nodes: T8 has the 24 nodes that give a templated file, and
    # T15 has the 4 nodes that give a templater error.
    python = SCOPE["counts"]["python_nodes"]["black_box"]
    assert python == 28 and len(templater_error_nodes()) == 4
    assert (
        "sqll passes the 24 black-box python nodes that give a templated file"
        in (rows["T8"])
    )
    assert "the 4 black-box python nodes that give a templater error" in rows["T15"]
    assert "use the templater of the config" in rows["T13"]
    assert "The Python values of a context" in rows["T14"]
    # T6 also changes the config (core) and the parse command (S7-sqll).
    assert table["T6"] == [
        (
            "core",
            [
                "crates/ported.json",
                "THIRD_PARTY.md",
                "crates/sqll_templater/Cargo.toml",
                "crates/sqll_config/src/**",
            ],
        ),
        ("S7-sqll", ["crates/sqll_cli/src/**"]),
    ]
    for path in (
        "crates/sqll_config/src/parse.rs",
        "crates/sqll_cli/src/parse/config.rs",
    ):
        assert path in TASK_PATHS["T6"] and (REPO_ROOT / path).is_file()


def test_status_gives_the_other_tracks_of_each_task():
    assert cross_track_gaps(STATUS_FILE.read_text("utf8")) == []


def test_a_missing_other_track_is_found():
    text = STATUS_FILE.read_text("utf8")
    row = next(r for r in text.splitlines() if r.startswith("| T6 |"))
    cells = row.split(" | ")
    cells[3] = ""
    changed = text.replace(row, " | ".join(cells))
    assert changed != text
    assert cross_track_gaps(changed) == ["T6: owners ['S7-sqll', 'core'], named []"]
    wrong = text.replace(
        "`crates/ported.json` and `THIRD_PARTY.md` |", "`status/S6.md` |"
    )
    assert wrong != text
    assert cross_track_gaps(wrong) == ["T7: status/S6.md is not a path of core"]


def test_each_task_has_its_paths():
    text = STATUS_FILE.read_text("utf8")
    assert set(other_tracks(text)) == set(TASK_PATHS)
    no_t10 = {k: v for k, v in TASK_PATHS.items() if k != "T10"}
    assert cross_track_gaps(text, no_t10) == ["T10: no TASK_PATHS entry"]
    extra = {**TASK_PATHS, "T16": ["status/S6.md"]}
    assert cross_track_gaps(text, extra) == ["T16: not in the tasks table"]
    # A task that names an other track, with only paths of this stone.
    t2_own = {**TASK_PATHS, "T2": ["harness/sqll_harness/s6/scope.py"]}
    assert cross_track_gaps(text, t2_own) == [
        "T2: owners [], named ['S7-tests', 'core']"
    ]


# The rule "needs a Python runtime".


def test_literal_ok():
    for value in (
        "a",
        "",
        0,
        -3,
        1.5,
        True,
        False,
        None,
        [1, "a"],
        {"a": {"b": 2}},
        (1,),
    ):
        assert s6common.literal_ok(value), value
    for value in (
        datetime.date(2020, 1, 1),
        object(),
        {1: "a"},
        [object()],
        float("nan"),
    ):
        assert not s6common.literal_ok(value), value


def test_runtime_needs():
    assert s6common.runtime_needs([None, {"a": "1", "b": 2}]) == []
    assert s6common.runtime_needs([{"f": len}]) == ["python code: input0.f"]
    assert s6common.runtime_needs([{"core": {"library_path": "libs"}}]) == [
        "python code: input0.core.library_path"
    ]
    assert s6common.runtime_needs([{"core": {"library_path": "none"}}]) == []
    assert s6common.runtime_needs([{"x": "<object at 0x7f3a12345678>"}]) == [
        "object address: input0.x"
    ]
    assert s6common.runtime_needs([{}, {"d": datetime.date(2020, 1, 1)}]) == [
        "not a literal: input1.d"
    ]


def line_of(source: str, text: str) -> int:
    lines = textwrap.dedent(source).splitlines()
    return next(i for i, line in enumerate(lines, 1) if text in line)


def write_root(root: Path, placeholder: str, python: str) -> Path:
    folder = root / "test" / "core" / "templaters"
    folder.mkdir(parents=True)
    (folder / "placeholder_test.py").write_text(textwrap.dedent(placeholder), "utf8")
    (folder / "python_test.py").write_text(textwrap.dedent(python), "utf8")
    return root


PLACEHOLDER_TESTS = """\
    import datetime

    import pytest
    from sqlfluff.core import FluffConfig
    from sqlfluff.core.templaters import PlaceholderTemplater


    def test_ok():
        t = PlaceholderTemplater(override_context=dict(param_style="colon", a="1"))
        config = FluffConfig(overrides={"dialect": "ansi"})
        t.process(in_str="SELECT :a", fname="x", config=config)


    @pytest.mark.parametrize("value", [datetime.date(2020, 1, 1)])
    def test_object(value):
        context = {"param_style": "colon", "a": value}
        PlaceholderTemplater(override_context=context).process(in_str="x", fname="x")


    def test_address():
        PlaceholderTemplater().process(in_str="<object at 0x7f3a12345678>", fname="x")
"""
PYTHON_TESTS = """\
    from sqlfluff.core.templaters import PythonTemplater


    def test_internal():
        PythonTemplater._substring_occurrences("a", ["a"])


    def test_code():
        PythonTemplater().slice_file("a", (lambda x: x.upper()), config=None)
"""


@oracle
def test_unit_nodes_classifies_each_node(tmp_path):
    root = write_root(tmp_path / "sqlfluff", PLACEHOLDER_TESTS, PYTHON_TESTS)
    proc = run(ORACLE_PYTHON, str(UNIT_NODES), str(root))
    assert proc.returncode == 0, proc.stderr[-3000:]
    nodes = {n["id"].split("::")[1]: n for n in json.loads(proc.stdout)}
    assert sorted(nodes) == [
        "test_address",
        "test_code",
        "test_internal",
        "test_object[value0]",
        "test_ok",
    ]
    ok = nodes["test_ok"]
    assert (ok["kind"], ok["calls"], ok["needs_python_runtime"]) == (
        "black_box",
        ["process"],
        [],
    )
    assert ok["context"] == [{"param_style": "colon", "a": "1"}]
    assert ok["config"] == [{"overrides": {"dialect": "ansi"}}]
    obj = nodes["test_object[value0]"]
    assert obj["needs_python_runtime"] == ["not a literal: input0.a"]
    assert obj["context"] == [{"param_style": "colon", "a": {"python_object": "date"}}]
    line = line_of(PLACEHOLDER_TESTS, "0x7f3a")
    assert nodes["test_address"]["needs_python_runtime"] == [
        f"object address: line {line}"
    ]
    internal = nodes["test_internal"]
    assert (internal["kind"], internal["calls"]) == (
        "internal",
        ["_substring_occurrences"],
    )
    line = line_of(PYTHON_TESTS, "lambda")
    assert nodes["test_code"]["needs_python_runtime"] == [
        f"python code: lambda at line {line}"
    ]
    assert nodes["test_code"]["kind"] == "internal"


@oracle
def test_unit_nodes_fails_closed_on_an_input_it_cannot_evaluate(tmp_path):
    placeholder = """\
        from sqlfluff.core.templaters import PlaceholderTemplater


        def make():
            return {}


        def test_call():
            PlaceholderTemplater(override_context=make()).process(in_str="x", fname="x")
    """
    root = write_root(tmp_path / "sqlfluff", placeholder, "")
    proc = run(ORACLE_PYTHON, str(UNIT_NODES), str(root))
    assert proc.returncode == 1
    assert "test_call: cannot evaluate make()" in proc.stderr


# The fail-closed checks of the inventory.


def test_inventory_fails_closed_on_a_test_with_no_owner(tmp_path):
    (tmp_path / "test" / "core").mkdir(parents=True)
    (tmp_path / "test" / "core" / "new_test.py").write_text(
        "from sqlfluff.core.templaters import PythonTemplater\n", "utf8"
    )
    found, problems = inventory.other_tests(tmp_path)
    assert found == []
    assert (
        "test/core/new_test.py: names the templaters ['class'] and has no owner"
        in problems
    )
    for name in inventory.OTHER_TESTS:
        assert f"{name}: has an owner and does not name the templaters" in problems


def test_inventory_fails_closed_on_a_fixture_with_no_owner(tmp_path):
    folder = tmp_path / "test" / "fixtures" / "linter" / "x"
    folder.mkdir(parents=True)
    (folder / ".sqlfluff").write_text("[sqlfluff]\ntemplater = python\n", "utf8")
    found, problems = inventory.fixture_configs(tmp_path)
    assert found == []
    assert problems == [
        "test/fixtures/linter/x/.sqlfluff: sets the templater ['python']"
        " and has no owner"
    ]


def test_inventory_fails_closed_on_a_used_fixture(tmp_path):
    folder = tmp_path / "test" / "fixtures" / "templater" / "placeholder_x"
    folder.mkdir(parents=True)
    (folder / "a.sql").write_text("SELECT :a\n", "utf8")
    (tmp_path / "test" / "x_test.py").write_text(
        'PATH = "placeholder_x/a.sql"\n', "utf8"
    )
    found, problems = inventory.fixtures(tmp_path, set())
    assert found[0]["users"] == ["test/x_test.py"]
    assert problems == [
        "test/fixtures/templater/placeholder_x/a.sql: a fixture with a user;"
        " give it an owner"
    ]


def write_case(root: Path, folder_config: str, sql: str) -> Path:
    folder = root / "test" / "fixtures" / "templater" / "x"
    folder.mkdir(parents=True)
    (folder / ".sqlfluff").write_text(folder_config, "utf8")
    (folder / "a.sql").write_text(sql, "utf8")
    return Path("test") / "fixtures" / "templater" / "x" / "a.sql"


def test_case_templater_reads_the_folder_and_the_inline_config(tmp_path):
    sql = write_case(tmp_path, "[sqlfluff]\ndialect = ansi\n", "SELECT 1\n")
    assert inventory.case_templater(tmp_path, sql) is None
    (tmp_path / sql.parent / ".sqlfluff").write_text(
        "[sqlfluff]\ntemplater = placeholder\n", "utf8"
    )
    assert inventory.case_templater(tmp_path, sql) == "placeholder"
    (tmp_path / sql).write_text("-- sqlfluff:templater:python\nSELECT 1\n", "utf8")
    assert inventory.case_templater(tmp_path, sql) == "python"


def test_inventory_fails_closed_on_a_case_that_sets_the_templater(
    tmp_path, monkeypatch
):
    sql = write_case(tmp_path, "[sqlfluff]\ntemplater = placeholder\n", "SELECT 1\n")
    case = inventory.templater.TemplaterCase(
        id="templater/x/a", subpath="x/a", code_only=True, include_meta=False
    )
    assert case.sql == sql
    monkeypatch.setattr(inventory, "test_templater", lambda root: ("jinja", []))
    monkeypatch.setattr(inventory.templater, "discover", lambda root: [case])
    found, problems = inventory.suite_cases(tmp_path)
    assert found[0]["config_templater"] == "placeholder"
    assert problems == [
        "templater/x/a: its config sets core.templater = placeholder;"
        " Linter() of the test uses jinja"
    ]
    (tmp_path / sql.parent / ".sqlfluff").write_text(
        "[sqlfluff]\ntemplater = jinja\n", "utf8"
    )
    found, problems = inventory.suite_cases(tmp_path)
    assert (found[0]["config_templater"], problems) == ("jinja", [])
