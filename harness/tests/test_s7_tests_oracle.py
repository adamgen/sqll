"""The S7 trace oracle (docs/decisions/s7-tests-design.md, "Trace oracle").

results/S7-tests/oracle.json must be the check of the recorded traces, and a
new run of the oracle must give it again. Each fail-closed check has a
mutation test: a change of a case, of the trace, of the report, or of the
not-reproduced record that the oracle must refuse. The tests of the trace
step run trace-nodes on a small test tree with the oracle tools.
"""

import ast
import copy
import dataclasses
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import needs

from sqll_harness.paths import REPO_ROOT, SQLFLUFF_ROOT, tools_dir
from sqll_harness.s7_tests import asserts, caseformat, oracle
from sqll_harness.s7_tests.asserts import AssertSourceError

RESULTS = REPO_ROOT / "results" / "S7-tests"
SCRIPTS = REPO_ROOT / "scripts" / "s7-tests"
REPORT = json.loads((RESULTS / "report.json").read_text("utf8"))
RECORDED = json.loads((RESULTS / "oracle.json").read_text("utf8"))
TRACES = {
    tool: json.loads((RESULTS / f"oracle-trace-{tool}.json").read_text("utf8"))
    for tool in oracle.TOOLS
}
CASES = caseformat.load()
# The recorded not-reproduced record: the 6 rows of T9 (convert the config
# tests), with the pointer section of decision 4.
RECORDS = oracle.load_not_reproduced()
DESIGN = (REPO_ROOT / "docs" / "decisions" / "s7-tests-design.md").read_text("utf8")
needs_oracles = needs("sqlfluff-oracle/bin/python", "sqlfluff-rs-oracle/bin/python")

CLI = "test/cli/commands_test.py"
DIRECTED = f"{CLI}::test__cli__command_directed"
DIALECT = f"{CLI}::test__cli__command_dialect"
RENDER = f"{CLI}::test__cli__command_no_dialect[command0]"
VERSION = f"{CLI}::test__cli__command_version"
INTERNAL = f"{CLI}::test__get_filtered_parse_violations_caches_rulepack_per_config"
AM09_INTERNAL = (
    "test/rules/std_AM09_test.py"
    "::test__rules__std_AM09_eval_short_circuit_on_non_select_segment"
)
# The python-internal nodes of T7 (convert the rule tests, part 2).
ST06_INTERNAL = (
    "test/rules/std_LT04_ST06_test.py"
    "::test_rule_st06_simple_expression_helpers_reject_non_simple_segments"
)
GLOBAL_CONFIG_INTERNAL = (
    "test/rules/yaml_test_cases_test.py::test__rule_test_global_config"
)
# The python-internal node of T18 (convert the rule tests, part 3, the Jinja
# rule nodes).
JJ01_INTERNAL = "test/rules/std_JJ01_test.py::test_lint_jj01_pickled_config"
EXCLUDE = (
    "test/core/config/fluffconfig_test.py::test__config__glob_exclude_config_tests"
)
CV02 = "test/rules/std_CV02_test.py::test__rules__std_CV02_raised"
LT05 = (
    "test/rules/std_LT05_LT09_combo_test.py::test__rules__std_LT05_LT09_long_line_fix"
)
ST03 = "test/rules/std_ST03_test.py::test__rules__std_ST03_multiple_unused_ctes"
# The proof nodes of T16: a Linter string call with a config, and CLI calls
# with a temporary folder.
LT03 = "test/rules/std_LT03_test.py::test__rules__std_LT03_trailing"
ROUNDTRIP = (
    "test/rules/std_roundtrip_test.py"
    "::test__cli__command__fix[LT01-test/fixtures/linter/whitespace_errors.sql]"
)
# The proof nodes of T17: a Linter made with dialect and rules (2 Linter
# string calls), and an error of RuleSet.get_rulepack in pytest.raises.
KWARGS = next(n.id for n in CASES.nodes if "std_AL09_CP02_RF06[rules0-" in n.id)
REJECTED = (
    "test/rules/std_test.py::test_improper_configs_are_rejected[rule_config_dict3]"
)
# Nodes of T18 (convert the rule tests, part 3, the Jinja rule nodes): a
# Linter string call with the Jinja context and delimiters, simple-API calls
# with the keys of a layout type, and CLI calls in the sqlfluff root with a
# .sqlfluff file in the temporary folder.
JJ01 = "test/rules/std_JJ01_test.py::test_lint_jj01_custom_delimiters"
LT01_JINJA = (
    "test/rules/std_LT01_jinja_alignment_test.py"
    "::test_lt01_alias_alignment_templated_siblings"
)
TEMPLATED = "test/rules/std_roundtrip_test.py::test__cli__command__fix_templated[LT01]"
# Nodes of T8 (Rust dispatch tests cp01, cp03, cp04: classification and
# conversion): an error of FluffConfig.from_string, a spy node, and a mock
# node (python-internal; skipped with no Rust parser).
CP01 = "test/rules/cp01_rust_dispatch_test.py"
RUST_CONFIG_ERROR = f"{CP01}::test__use_rust_rules_requires_rust_parser"
CP01_SPY = f"{CP01}::test__cp01_dispatch__engages_rust_only_when_enabled"
CP01_MOCK = f"{CP01}::test__dispatch__rust_error_is_recoverable"
# Nodes of T22 (convert the rule tests, part 3): a Linter string call with
# fix=True whose violations are not those of a lint run (it maps only to its
# fix case), and an error call with the capitalisation_policy of the
# functions (an extra key of the config model).
FIX_ONLY = next(n.id for n in CASES.nodes if "std_AL09_CP02_RF06[rules3-" in n.id)
REJECTED_FUNCTIONS = (
    "test/rules/std_test.py::test_improper_configs_are_rejected[rule_config_dict7]"
)
FIX_RUN = (
    "the violations of the fix run are not the violations of a lint run; the"
    " lint command cannot show them"
)
# The proof nodes of T19 (trace oracle and case runner, extension 4): an
# error of FluffConfig(configs=...), whose CLI message names the .sqlfluff
# file of the case, and an error of FluffConfig.from_kwargs() that the CLI
# gives from its dialect check.
FLUFFCONFIG = "test/core/config/fluffconfig_test.py"
# The source files of the config and config_fixtures nodes (T9).
CONFIG_FILES = (
    "test/core/config/",
    "test/core/helpers/file_test.py::",
    "test/core/linter/discovery_test.py::",
)
OUTDATED = f"{FLUFFCONFIG}::test__config__validate_configs_indirect"
NO_DIALECT = f"{FLUFFCONFIG}::test__config_missing_dialect"
# The proof nodes of T20 (trace oracle and case runner, extension 5; goal:
# the trace oracle maps and proves the CLI calls of the CLI nodes that do not
# use CliRunner.invoke, and fails closed on each other call): fix([...]) of
# Command.main in a temporary folder, and a get_config call that returns.
NO_CORRUPT = next(n.id for n in CASES.nodes if "fix_no_corrupt_file_contents" in n.id)
DEFAULT_CONFIG = f"{CLI}::test_cli_get_default_config"
# T21 (trace oracle and case runner, extension 6): the proof nodes of the map
# of a call in the sqlfluff root with a temporary folder, and of the map of
# the worker processes of a CLI call.
SERIALIZE = (
    f"{CLI}::test__cli__command_lint_serialize_multiple_files"
    "[outfile-github-annotation]"
)
PROCESSES = f"{CLI}::test__cli__command_lint_parse[command20]"
# The 2 paths of SERIALIZE in the sqlfluff root.
_SERIALIZE_PATHS = [
    "test/fixtures/linter/indentation_errors.sql",
    "test/fixtures/linter/multiple_sql_errors.sql",
]
# The lines of the asserts of SERIALIZE in the branches of the other output
# formats (the not-reproduced record).
SERIALIZE_OTHER_FORMATS = (
    2229,
    2231,
    2234,
    2237,
    2241,
    2244,
    2245,
    2247,
    2253,
    2261,
    2267,
)


def check(tool="sqlfluff", trace=None, nodes=None, report=None, records=None):
    return oracle.check_tool(
        tool,
        TRACES[tool] if trace is None else trace,
        CASES.nodes if nodes is None else nodes,
        REPORT if report is None else report,
        SQLFLUFF_ROOT,
        RECORDS if records is None else records,
    )


def node_of(nodes, node_id):
    return next(n for n in nodes if n.id == node_id)


def errors_with(result, text):
    return [e for e in result["errors"] if text in e]


# The recorded result.


def test_recorded_result_is_the_check_of_the_recorded_traces():
    records = oracle.load_not_reproduced()
    by_tool = {tool: check(tool, records=records) for tool in oracle.TOOLS}
    assert oracle.build(by_tool, records) == RECORDED


@pytest.mark.parametrize("tool", oracle.TOOLS)
def test_the_oracle_agrees_with_each_converted_case(tool):
    result = RECORDED["tools"][tool]
    assert result["errors"] == []
    report_ids = [n["id"] for n in REPORT["nodes"]]
    assert [n["id"] for n in result["nodes"]] == report_ids
    assert report_ids == [n.id for n in CASES.nodes]
    # The 15 pilot nodes of T2, the 23 rule nodes of T6, the 2 proof nodes
    # of T16, the 2 proof nodes of T17, the 49 rule nodes of T7, the 15
    # Jinja rule nodes of T18, the 1 Rust dispatch node of T8, the 5 rule
    # nodes of T22, the 2 config proof nodes of T19, the 7 config nodes of
    # T9, the 2 CLI proof nodes of T20, and the 2 CLI proof nodes of T21.
    assert result["counts"]["agree"] == result["counts"]["nodes"] == 125
    status = {n["id"]: n["results"][tool]["status"] for n in REPORT["nodes"]}
    for node in result["nodes"]:
        assert node["trace"] == status[node["id"]], node["id"]
        assert node["pytest"] == {"pass": "passed", "fail": "failed"}[node["trace"]]
        assert node["errors"] == []
    # Each assert of the source tests: 268 (97 before T7, 184 before T18,
    # 213 before T8, 214 before T22, 223 before T19, 226 before T9, 250
    # before T20, 254 before T21). A check
    # cites each, but the 17 asserts of the not-reproduced record (T9: 2
    # templater_selection error nodes, L107 and L108, and
    # test__api__immutable_config, L429 and L433; T21: the 11 asserts of
    # the proof node SERIALIZE in the branches of the other formats).
    assert result["counts"]["asserts"] == 268
    assert result["counts"]["not_reproduced"] == 17
    reproduced = {n["id"]: n["not_reproduced"] for n in result["nodes"]}
    assert {k: v for k, v in reproduced.items() if v} == {
        f"{FLUFFCONFIG}::test__config__templater_selection[afefhlsakufe-None-True]": 2,
        f"{FLUFFCONFIG}::test__config__templater_selection[-None-True]": 2,
        f"{FLUFFCONFIG}::test__api__immutable_config": 2,
        SERIALIZE: 11,
    }
    internal = [e["id"] for e in REPORT["excluded"] if e["class"] == "python-internal"]
    assert [n["id"] for n in result["python_internal"]] == internal
    # The 9 mock and spy nodes of T8: Linter string calls with a
    # unittest.mock patch of sqlfluffrs; with sqlfluff (no Rust parser),
    # each skips.
    rust = [n for n in internal if "_rust_dispatch_test.py::" in n]
    assert len(rust) == 9
    # The 129 config nodes of T9 (convert the config tests): each reads a
    # FluffConfig object or calls a loader, validate, or path function in
    # Python, and the trace has no call of the node.
    config = [n for n in internal if n.startswith(CONFIG_FILES)]
    assert len(config) == 129
    assert [n for n in internal if n not in rust and n not in config] == [
        INTERNAL,
        AM09_INTERNAL,
        JJ01_INTERNAL,
        ST06_INTERNAL,
        GLOBAL_CONFIG_INTERNAL,
    ]
    for item in result["python_internal"]:
        if item["id"] not in rust:
            assert item["calls"] == {}, item
        elif tool == "sqlfluff":
            assert item["pytest"] == "skipped" and item["calls"] == {}, item
            assert item["skip_reason"] == oracle.RUST_ONLY_SKIP
        else:
            assert item["pytest"] == "passed", item
            assert set(item["calls"]) == {"linter_string"}, item
            assert all(m.startswith("sqlfluffrs.") for m in item["mocks"]), item


def test_the_sqlfluff_rs_failure_is_the_report_failure():
    # With use_rust_rules, CP01 has another description (status/S7-tests.md).
    nodes = {n["id"]: n for n in RECORDED["tools"]["sqlfluff-rs"]["nodes"]}
    assert nodes[DIRECTED]["pytest"] == "failed"
    assert nodes[DIRECTED]["cases"][0]["reason"].startswith("stdout.startswith:")
    assert sum(n["trace"] == "fail" for n in nodes.values()) == 1


def test_the_recorded_traces_of_the_proof_nodes_of_t21():
    # T21 (trace oracle and case runner, extension 6; goal: the trace oracle
    # maps and proves the other calls of the CLI nodes, and fails closed on
    # each other call).
    for tool, trace in TRACES.items():
        rust = tool == oracle.RUST_TOOL
        # The CLI call with the worker pool of the sqlfluff runner: 2 worker
        # processes (new Python processes) are a part of the call, and the
        # node has no other process. With sqlfluff[rs], each worker has the
        # Rust settings.
        node = _node(trace, PROCESSES)
        call = node["calls"][0]
        assert node["processes"] == [] and call["pools"] == [2]
        workers = [p for p in call["processes"] if p["kind"] == "worker"]
        assert 1 <= len(workers) <= 2
        assert all(p["rust"] is rust for p in workers)
        assert {p["kind"] for p in call["processes"]} <= {"worker", "tracker"}
        (mapped,) = oracle.map_call(call)
        assert mapped.inputs["cwd"] == "sqlfluff" and mapped.in_root is None
        # The call in the sqlfluff root with paths in the root and an output
        # file in the temporary folder: the case runs in the root with the
        # folder, which is empty before the call.
        call = _call(trace, SERIALIZE)
        assert call["inputs"]["cwd"] == "{sqlfluff}"
        assert call["inputs"]["tmp"]["files"] == {}
        assert call["inputs"]["tmp"]["cwd_paths"] == _SERIALIZE_PATHS
        assert list(call["outputs"]["files"]) == ["outfile.json"]
        (mapped,) = oracle.map_call(call)
        assert mapped.inputs["cwd"] == "sqlfluff"
        assert mapped.inputs["tmp_folder"] is True and mapped.inputs["files"] == {}
        assert mapped.in_root.startswith(f"the arguments {_SERIALIZE_PATHS} are paths")
    # The description of CP01 in the output file is of the tool: the check of
    # the file is the structural matcher parsed, which does not read it.
    files = {
        tool: _call(trace, SERIALIZE)["outputs"]["files"]["outfile.json"]
        for tool, trace in TRACES.items()
    }
    assert "CP01: Keywords must be consistently upper case." in files["sqlfluff"]
    assert "CP01: Keywords must be consistent." in files["sqlfluff-rs"]


def _serialize_output(change, tool):
    def mutation(trace):
        files = _call(trace, SERIALIZE)["outputs"]["files"]
        files["outfile.json"] = change(files["outfile.json"])

    return _trace(mutation, tool)


SERIALIZE_MUTATIONS = [
    # The mutations of the review of T21 (review finding B1): the source
    # test asserts len({r["file"] for r in json.loads(payload)}) == 2, so a
    # third file and a text that is not JSON fail the node.
    ("a third file", lambda t: t[:-1] + ', {"file": "some/other/path.sql"}]'),
    ("a text that is not JSON", lambda t: t[: len(t) // 2]),
    ("one file", lambda t: json.dumps(json.loads(t)[:1])),
    (
        "a record with no file",
        lambda t: json.dumps([*json.loads(t), {"path": "x.sql"}]),
    ),
]


@pytest.mark.parametrize(
    "change",
    [m[1] for m in SERIALIZE_MUTATIONS],
    ids=[m[0] for m in SERIALIZE_MUTATIONS],
)
@pytest.mark.parametrize("tool", oracle.TOOLS)
def test_output_file_mutation_of_the_serialize_node_makes_the_oracle_fail(tool, change):
    # T21 (trace oracle and case runner, extension 6; goal: the trace oracle
    # maps and proves the other calls of the CLI nodes, and fails closed on
    # each other call): the check of the output file is the structural
    # matcher parsed, which is as strong as assert L2257.
    case = node_of(CASES.nodes, SERIALIZE).cases[0]
    assert node_of(CASES.nodes, SERIALIZE).asserts["L2257"] == [
        "lint:files[outfile.json].parsed"
    ]
    assert case.checks["files"]["outfile.json"] == {
        "parsed": {"format": "json", "path": "[*].file", "distinct": True, "length": 2}
    }
    result = check(tool, trace=_serialize_output(change, tool))
    found = errors_with(result, "check 2: the checks on the traced outputs give fail")
    assert found and all(e.startswith(SERIALIZE) for e in result["errors"]), result[
        "errors"
    ]


def test_each_trace_is_of_its_tool():
    for tool, trace in TRACES.items():
        assert oracle.trace_errors(trace, tool, list(trace["nodes"])) == []
        assert trace["sqlfluff"] == "4.4.0"
        assert trace["root_config"] == {}
    assert TRACES["sqlfluff-rs"]["sqlfluffrs"] == "4.4.0"
    assert TRACES["sqlfluff-rs"]["parse_runs"]["Parser"] == 0
    assert TRACES["sqlfluff-rs"]["parse_runs"]["RustParser"] > 0


def test_the_pointer_section_makes_the_record_a_part_of_rule_7():
    # Decision 4: T4 adds the pointer section in harness/not-reproduced.md.
    # T9 (convert the config tests) adds the 6 rows of the config nodes: each
    # is of a converted node, and no check cites its assert.
    records = oracle.load_not_reproduced()
    assert records.errors == []
    # The rows are in the order of the nodes of the scope.
    assert [(r.node.split("::")[1], r.assert_id) for r in records.records] == [
        # T21 (trace oracle and case runner, extension 6): the asserts of
        # its proof node in the branches of the other output formats.
        *[(SERIALIZE.split("::")[1], f"L{line}") for line in SERIALIZE_OTHER_FORMATS],
        ("test__config__templater_selection[afefhlsakufe-None-True]", "L107"),
        ("test__config__templater_selection[afefhlsakufe-None-True]", "L108"),
        ("test__config__templater_selection[-None-True]", "L107"),
        ("test__config__templater_selection[-None-True]", "L108"),
        ("test__api__immutable_config", "L429"),
        ("test__api__immutable_config", "L433"),
    ]
    assert all(
        r.node.startswith(f"{FLUFFCONFIG}::") or r.node == SERIALIZE
        for r in records.records
    )
    assert records.pointer
    assert RECORDED["not_reproduced"] == {"records": 17, "pointer": True}
    cited = {n.id: n.asserts for n in CASES.nodes}
    for r in records.records:
        assert r.assert_id not in cited[r.node], r
    for tool in oracle.TOOLS:
        assert RECORDED["tools"][tool]["counts"]["not_reproduced"] == 17


def test_design_record_gives_the_limits():
    section = DESIGN[DESIGN.index("### Limits of the oracle") :]
    section = section[: section.index("\n## ")]
    for item in (
        "1. Inputs.",
        "2. Order.",
        "3. Meaning.",
        "4. Asserts.",
        "5. Processes.",
        "6. In process.",
        "7. Tools and classes.",
        "8. `--rust`",
    ):
        assert item in section, item
    # T19 (trace oracle and case runner, extension 4): each new map in "Trace
    # oracle", and its limits.
    words = " ".join(section.split())
    for text in (
        "Error of a FluffConfig construction (T8 and T19",
        "Simple-API parse with a config (T19)",
        "A FluffConfig loader call that returns",
        # T20 (trace oracle and case runner, extension 5).
        "Command call (T20): `Command.main` of a sqlfluff command",
        "`get_config` call (T20): only a call that returns",
        # T21 (trace oracle and case runner, extension 6).
        "Call in the submodule root with a temporary folder (T21",
        "File contents (T21): the trace and the runner compare the bytes",
        "State of the node that the trace does not see",
        "the worker processes of the sqlfluff runner in a CLI call"
        " (`CliRunner.invoke`) are a part of the call",
    ):
        assert text in words, text
    oracle_section = DESIGN[DESIGN.index("## Trace oracle") :]
    oracle_words = " ".join(oracle_section[: oracle_section.index("\n## ")].split())
    for text in (
        "Maps of T19",
        "Error of a FluffConfig construction: the CLI input of",
        "Simple-API parse with a config (`sqlfluff.parse(sql, config=C)`)",
        "Maps of T20",
        "Command call (`Command.main` of a sqlfluff command or of the group",
        "`get_config` call (`get_config(extra_config_path, ignore_local_config,",
        # T21 (trace oracle and case runner, extension 6).
        "Maps of T21",
        "Call in the submodule root with a temporary folder (a CLI call or a"
        " command call; `oracle._in_root`)",
        "File that is not UTF-8 text: the trace and the case give its bytes",
        "Worker processes of a CLI call: with more than 1 process",
    ):
        assert text in oracle_words, text


# Mutations of a case. Each one must make the oracle fail.


def _set(node_id, change):
    nodes = copy.deepcopy(CASES.nodes)
    change(node_of(nodes, node_id))
    return nodes


def _argv(node):
    node.cases[0].argv[-1] = "test/fixtures/linter/indentation_errors.sql"


def _swap(node):
    node.cases.reverse()


def _extra_case(node):
    node.cases.append(copy.deepcopy(node.cases[0]))
    node.cases[-1].name = "again"


def _uncite(aid):
    return lambda node: node.asserts.pop(aid)


def _checks(path, value):
    """Set a value in the checks of the first case (path of keys)."""

    def change(node):
        target = node.cases[0].checks
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value

    return change


def _config_value(node):
    files = node.cases[0].files
    files[".sqlfluff"] = files[".sqlfluff"].replace("trailing", "leading")


def _file_content(node):
    node.cases[0].files["testing.sql"] += "-- x\n"


def _no_files_check(node):
    node.cases[1].checks.pop("files")


def _kwargs_config(node):
    files = node.cases[0].files
    files[".sqlfluff"] = files[".sqlfluff"].replace("AL09", "CP02")


def _error_config(node):
    files = node.cases[0].files
    files[".sqlfluff"] = files[".sqlfluff"].replace("blah", "upper")


def _jinja_context(node):
    files = node.cases[0].files
    files[".sqlfluff"] = files[".sqlfluff"].replace("foo = bar", "foo = baz")


def _layout_key(node):
    files = node.cases[0].files
    files[".sqlfluff"] = files[".sqlfluff"].replace("bracketed", "select_clause")


def _folder_config(node):
    files = node.cases[0].files
    files[".sqlfluff"] = files[".sqlfluff"].replace("another_table", "a_table")


def _functions_policy(node):
    files = node.cases[0].files
    files[".sqlfluff"] = files[".sqlfluff"].replace(
        "capitalisation.functions", "capitalisation.types"
    )


def _fix_only_stdin(node):
    node.cases[0].stdin = node.cases[0].stdin.replace("I as I", "I")


def _lint_case_of_fix_only(node):
    lint = copy.deepcopy(node.cases[0])
    lint.name, lint.argv = "lint", ["lint", "-f", "json", "-"]
    lint.checks = {"exit_code": 1}
    node.cases.insert(0, lint)


CASE_MUTATIONS = [
    # A changed input.
    ("cli argv", DIRECTED, _argv, "case directed: input argv"),
    ("cli stdin", RENDER, lambda n: setattr(n.cases[0], "stdin", "SELECT 2"), "stdin"),
    ("api sql", CV02, lambda n: setattr(n.cases[0], "sql", "SELECT 1"), "input sql"),
    ("api rules", CV02, lambda n: setattr(n.cases[0], "rules", None), "input rules"),
    (
        "api dialect",
        CV02,
        lambda n: setattr(n.cases[0], "dialect", "bigquery"),
        "input dialect",
    ),
    (
        "api function",
        LT05,
        lambda n: setattr(n.cases[0], "function", "lint"),
        "input function",
    ),
    (
        "linter path",
        EXCLUDE,
        lambda n: n.cases[0].argv.__setitem__(
            -1, "test/fixtures/config/glob_include/test.sql"
        ),
        "input argv",
    ),
    ("case order", VERSION, _swap, "case version_verbose: input argv"),
    # The maps of T16: a Linter string call with a config (stdin and a
    # .sqlfluff file in a temporary folder), and CLI calls with a temporary
    # folder (the files before and after each call).
    ("config value", LT03, _config_value, "case trailing: input files"),
    (
        "no config file",
        LT03,
        lambda n: n.cases[0].files.clear(),
        "case trailing: input files",
    ),
    (
        "Linter stdin",
        LT03,
        lambda n: setattr(n.cases[0], "stdin", "SELECT 1\n"),
        "case trailing: input stdin",
    ),
    (
        "Linter cwd",
        LT03,
        lambda n: setattr(n.cases[0], "cwd", "sqlfluff"),
        "case trailing: input cwd",
    ),
    ("file content", ROUNDTRIP, _file_content, "case lint_before: input files"),
    (
        "tmp argv",
        ROUNDTRIP,
        lambda n: n.cases[2].argv.__setitem__(-1, "{tmp}/other.sql"),
        "case lint_after: input argv",
    ),
    ("missing files check", ROUNDTRIP, _no_files_check, "check 2"),
    (
        "changed files check",
        ROUNDTRIP,
        lambda n: n.cases[1]
        .checks["files"]
        .update({"testing.sql": n.cases[0].files["testing.sql"]}),
        "check 2",
    ),
    ("Linter exit code", LT03, _checks(["exit_code"], 0), "check 2"),
    (
        "Linter violations",
        LT03,
        _checks(["violations", 0, "select", "code"], "LT04"),
        "check 2",
    ),
    ("a case with no call", CV02, _extra_case, "cases with no traced call"),
    # The maps of T17: a Linter made with dialect and rules, and an error of
    # RuleSet.get_rulepack that the CLI gives.
    ("Linter argument config", KWARGS, _kwargs_config, "case lint: input files"),
    (
        "Linter argument stdin",
        KWARGS,
        lambda n: setattr(n.cases[2], "stdin", n.cases[0].stdin),
        "case lint_fixed: input stdin",
    ),
    (
        "Linter argument fixed SQL",
        KWARGS,
        lambda n: n.cases[1].checks["stdout"].update(equals=n.cases[0].stdin),
        "check 2",
    ),
    (
        "Linter argument violations after the fix",
        KWARGS,
        lambda n: n.cases[2].checks["violations"][0]["records"].pop(),
        "check 2",
    ),
    ("error config", REJECTED, _error_config, "case rejected: input files"),
    (
        "error argv",
        REJECTED,
        lambda n: setattr(n.cases[0], "argv", ["lint", "-f", "json", "-"]),
        "case rejected: input argv",
    ),
    ("error exit code", REJECTED, _checks(["exit_code"], 1), "check 2"),
    (
        "error message",
        REJECTED,
        _checks(["stderr", "contains", 0], "Invalid option 'blah' for allow_scalar"),
        "check 2",
    ),
    (
        "uncited error",
        REJECTED,
        _uncite("L106:raises"),
        "assert L106:raises: no check cites it",
    ),
    # A changed expected value.
    ("exit code", DIALECT, _checks(["exit_code"], 1), "check 2"),
    (
        "stdout",
        VERSION,
        _checks(["stdout", "contains", 0], "4.3.0"),
        "check 2",
    ),
    ("stderr", RENDER, _checks(["stderr", "not_contains"], ["User"]), "check 2"),
    ("fixed", LT05, _checks(["fixed"], "SELECT 1\n"), "check 2"),
    (
        "violation record",
        ST03,
        _checks(["violations", 0, "records", 2, "end_file_pos"], 137),
        "check 2",
    ),
    (
        "linter violations",
        EXCLUDE,
        _checks(["violations", 0, "select", "start_line_pos"], 9),
        "check 2",
    ),
    # A missing assert citation.
    ("uncited assert", DIRECTED, _uncite("L108"), "assert L108: no check cites it"),
    ("uncited helper", DIALECT, _uncite("L114:ret_code"), "assert L114:ret_code"),
    ("uncited api", ST03, _uncite("L27"), "assert L27: no check cites it"),
    # T20: a stdout check of a command call (the trace does not read the
    # streams of a command call).
    (
        "stdout check of a command call",
        NO_CORRUPT,
        _checks(["stdout"], {"contains": ["x"]}),
        "case fix: a stdout check; a command call has no stdout",
    ),
    (
        "cites a non-assert",
        CV02,
        lambda n: n.asserts.__setitem__("L9", ["raised:violations[0]"]),
        "cites L9, which is not an assert",
    ),
]


@pytest.mark.parametrize(
    ("node_id", "change", "error"),
    [m[1:] for m in CASE_MUTATIONS],
    ids=[m[0] for m in CASE_MUTATIONS],
)
@pytest.mark.parametrize("tool", oracle.TOOLS)
def test_case_mutation_makes_the_oracle_fail(tool, node_id, change, error):
    result = check(tool, nodes=_set(node_id, change))
    found = errors_with(result, error)
    assert found, result["errors"]
    assert all(e.startswith(node_id) for e in result["errors"]), result["errors"]
    assert result["counts"]["agree"] == len(CASES.nodes) - 1


# Mutations of the trace.


def _trace(change, tool="sqlfluff"):
    trace = copy.deepcopy(TRACES[tool])
    change(trace)
    return trace


def _node(trace, node_id):
    return trace["nodes"][node_id]


def _call(trace, node_id, index=0):
    return trace["nodes"][node_id]["calls"][index]


TRACE_MUTATIONS = [
    (
        "python-internal node with a cli call",
        lambda t: _node(t, INTERNAL)["calls"].append(_call(t, DIRECTED)),
        "class python-internal, but the trace has 1 cli calls",
    ),
    (
        "python-internal node with an api call",
        lambda t: _node(t, INTERNAL)["calls"].append(_call(t, CV02)),
        "class python-internal, but the trace has 1 api calls",
    ),
    (
        "python-internal node that fails",
        lambda t: _node(t, INTERNAL).update(outcome="failed"),
        "the trace of a node that does not pass can be incomplete",
    ),
    (
        "untraced subprocess",
        lambda t: _node(t, CV02)["processes"].append("program (subprocess.Popen)"),
        "starts a process: program (subprocess.Popen)",
    ),
    (
        "untraced subprocess in a python-internal node",
        lambda t: _node(t, INTERNAL)["processes"].append("new Python process"),
        "starts a process: new Python process",
    ),
    (
        "untraced call",
        lambda t: _node(t, DIRECTED)["untraced"].append("a sqlfluff CLI command"),
        "an untraced call: a sqlfluff CLI command",
    ),
    (
        "node of the report not in the trace",
        lambda t: t["nodes"].pop(ST03),
        f"{ST03}: not in the trace",
    ),
    (
        "python-internal node not in the trace",
        lambda t: t["nodes"].pop(INTERNAL),
        f"{INTERNAL}: not in the trace",
    ),
    (
        "a call with no case",
        lambda t: _node(t, CV02)["calls"].append(_call(t, CV02)),
        "2 traced calls, 1 cases: a call has no case",
    ),
    (
        "a call outside the nodes",
        lambda t: t["outside"]["calls"].append(_call(t, CV02)),
        "1 calls outside the nodes",
    ),
    (
        "a process outside the nodes",
        lambda t: t["outside"]["processes"].append("fork"),
        "1 processes outside the nodes",
    ),
    (
        "a node that the oracle did not ask for",
        lambda t: t["nodes"].update({"test/x_test.py::test_x": _node(t, CV02)}),
        "nodes that the oracle did not ask for",
    ),
    (
        "a collection error",
        lambda t: t["collection_errors"].update({"test/x_test.py": "ImportError"}),
        "collection error: test/x_test.py",
    ),
    (
        "a skipped node",
        lambda t: _node(t, CV02).update(outcome="skipped"),
        "the pytest outcome is skipped",
    ),
    (
        "a changed traced output",
        lambda t: _call(t, DIALECT)["outputs"].update(exit_code=0),
        "check 2: the checks on the traced outputs give fail",
    ),
    (
        "a CLI exception",
        lambda t: _call(t, VERSION)["outputs"].update(exception="ValueError: x"),
        "check 2",
    ),
    (
        "a call that raised",
        lambda t: _call(t, CV02).update(raised="APIParsingError: x"),
        "check 2",
    ),
    (
        "a CLI input that the oracle cannot map",
        lambda t: _call(t, DIALECT)["inputs"]["unsupported"].append("env"),
        "case unknown_dialect: env",
    ),
    (
        "a CLI call in another folder",
        lambda t: _call(t, DIALECT)["inputs"].update(cwd="/tmp/x"),
        "input cwd",
    ),
    (
        "a simple-API config",
        lambda t: _call(t, CV02)["inputs"].update(config={"method": "from_path"}),
        "a simple-API call with a config has 0 inner calls",
    ),
    (
        "a simple-API call in another folder",
        lambda t: _call(t, CV02)["inputs"].update(cwd="/tmp/x"),
        "a simple-API call in the folder /tmp/x",
    ),
    (
        "a Linter config of another folder",
        lambda t: _call(t, EXCLUDE)["inputs"]["linter"]["config"]["args"].update(
            path="test/fixtures/config"
        ),
        "is not the folder of",
    ),
    (
        "a Linter config from overrides",
        lambda t: _call(t, EXCLUDE)["inputs"]["linter"].update(
            config={"method": "FluffConfig", "args": {"overrides": {}}}
        ),
        "the oracle maps only FluffConfig.from_path",
    ),
    (
        "a Linter option",
        lambda t: _call(t, EXCLUDE)["inputs"].update(options={"fix": True}),
        "Linter.lint_path options",
    ),
    (
        "a Linter argument",
        lambda t: _call(t, EXCLUDE)["inputs"]["linter"].update(user_rules=["X"]),
        "Linter arguments ['user_rules'] other than config, dialect, rules",
    ),
    (
        "a Linter path call with a Linter argument and no proof",
        lambda t: _call(t, EXCLUDE)["inputs"]["linter"].update(dialect="ansi"),
        "a Linter with a config and the arguments ['dialect']",
    ),
    # The maps of T16. Each call that the maps do not know is an error.
    (
        "a config key that the map does not know",
        lambda t: _call(t, LT03)["inputs"].update(
            config_file={
                "error": "core:not_a_key: the map knows only the keys of the"
                " default config"
            }
        ),
        "case trailing: the config of the Linter: core:not_a_key",
    ),
    (
        "a config file that the CLI loads as another config",
        lambda t: _call(t, LT03)["inputs"].update(config_proof=["core:rule_allowlist"]),
        "the keys ['core:rule_allowlist'] are different",
    ),
    (
        "a config that changed after the Linter was made",
        lambda t: _call(t, LT03)["inputs"].update(config_changed=True),
        "the config of the Linter changed after the Linter was made",
    ),
    (
        "an unknown Linter method",
        lambda t: _call(t, LT03)["inputs"].update(method="lint_rendered"),
        "case trailing: the Linter method 'lint_rendered'",
    ),
    (
        "an untraced Linter call",
        lambda t: _node(t, LT03).update(
            untraced_linter=["a Linter parse (Linter.parse_rendered)"]
        ),
        "an untraced Linter call: a Linter parse (Linter.parse_rendered)",
    ),
    (
        "an untraced Linter call outside the nodes",
        lambda t: t["outside"].update(untraced_linter=["a Linter render"]),
        "1 untraced_linter outside the nodes",
    ),
    (
        "a Linter string option",
        lambda t: _call(t, LT03)["inputs"]["options"].update(fname="a.sql"),
        "Linter.lint_string_wrapped option fname='a.sql'",
    ),
    (
        "a Linter string argument",
        lambda t: _call(t, LT03)["inputs"]["linter"].update(formatter="<f>"),
        "case trailing: Linter arguments ['formatter'] other than config, dialect",
    ),
    (
        "a Linter string call in another folder",
        lambda t: _call(t, LT03)["inputs"].update(cwd="/tmp/x"),
        "a Linter string call in the folder /tmp/x",
    ),
    (
        "a carriage return on stdin",
        lambda t: _call(t, LT03)["inputs"].update(sql="SELECT 1\r\n"),
        "the SQL has a carriage return",
    ),
    (
        "a fix run with other violations than a lint run",
        lambda t: _call(t, LT03)["inputs"]["options"].update(fix=True)
        or _call(t, LT03)["outputs"].update(
            fixed="x", lint={"records": [], "violations": 0}
        ),
        "the violations of the fix run are not the violations of a lint run",
    ),
    (
        "a config file in the temporary folder",
        lambda t: _call(t, ROUNDTRIP)["inputs"]["tmp"]["files"].update(
            {".sqlfluff": "[sqlfluff]\n"}
        ),
        "the temporary folder has the config or ignore files ['.sqlfluff']",
    ),
    (
        "a sqlfluff config above the temporary folder",
        lambda t: _call(t, ROUNDTRIP)["inputs"]["tmp"].update(
            outer_config={"core": {"dialect": "ansi"}}
        ),
        "a folder above the temporary folder has a sqlfluff config",
    ),
    (
        "a path in the sqlfluff root with a temporary folder",
        lambda t: _call(t, ROUNDTRIP)["inputs"]["tmp"].update(cwd_paths=["test"]),
        "the arguments ['test'] are paths in the sqlfluff root",
    ),
    (
        "a temporary folder and another working folder",
        lambda t: _call(t, ROUNDTRIP)["inputs"].update(cwd="/x"),
        "a CLI call in the folder /x with a temporary folder",
    ),
    (
        "2 temporary folders",
        lambda t: _call(t, ROUNDTRIP)["inputs"]["unsupported"].append(
            "2 temporary folders"
        ),
        "case lint_before: 2 temporary folders",
    ),
    (
        "a changed file after the call",
        lambda t: _call(t, ROUNDTRIP, 1)["outputs"]["files"].update(
            {"testing.sql": "x"}
        ),
        "check 2",
    ),
    (
        "a Linter path config from overrides that the map does not know",
        lambda t: _call(t, EXCLUDE)["inputs"].update(
            linter={"config": {"method": "FluffConfig", "args": {}}},
            overrides={
                "values": {"templater": "jinja"},
                "extra_config_path": None,
                "ignore_local_config": False,
                "proof": [],
            },
        ),
        "the overrides ['templater']; the map knows only",
    ),
    (
        "a Linter path config that is not its overrides",
        lambda t: _call(t, EXCLUDE)["inputs"].update(
            linter={"config": {"method": "FluffConfig", "args": {}}},
            overrides={
                "values": {"dialect": "ansi"},
                "extra_config_path": None,
                "ignore_local_config": False,
                "proof": ["layout:type:comma:line_position"],
            },
        ),
        "is not FluffConfig(overrides=<its overrides>)",
    ),
    (
        "a Linter path config from overrides gives lint options",
        lambda t: _call(t, EXCLUDE)["inputs"].update(
            linter={"config": {"method": "FluffConfig", "args": {}}},
            overrides={
                "values": {"dialect": "ansi", "rules": "LT01"},
                "extra_config_path": None,
                "ignore_local_config": False,
                "proof": [],
            },
        ),
        "input argv: the case gives ['lint', '-f', 'json', 'test/fixtures",
    ),
    # The maps of T17. Each call that the maps do not know is an error.
    (
        "Linter arguments that are not the overrides",
        lambda t: _call(t, KWARGS)["inputs"]["linter"]["kwargs_config"][
            "values"
        ].update(rules="CP02"),
        "case lint: the Linter arguments {'dialect': 'ansi', 'rules': ['AL09']}"
        " give the overrides",
    ),
    (
        "a Linter argument config that is not its overrides",
        lambda t: _call(t, KWARGS)["inputs"]["linter"]["kwargs_config"].update(
            proof=["core:dialect"]
        ),
        "is not FluffConfig(overrides=<its overrides>)",
    ),
    (
        "Linter arguments with no proof",
        lambda t: _call(t, KWARGS)["inputs"]["linter"].pop("kwargs_config"),
        "case lint: a Linter with the arguments ['dialect', 'rules']: the trace"
        " has no proof of its config",
    ),
    (
        "a Linter rules argument that is not a list",
        lambda t: _call(t, KWARGS, 1)["inputs"]["linter"].update(rules="AL09"),
        "case lint_fixed: the Linter argument rules='AL09'",
    ),
    (
        "an error that the CLI gives as another error",
        lambda t: _call(t, REJECTED)["cli"]["errors"][0].update(error="ValueError"),
        "case rejected: the CLI does not give the same error",
    ),
    (
        "an error that the CLI does not give",
        lambda t: _call(t, REJECTED)["cli"].update(errors=[]),
        "the CLI run gets []",
    ),
    (
        "an error of a function that the map does not know",
        lambda t: _call(t, REJECTED)["inputs"].update(function="FluffConfig.from_path"),
        "of FluffConfig.from_path; the oracle maps only an error of",
    ),
    (
        "an error with no CLI input",
        lambda t: _call(t, REJECTED).pop("cli")
        and _call(t, REJECTED)["inputs"].update(no_cli_input="the reason"),
        "case rejected: the error",
    ),
    (
        "an error with another CLI output",
        lambda t: _call(t, REJECTED)["cli"].update(exit_code=1),
        "check 2",
    ),
    (
        "an error call in another folder",
        lambda t: _call(t, REJECTED)["inputs"].update(cwd="/tmp/x"),
        "an error call in the folder /tmp/x",
    ),
    (
        "a FluffConfig.from_string error that the CLI gives from another function",
        lambda t: _call(t, RUST_CONFIG_ERROR)["cli"]["errors"][0].update(
            function="FluffConfig.from_string"
        ),
        "case rejected: the CLI does not give the same error",
    ),
    (
        "a FluffConfig.from_string error with no CLI input",
        lambda t: _call(t, RUST_CONFIG_ERROR).pop("cli")
        and _call(t, RUST_CONFIG_ERROR)["inputs"].update(no_cli_input="overrides"),
        "case rejected: the error",
    ),
    (
        "a FluffConfig.from_string error with another config file",
        lambda t: _call(t, RUST_CONFIG_ERROR)["cli"]["files"].update(
            {".sqlfluff": "[sqlfluff]\n"}
        ),
        "case rejected: input files",
    ),
    (
        "python-internal node that skips for another reason",
        lambda t: _node(t, CP01_SPY).update(skip_reason="Skipped: other"),
        "the pytest outcome is skipped",
    ),
    (
        "python-internal node that skips with a traced call",
        lambda t: _node(t, CP01_SPY)["calls"].append(_call(t, LT03)),
        "skipped with",
    ),
    (
        "python-internal node with an error call that maps",
        lambda t: _node(t, INTERNAL)["calls"].append(_call(t, REJECTED)),
        "class python-internal, but the error",
    ),
    (
        "a test helper call with no inner call",
        lambda t: _node(t, CV02)["calls"].__setitem__(
            0,
            {
                "kind": "helper",
                "inputs": {
                    "function": "assert_rule_raises_violations_in_file",
                    "args": {},
                    "cwd": "{sqlfluff}",
                },
                "inner": [],
            },
        ),
        "has 0 inner calls, not 1 call of the kind linter",
    ),
    (
        "a test helper that the map does not know",
        lambda t: _node(t, CV02)["calls"].__setitem__(
            0,
            {
                "kind": "helper",
                "inputs": {"function": "assert_rule_fail_in_sql", "cwd": "{sqlfluff}"},
                "inner": [],
            },
        ),
        "the test helper assert_rule_fail_in_sql; the oracle maps only",
    ),
    (
        "a simple-API config with 2 inner calls",
        lambda t: _call(t, CV02)["inputs"].update(config={"method": "FluffConfig"})
        or _call(t, CV02).update(inner=[_call(t, LT03), _call(t, LT03)]),
        "a simple-API call with a config has 2 inner calls",
    ),
    (
        "a call of an unknown kind",
        lambda t: _call(t, CV02).update(kind="other"),
        "a traced call of the unknown kind 'other'",
    ),
    (
        "a root config",
        lambda t: t.update(root_config={"core": {"dialect": "ansi"}}),
        "the sqlfluff root has a sqlfluff config",
    ),
    (
        "another sqlfluff version",
        lambda t: t.update(sqlfluff="4.3.0"),
        "the trace is of sqlfluff 4.3.0",
    ),
    (
        "a trace of the other tool",
        lambda t: t.update(rust=True),
        "the trace is not of the tool sqlfluff",
    ),
]


@pytest.mark.parametrize(
    ("change", "error"),
    [m[1:] for m in TRACE_MUTATIONS],
    ids=[m[0] for m in TRACE_MUTATIONS],
)
def test_trace_mutation_makes_the_oracle_fail(change, error):
    result = check(trace=_trace(change))
    assert errors_with(result, error), result["errors"]


def test_rust_trace_mutations_make_the_oracle_fail():
    def python_parser(trace):
        trace["parse_runs"]["Parser"] = 1

    result = check("sqlfluff-rs", trace=_trace(python_parser, "sqlfluff-rs"))
    assert errors_with(result, "--rust: the parse runs are"), result["errors"]
    result = check("sqlfluff-rs", trace=TRACES["sqlfluff"])
    assert errors_with(result, "the trace is not of the tool sqlfluff-rs")
    # T21 (trace oracle and case runner, extension 6): each worker process of
    # a CLI call has the Rust settings. A worker with no Rust settings (as in
    # a trace of sqlfluff), or whose settings failed, is an error.
    for value in (False, "SystemExit: error: --rust needs sqlfluffrs"):

        def no_rust(trace, value=value):
            _call(trace, PROCESSES)["processes"][0]["rust"] = value

        result = check("sqlfluff-rs", trace=_trace(no_rust, "sqlfluff-rs"))
        assert errors_with(
            result,
            f"{PROCESSES}: a worker process of a CLI call has the Rust settings"
            f" {value!r}, not True; the trace is not of the tool sqlfluff-rs",
        ), result["errors"]
    # T8: a mock or spy node can have Linter string calls only with a
    # unittest.mock patch, and only sqlfluff (no Rust parser) can skip it.
    for node_id in (CP01_SPY, CP01_MOCK):
        assert _node(TRACES["sqlfluff-rs"], node_id)["mocks"]
        trace = _trace(lambda t, n=node_id: _node(t, n).pop("mocks"), "sqlfluff-rs")
        result = check("sqlfluff-rs", trace=trace)
        assert errors_with(
            result,
            "linter_string calls and the node patches nothing with unittest.mock",
        ), result["errors"]
    skipped = copy.deepcopy(TRACES["sqlfluff"]["nodes"][CP01_SPY])
    assert skipped["outcome"] == "skipped"
    trace = _trace(lambda t: t["nodes"].update({CP01_SPY: skipped}), "sqlfluff-rs")
    result = check("sqlfluff-rs", trace=trace)
    assert errors_with(result, "the pytest outcome is skipped"), result["errors"]


def test_a_failed_node_can_stop_before_its_last_call():
    # The first case of the version node fails and pytest stops there.
    def stop(trace):
        node = _node(trace, VERSION)
        node["outcome"] = "failed"
        node["calls"] = node["calls"][:1]
        node["calls"][0]["outputs"]["exit_code"] = 1

    report = copy.deepcopy(REPORT)
    for node in report["nodes"]:
        if node["id"] == VERSION:
            node["results"]["sqlfluff"]["status"] = "fail"
    result = check(trace=_trace(stop), report=report)
    assert result["errors"] == []
    nodes = {n["id"]: n for n in result["nodes"]}
    assert [c["status"] for c in nodes[VERSION]["cases"]] == ["fail", "not traced"]
    # If the traced case passes, the stop is not a failure of a check.
    result = check(
        trace=_trace(
            lambda t: stop(t) or _call(t, VERSION)["outputs"].update(exit_code=0)
        ),
        report=report,
    )
    assert errors_with(result, "cases with no traced call: ['version_verbose']")


# Mutations of the report.


def _report(change):
    report = copy.deepcopy(REPORT)
    change(report)
    return report


def _status(node_id, status):
    def change(report):
        for node in report["nodes"]:
            if node["id"] == node_id:
                node["results"]["sqlfluff"]["status"] = status

    return change


@pytest.mark.parametrize(
    ("change", "error"),
    [
        (_status(CV02, "fail"), "check 3: the report gives fail, pytest gives passed"),
        (_status(CV02, "error"), "check 3: the report gives error"),
        (lambda r: r["nodes"].pop(0), "the report is not of the case files"),
        (
            lambda r: r["excluded"].append(
                {
                    "id": "test/cli/commands_test.py::test___main___help",
                    "class": "python-internal",
                }
            ),
            "test___main___help: not in the trace",
        ),
    ],
)
def test_report_mutation_makes_the_oracle_fail(change, error):
    result = check(report=_report(change))
    assert errors_with(result, error), result["errors"]


# The exit code of scripts/s7-tests/oracle on the 4 checks. The script checks
# the recorded traces (--trace) and does not run the tools.


def _oracle_script():
    loader = importlib.machinery.SourceFileLoader(
        "s7_tests_oracle_script", str(SCRIPTS / "oracle")
    )
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def _run_oracle(tmp_path, monkeypatch, nodes=None, report=None, trace=None):
    """Run the oracle script on the recorded traces. trace: a changed trace
    of sqlfluff."""
    script = _oracle_script()
    if nodes is not None:
        cases = dataclasses.replace(CASES, nodes=nodes)
        monkeypatch.setattr(script.caseformat, "load", lambda: cases)
    argv = ["--out", str(tmp_path / "oracle.json")]
    for tool in oracle.TOOLS:
        path = RESULTS / f"oracle-trace-{tool}.json"
        if trace is not None and tool == "sqlfluff":
            path = tmp_path / "trace.json"
            path.write_text(json.dumps(trace), encoding="utf8")
        argv += ["--trace", f"{tool}={path}"]
    if report is not None:
        path = tmp_path / "report.json"
        path.write_text(json.dumps(report), encoding="utf8")
        argv += ["--report", str(path)]
    return script.main(argv)


EXIT_MUTATIONS = [
    ("a case input that differs from the trace", DIRECTED, _argv, None, "input argv"),
    (
        "a check that fails on the traced output",
        DIALECT,
        _checks(["exit_code"], 1),
        None,
        "check 2",
    ),
    (
        "a status that differs from the report",
        None,
        None,
        _status(CV02, "fail"),
        "check 3: the report gives fail",
    ),
    (
        "a source assert with no citing check and no record",
        DIRECTED,
        _uncite("L108"),
        None,
        "assert L108: no check cites it and no record has it",
    ),
]


def test_the_oracle_exits_0_on_the_recorded_traces(tmp_path, monkeypatch, capsys):
    assert _run_oracle(tmp_path, monkeypatch) == 0
    assert "error:" not in capsys.readouterr().err
    assert json.loads((tmp_path / "oracle.json").read_text("utf8")) == RECORDED


@pytest.mark.parametrize(
    ("node_id", "change", "report_change", "error"),
    [m[1:] for m in EXIT_MUTATIONS],
    ids=[m[0] for m in EXIT_MUTATIONS],
)
def test_a_failed_check_makes_the_oracle_exit_1(
    tmp_path, monkeypatch, capsys, node_id, change, report_change, error
):
    nodes = None if change is None else _set(node_id, change)
    report = None if report_change is None else _report(report_change)
    assert _run_oracle(tmp_path, monkeypatch, nodes, report) == 1
    errors = [e for e in capsys.readouterr().err.splitlines() if error in e]
    assert errors, error
    assert all(e.startswith("error: ") for e in errors)


# T16: a mutation of each new map (a Linter string call with a config, and
# CLI calls with a temporary folder) gives exit code 1.
MAP_EXIT_MUTATIONS = [
    ("a changed config value", LT03, _config_value, "case trailing: input files"),
    (
        "a changed stdin",
        LT03,
        lambda n: setattr(n.cases[0], "stdin", "SELECT 1\n"),
        "case trailing: input stdin",
    ),
    (
        "a changed file content",
        ROUNDTRIP,
        _file_content,
        "case lint_before: input files",
    ),
    (
        "a missing file check",
        ROUNDTRIP,
        _no_files_check,
        "check 2: the checks on the traced outputs give fail",
    ),
    # T17: a Linter made with dialect and rules, and an error call.
    (
        "a changed config of Linter arguments",
        KWARGS,
        _kwargs_config,
        "case lint: input files",
    ),
    (
        "a changed config of an error call",
        REJECTED,
        _error_config,
        "case rejected: input files",
    ),
    # T18: the Jinja context, the keys of a layout type, and a config file
    # in the temporary folder of a call in the sqlfluff root.
    ("a changed Jinja context", JJ01, _jinja_context, "case lint: input files"),
    ("a changed layout key", LT01_JINJA, _layout_key, "case fix: input files"),
    (
        "a changed config file in the folder",
        TEMPLATED,
        _folder_config,
        "case lint_before: input files",
    ),
    # T22: the capitalisation_policy of the functions, and a fix run with
    # other violations than a lint run (only the fix case: a lint case of the
    # call is an error).
    (
        "a changed rule section of the capitalisation_policy",
        REJECTED_FUNCTIONS,
        _functions_policy,
        "case rejected: input files",
    ),
    (
        "a changed stdin of a fix run with other violations",
        FIX_ONLY,
        _fix_only_stdin,
        "case fix: input stdin",
    ),
    (
        "a lint case of a fix run with other violations",
        FIX_ONLY,
        _lint_case_of_fix_only,
        "case lint: input argv",
    ),
]


@pytest.mark.parametrize(
    ("node_id", "change", "error"),
    [m[1:] for m in MAP_EXIT_MUTATIONS],
    ids=[m[0] for m in MAP_EXIT_MUTATIONS],
)
def test_a_changed_map_case_makes_the_oracle_exit_1(
    tmp_path, monkeypatch, capsys, node_id, change, error
):
    assert _run_oracle(tmp_path, monkeypatch, _set(node_id, change)) == 1
    errors = [e for e in capsys.readouterr().err.splitlines() if error in e]
    # Each tool: sqlfluff and sqlfluff-rs.
    for tool in oracle.TOOLS:
        assert [e for e in errors if e.startswith(f"error: {tool}: {node_id}: ")]
    assert len(errors) == len(oracle.TOOLS), errors


# T19: a changed config of a FluffConfig error, and a lint option that the
# arguments of FluffConfig.from_kwargs do not give.
MAP_EXIT_MUTATIONS += [
    (
        "a changed config of a FluffConfig error",
        OUTDATED,
        lambda n: n.cases[0].files.update(
            {".sqlfluff": "[sqlfluff]\ndialect = ansi\ntemplater = raw\n"}
        ),
        "case outdated: input files",
    ),
    (
        "a lint option of a FluffConfig.from_kwargs error",
        NO_DIALECT,
        lambda n: setattr(n.cases[0], "argv", ["lint", "--rules", "LT01", "-"]),
        "case no_dialect: input argv",
    ),
    (
        "a config file of a FluffConfig.from_kwargs error",
        NO_DIALECT,
        lambda n: n.cases[0].files.update({".sqlfluff": "[sqlfluff]\nrules = LT01\n"}),
        "case no_dialect: input files",
    ),
]

# T20: a changed argv or file of a command call, and a changed option of a
# get_config call.
MAP_EXIT_MUTATIONS += [
    (
        "a changed argv of a command call",
        NO_CORRUPT,
        lambda n: n.cases[0].argv.__setitem__(3, "ansi"),
        "case fix: input argv",
    ),
    (
        "a changed file of a command call",
        NO_CORRUPT,
        lambda n: n.cases[0].files.update({"testing.sql": "SELECT 1;\n"}),
        "case fix: input files",
    ),
    (
        "a command call in the sqlfluff root",
        NO_CORRUPT,
        lambda n: setattr(n.cases[0], "cwd", "sqlfluff"),
        "case fix: input cwd",
    ),
    (
        "a changed option of a get_config call",
        DEFAULT_CONFIG,
        lambda n: n.cases[0].argv.remove("--ignore-local-config"),
        "case get_config: input argv",
    ),
    (
        "a stdin of a get_config call",
        DEFAULT_CONFIG,
        lambda n: setattr(n.cases[0], "stdin", "SELECT 1\n"),
        "case get_config: input stdin",
    ),
]


# An unmapped call gives exit code 1 and a message: a config with a key that
# the map does not know (trace-nodes records the error, see
# test_trace_step_maps_the_calls_of_t16), and a Linter method that the
# trace does not map (an untraced Linter render or parse).
UNMAPPED = [
    (
        "a config key that the map does not know",
        lambda t: _call(t, LT03)["inputs"].update(
            config_file={
                "error": "core:not_a_key: the map knows only the keys of the"
                " default config"
            }
        ),
        f"error: sqlfluff: {LT03}: case trailing: the config of the Linter:"
        " core:not_a_key: the map knows only the keys of the default config",
    ),
    (
        "an unknown Linter method",
        lambda t: _node(t, LT03).update(
            untraced_linter=["a Linter render (Linter.render_string)"]
        ),
        f"error: sqlfluff: {LT03}: an untraced Linter call: a Linter render"
        " (Linter.render_string)",
    ),
    # T17: Linter arguments with no proof of the config, and an error that
    # the CLI run does not give.
    (
        "Linter arguments with no proof of the config",
        lambda t: _call(t, KWARGS)["inputs"]["linter"].pop("kwargs_config"),
        f"error: sqlfluff: {KWARGS}: case lint: a Linter with the arguments"
        " ['dialect', 'rules']: the trace has no proof of its config",
    ),
    (
        "an error that the CLI does not give",
        lambda t: _call(t, REJECTED)["cli"].update(errors=[]),
        f"error: sqlfluff: {REJECTED}: case rejected: the CLI does not give the"
        f" same error: the test gets {_call(TRACES['sqlfluff'], REJECTED)['error']!r}"
        " from RuleSet.get_rulepack, the CLI run gets []",
    ),
    # T18: a call in the sqlfluff root with a config file in its temporary
    # folder, with no run in the folder, with an error of that run, and with
    # other outputs of that run.
    (
        "a config file in the folder and no run in the folder",
        lambda t: _call(t, TEMPLATED)["outputs"].pop("cwd_outputs"),
        f"error: sqlfluff: {TEMPLATED}: case lint_before: the temporary folder"
        " has the config or ignore files ['.sqlfluff']; the case runs in the"
        " folder, the call did not, and the trace has no run of the call in the"
        " folder",
    ),
    (
        "a config file in the folder and an error of the run in the folder",
        lambda t: _call(t, TEMPLATED, 1)["outputs"].update(
            cwd_outputs={"error": "OSError: x"}
        ),
        f"error: sqlfluff: {TEMPLATED}: case fix: the temporary folder has the"
        " config or ignore files ['.sqlfluff']; the run of the call in the folder:"
        " OSError: x",
    ),
    (
        "a config file in the folder and other outputs of the run in the folder",
        lambda t: _call(t, TEMPLATED, 2)["outputs"]["cwd_outputs"].update(
            exit_code=1, files={}
        ),
        f"error: sqlfluff: {TEMPLATED}: case lint_after: the temporary folder"
        " has the config or ignore files ['.sqlfluff']; the run of the call in"
        " the folder gives other outputs: ['exit_code', 'files']",
    ),
    # T22: a fix run with other violations than a lint run whose result the
    # node reads in another way than fix_string, with no reads in the trace,
    # or of Linter.lint_string_wrapped; and the capitalisation_policy in a
    # rule section that the map does not know.
    (
        "a read of the violations of a fix run with other violations",
        lambda t: _call(t, FIX_ONLY)["reads"].append("violations"),
        f"error: sqlfluff: {FIX_ONLY}: case fix: {FIX_RUN}, and the node reads"
        " ['violations'] of the result; the map allows only ['fix_string']",
    ),
    (
        "a special method of the result of a fix run with other violations",
        lambda t: _call(t, FIX_ONLY)["reads"].append("__iter__"),
        f"error: sqlfluff: {FIX_ONLY}: case fix: {FIX_RUN}, and the node reads"
        " ['__iter__'] of the result; the map allows only ['fix_string']",
    ),
    (
        "a fix run with other violations and no reads",
        lambda t: _call(t, FIX_ONLY).pop("reads"),
        f"error: sqlfluff: {FIX_ONLY}: case fix: {FIX_RUN}, and the trace has no"
        " reads of the result",
    ),
    (
        "a fix run with other violations of Linter.lint_string_wrapped",
        lambda t: _call(t, FIX_ONLY)["inputs"].update(method="lint_string_wrapped"),
        f"error: sqlfluff: {FIX_ONLY}: case fix: {FIX_RUN}, and the trace watches"
        " the reads only of the result of Linter.lint_string, not of"
        " Linter.lint_string_wrapped",
    ),
    (
        "the capitalisation_policy in another rule section",
        lambda t: _call(t, REJECTED_FUNCTIONS).pop("cli")
        and _call(t, REJECTED_FUNCTIONS)["inputs"].update(
            no_cli_input="the config model: rules:capitalisation.types:"
            "capitalisation_policy: the map knows only the keys of the default"
            " config and the extra keys"
        ),
        f"error: sqlfluff: {REJECTED_FUNCTIONS}: case rejected: the error"
        f" {_call(TRACES['sqlfluff'], REJECTED_FUNCTIONS)['error']!r} of"
        " RuleSet.get_rulepack: the config model:"
        " rules:capitalisation.types:capitalisation_policy: the map knows only"
        " the keys of the default config and the extra keys",
    ),
]


_OUTDATED_ERROR = _call(TRACES["sqlfluff"], OUTDATED)["error"]
_NO_DIALECT_ERROR = _call(TRACES["sqlfluff"], NO_DIALECT)["error"]


def _cli_error(node_id, **change):
    def run(trace):
        error = _call(trace, node_id)["cli"]["errors"][0]
        for key, value in change.items():
            error[key] = value(error[key]) if callable(value) else value

    return run


# T19: an error of a FluffConfig construction that the CLI gives with another
# file name, from a function that does not load or check the config, or not
# first; and one with no CLI input.
UNMAPPED += [
    (
        "a FluffConfig error that names another file in the CLI run",
        _cli_error(OUTDATED, error=lambda e: e.replace(".sqlfluff", "setup.cfg")),
        f"error: sqlfluff: {OUTDATED}: case outdated: the CLI does not give the"
        f" same error: the test gets {_OUTDATED_ERROR!r} from FluffConfig, the CLI"
        " run gets [{'function': 'FluffConfig.from_root', 'error':"
        f" {_OUTDATED_ERROR.replace('<provided configs>', '{tmp}/setup.cfg')!r}}}]",
    ),
    (
        "a FluffConfig error that the CLI gives from another function",
        _cli_error(NO_DIALECT, function="Linter"),
        f"error: sqlfluff: {NO_DIALECT}: case no_dialect: the CLI does not give the"
        f" same error: the test gets {_NO_DIALECT_ERROR!r} from"
        " FluffConfig.from_kwargs, the CLI run gets [{'function': 'Linter',"
        f" 'error': {_NO_DIALECT_ERROR!r}}}]",
    ),
    (
        "a FluffConfig error that the CLI does not give first",
        lambda t: _call(t, NO_DIALECT)["cli"]["errors"].insert(
            0, {"function": "FluffConfig.from_root", "error": "SQLFluffUserError: x"}
        ),
        f"error: sqlfluff: {NO_DIALECT}: case no_dialect: the CLI does not give the"
        f" same error: the test gets {_NO_DIALECT_ERROR!r} from"
        " FluffConfig.from_kwargs, the CLI run gets [{'function':"
        " 'FluffConfig.from_root', 'error': 'SQLFluffUserError: x'},"
        " {'function': 'FluffConfig.verify_dialect_specified', 'error':"
        f" {_NO_DIALECT_ERROR!r}}}]",
    ),
    (
        "the name of the configs in the error of FluffConfig.from_kwargs",
        lambda t: _call(t, NO_DIALECT).update(
            error="SQLFluffUserError: Config file '<provided configs>' x"
        )
        or _cli_error(
            NO_DIALECT,
            function="FluffConfig.from_root",
            error="SQLFluffUserError: Config file '{tmp}/.sqlfluff' x",
        )(t),
        f"error: sqlfluff: {NO_DIALECT}: case no_dialect: the CLI does not give the"
        " same error: the test gets \"SQLFluffUserError: Config file '<provided"
        " configs>' x\" from FluffConfig.from_kwargs, the CLI run gets"
        " [{'function': 'FluffConfig.from_root', 'error': \"SQLFluffUserError:"
        " Config file '{tmp}/.sqlfluff' x\"}]",
    ),
    (
        "a FluffConfig error with no CLI input",
        lambda t: _call(t, OUTDATED).pop("cli")
        and _call(t, OUTDATED)["inputs"].update(
            no_cli_input="FluffConfig.from_path failed: the trace gives the CLI"
            " only the inputs of FluffConfig, from_kwargs, and from_string, not"
            " config files"
        ),
        f"error: sqlfluff: {OUTDATED}: case outdated: the error {_OUTDATED_ERROR!r}"
        " of FluffConfig: FluffConfig.from_path failed: the trace gives the CLI"
        " only the inputs of FluffConfig, from_kwargs, and from_string, not config"
        " files",
    ),
]


def _config_proof(node_id, **change):
    def run(trace):
        _call(trace, node_id)["cli"].update(change)

    return run


_DEFAULT_ARGV = [
    "lint",
    "--config",
    "test/fixtures/config/toml/pyproject.toml",
    "--ignore-local-config",
    "-",
]


def _other_verbose(trace):
    _call(trace, DEFAULT_CONFIG)["cli"]["configs"][1]["configs"]["core"]["verbose"] = 1


def _other_type(trace):
    # True and 1 are equal in Python; the configs are not the same.
    core = _call(trace, DEFAULT_CONFIG)["cli"]["configs"][0]["configs"]["core"]
    assert core["nocolor"] is True
    core["nocolor"] = 1


def _other_structure(trace):
    # 2 configs that give the same joined keys ("a:b").
    call = _call(trace, DEFAULT_CONFIG)
    call["outputs"]["configs"]["a:b"] = 1
    for config in call["cli"]["configs"]:
        config["configs"]["a"] = {"b": 1}


# T20: a command call with an input that the case cannot give (the trace marks
# it), with no SystemExit, or with a stdout check; a get_config call whose CLI
# run gives another config, runs another argv, has no get_config call, or is
# missing, and a get_config call that raised.
UNMAPPED += [
    (
        "a command call with NO_COLOR",
        lambda t: _call(t, NO_CORRUPT)["inputs"]["unsupported"].append(
            "the environment variable NO_COLOR='1': the case runner does not give it"
        ),
        f"error: sqlfluff: {NO_CORRUPT}: case fix: the environment variable"
        " NO_COLOR='1': the case runner does not give it",
    ),
    (
        "a command call that returned",
        lambda t: _call(t, NO_CORRUPT).update(outputs={"returned": True}),
        f"error: sqlfluff: {NO_CORRUPT}: case fix: the command returned with no"
        " SystemExit; the map knows only a command that exits, as the binary does",
    ),
    (
        "a command call with a stdin",
        lambda t: _call(t, NO_CORRUPT)["inputs"].update(stdin="SELECT 1\n"),
        f"error: sqlfluff: {NO_CORRUPT}: case fix: a command call with a stdin",
    ),
    (
        "a get_config call whose CLI run gives another config",
        _other_verbose,
        f"error: sqlfluff: {DEFAULT_CONFIG}: case get_config: get_config call 1 of"
        " the CLI run gives another config than the call of the node: the keys"
        " ['configs:core:verbose'] are different",
    ),
    (
        "a get_config call whose CLI run gives a value of another type",
        _other_type,
        f"error: sqlfluff: {DEFAULT_CONFIG}: case get_config: get_config call 0 of"
        " the CLI run gives another config than the call of the node: the keys"
        " ['configs:core:nocolor'] are different",
    ),
    (
        "a get_config call whose CLI run gives another structure of the keys",
        _other_structure,
        f"error: sqlfluff: {DEFAULT_CONFIG}: case get_config: get_config call 0 of"
        " the CLI run gives another config than the call of the node: the keys"
        " [] are different",
    ),
    (
        "a get_config call whose CLI run has another argv",
        _config_proof(DEFAULT_CONFIG, argv=["lint", "-"]),
        f"error: sqlfluff: {DEFAULT_CONFIG}: case get_config: the trace ran"
        f" ['lint', '-'] with the stdin '', not the case {_DEFAULT_ARGV} of the map"
        " with an empty stdin",
    ),
    (
        "a get_config call whose CLI run has no get_config call",
        _config_proof(DEFAULT_CONFIG, configs=[]),
        f"error: sqlfluff: {DEFAULT_CONFIG}: case get_config: the CLI run of the"
        " get_config call has no get_config call",
    ),
    (
        "a get_config call whose CLI run raised",
        _config_proof(DEFAULT_CONFIG, exception="KeyError: 'x'"),
        f"error: sqlfluff: {DEFAULT_CONFIG}: case get_config: the CLI run of the"
        " get_config call raised KeyError: 'x'",
    ),
    (
        "a get_config call whose CLI run has another stdin",
        _config_proof(DEFAULT_CONFIG, stdin="SELECT 1\n"),
        f"error: sqlfluff: {DEFAULT_CONFIG}: case get_config: the trace ran"
        f" {_DEFAULT_ARGV} with the stdin 'SELECT 1\\n', not the case"
        f" {_DEFAULT_ARGV} of the map with an empty stdin",
    ),
    (
        "a get_config call whose CLI run did not run",
        _config_proof(DEFAULT_CONFIG, error="OSError: x"),
        f"error: sqlfluff: {DEFAULT_CONFIG}: case get_config: the CLI run of the"
        " get_config call: OSError: x",
    ),
    (
        "a get_config call whose config the trace could not read",
        lambda t: _call(t, DEFAULT_CONFIG).pop("outputs")
        and _call(t, DEFAULT_CONFIG).update(outputs_error="TypeError: x"),
        f"error: sqlfluff: {DEFAULT_CONFIG}: case get_config: the trace could not"
        " read the config of the call: TypeError: x",
    ),
    (
        "a get_config call with a flag value that is not a bool",
        lambda t: _call(t, DEFAULT_CONFIG)["inputs"]["kwargs"].update(nocolor=[1]),
        f"error: sqlfluff: {DEFAULT_CONFIG}: case get_config: the get_config"
        " argument nocolor=[1]: no lint option of the map gives it",
    ),
    (
        "a get_config call with no CLI run",
        lambda t: _call(t, DEFAULT_CONFIG).pop("cli")
        and _call(t, DEFAULT_CONFIG)["inputs"].update(no_cli_input="a reason"),
        f"error: sqlfluff: {DEFAULT_CONFIG}: case get_config: the get_config call:"
        " a reason",
    ),
    (
        "a get_config call that raised",
        lambda t: _call(t, DEFAULT_CONFIG).update(raised="SystemExit: 2"),
        f"error: sqlfluff: {DEFAULT_CONFIG}: case get_config: the get_config call"
        " raised SystemExit: 2; the map knows only a call that returns",
    ),
    (
        "a get_config argument that no option gives",
        lambda t: _call(t, DEFAULT_CONFIG)["inputs"]["kwargs"].update(encoding="x"),
        f"error: sqlfluff: {DEFAULT_CONFIG}: case get_config: the get_config"
        " argument encoding='x': no lint option of the map gives it",
    ),
    (
        "a python-internal node with a command call",
        lambda t: _node(t, INTERNAL)["calls"].append(_call(t, NO_CORRUPT)),
        f"error: sqlfluff: {INTERNAL}: class python-internal, but the trace has 1"
        " command calls",
    ),
    (
        "a python-internal node with a get_config call",
        lambda t: _node(t, INTERNAL)["calls"].append(_call(t, DEFAULT_CONFIG)),
        f"error: sqlfluff: {INTERNAL}: class python-internal, but the trace has 1"
        " config calls",
    ),
]


# T21 (trace oracle and case runner, extension 6): a call in the sqlfluff root
# with a temporary folder, and a CLI call with the worker processes of the
# sqlfluff runner (the recorded traces of the 2 proof nodes).
UNMAPPED += [
    (
        "more worker processes than the pool of the call has",
        lambda t: _call(t, PROCESSES)["processes"].extend(
            [{"kind": "worker", "rust": False}] * 2
        ),
        f"error: sqlfluff: {PROCESSES}: case processes: the CLI call starts 4"
        " worker processes, but the pools of the sqlfluff runner in the call have 2"
        " processes",
    ),
    (
        "worker processes and no pool of the sqlfluff runner",
        lambda t: _call(t, PROCESSES).pop("pools"),
        f"error: sqlfluff: {PROCESSES}: case processes: the CLI call starts 2"
        " worker processes, but the pools of the sqlfluff runner in the call have 0"
        " processes",
    ),
    (
        "a process of the call that is not a pool worker",
        lambda t: _call(t, PROCESSES)["processes"].append(
            {"kind": "other", "rust": False}
        ),
        f"error: sqlfluff: {PROCESSES}: case processes: the CLI call starts 1"
        " Python processes that are not worker processes of a pool of the sqlfluff"
        " runner",
    ),
    (
        "a second resource tracker",
        lambda t: _call(t, PROCESSES)["processes"].append(
            {"kind": "tracker", "rust": False}
        ),
        f"error: sqlfluff: {PROCESSES}: case processes: the CLI call starts 2"
        " resource trackers, not 1",
    ),
    (
        "a worker process with the Rust settings",
        lambda t: _call(t, PROCESSES)["processes"][0].update(rust=True),
        f"error: sqlfluff: {PROCESSES}: a worker process of a CLI call has the"
        " Rust settings True, not False; the trace is not of the tool sqlfluff",
    ),
    (
        "a Python process of the node outside the CLI call",
        lambda t: _node(t, PROCESSES)["processes"].append("new Python process"),
        f"error: sqlfluff: {PROCESSES}: starts a process: new Python process",
    ),
    (
        "a sqlfluff config above the folder of a call in the root",
        lambda t: _call(t, SERIALIZE)["inputs"]["tmp"].update(
            outer_config={"core": {"dialect": "ansi"}}
        ),
        f"error: sqlfluff: {SERIALIZE}: case lint: a folder above the temporary"
        " folder has a sqlfluff config {'core': {'dialect': 'ansi'}}",
    ),
    (
        "a call with no path in the sqlfluff root",
        lambda t: _call(t, SERIALIZE)["inputs"]["tmp"].update(cwd_paths=[]),
        f"error: sqlfluff: {SERIALIZE}: case lint: input cwd: the case gives"
        " 'sqlfluff', the trace 'tmp'",
    ),
    (
        "an output file that is not UTF-8 text",
        lambda t: _call(t, SERIALIZE)["outputs"]["files"].update(
            {"outfile.json": {"base64": "//4="}}
        ),
        f"error: sqlfluff: {SERIALIZE}: check 2: the checks on the traced outputs"
        " give fail, pytest gives passed",
    ),
    (
        "no output file",
        lambda t: _call(t, SERIALIZE)["outputs"]["files"].clear(),
        f"error: sqlfluff: {SERIALIZE}: check 2: the checks on the traced outputs"
        " give fail, pytest gives passed",
    ),
]


def _in_the_folder(node):
    node.cases[0].cwd = "tmp"
    node.cases[0].tmp_folder = False


MAP_EXIT_MUTATIONS += [
    (
        "a case in the root with no folder",
        SERIALIZE,
        lambda n: setattr(n.cases[0], "tmp_folder", False),
        "case lint: input tmp_folder: the case gives False, the trace True",
    ),
    (
        "a case in the folder of a call with paths in the root",
        SERIALIZE,
        _in_the_folder,
        f"case lint: the arguments {_SERIALIZE_PATHS} are paths in the sqlfluff"
        " root; the case runs in the temporary folder",
    ),
    (
        "a changed output file of a call in the root",
        SERIALIZE,
        lambda n: n.cases[0].argv.__setitem__(-1, "{tmp}/other.json"),
        "case lint: input argv",
    ),
    (
        "a file in the folder that the call did not have",
        SERIALIZE,
        lambda n: n.cases[0].files.update({"a.sql": "SELECT 1\n"}),
        "case lint: input files",
    ),
    (
        "a changed matcher of the output file",
        SERIALIZE,
        _checks(["files", "outfile.json", "contains"], ['{"file": "x.sql", ']),
        "check 2: the checks on the traced outputs give fail",
    ),
    (
        "another content of the output file",
        SERIALIZE,
        _checks(["files", "outfile.json"], "[]"),
        "check 2: the checks on the traced outputs give fail",
    ),
    (
        "no check of the output file",
        SERIALIZE,
        lambda n: n.cases[0].checks.pop("files"),
        "check 2: the checks on the traced outputs give fail",
    ),
    (
        "a changed number of processes",
        PROCESSES,
        lambda n: n.cases[0].argv.__setitem__(5, "3"),
        "case processes: input argv",
    ),
]


@pytest.mark.parametrize(
    ("change", "error"), [m[1:] for m in UNMAPPED], ids=[m[0] for m in UNMAPPED]
)
def test_an_unmapped_call_makes_the_oracle_exit_1(
    tmp_path, monkeypatch, capsys, change, error
):
    assert _run_oracle(tmp_path, monkeypatch, trace=_trace(change)) == 1
    assert error in capsys.readouterr().err.splitlines()


# The not-reproduced record.


def test_a_record_is_refused_before_the_pointer_section():
    nodes = _set(DIRECTED, _uncite("L108"))
    # The 17 rows of the record (T9, convert the config tests: 6; T21, trace
    # oracle and case runner, extension 6: 11) and 1 more row.
    rows = [*oracle.load_not_reproduced().records]
    row = oracle.Record(DIRECTED, "L108", "a reason")
    result = check(nodes=nodes, records=oracle.NotReproduced([*rows, row], False))
    assert errors_with(result, "no pointer section to s7-tests-not-reproduced.md")
    assert errors_with(result, "no case may use a record before it")
    # With the pointer section (T4), the row covers the assert.
    result = check(nodes=nodes, records=oracle.NotReproduced([*rows, row], True))
    assert result["errors"] == []
    assert result["counts"]["not_reproduced"] == 18
    # Without the 17 rows of T9 and T21, their asserts have no citation and
    # no row.
    result = check(nodes=nodes, records=oracle.NotReproduced([row], True))
    assert len(errors_with(result, "no check cites it and no record has it")) == 17


@pytest.mark.parametrize(
    ("row", "error"),
    [
        (oracle.Record(DIRECTED, "L108", "x"), "a check cites it and a record has it"),
        (oracle.Record(DIRECTED, "L109", "x"), "a not-reproduced record of L109"),
        (oracle.Record(INTERNAL, "L1180", "x"), "not a converted node"),
    ],
)
def test_a_wrong_record_makes_the_oracle_fail(row, error):
    result = check(records=oracle.NotReproduced([row], True))
    assert errors_with(result, error), result["errors"]


def test_load_not_reproduced(tmp_path):
    harness = tmp_path / "not-reproduced.md"
    harness.write_text("# Checks\n")
    path = tmp_path / "s7-tests-not-reproduced.md"
    head = "# X\n\n## Records\n\n| Node | Assert | Reason |\n|---|---|---|\n"
    path.write_text(
        head + f"| `{DIRECTED}` | `L108` | The text. |\n\n## Other\n| x |\n"
    )
    out = oracle.load_not_reproduced(path, harness)
    assert out.records == [oracle.Record(DIRECTED, "L108", "The text.")]
    assert out.errors == [] and not out.pointer
    # A mention of the file name is not a pointer section.
    harness.write_text("# Checks\n\ns7-tests-not-reproduced.md\n")
    assert not oracle.load_not_reproduced(path, harness).pointer
    # A link in another section is not a pointer section.
    link = "See [x](../docs/decisions/s7-tests-not-reproduced.md).\n"
    harness.write_text("# Checks\n\n## Other\n\n" + link)
    assert not oracle.load_not_reproduced(path, harness).pointer
    harness.write_text(f"# Checks\n\n{oracle.POINTER_SECTION}\n\n{link}\n## Next\n")
    path.write_text(head + "| a | b | c |\n")
    out = oracle.load_not_reproduced(path, harness)
    assert out.pointer
    assert out.errors == [f"{path.name}: not a record row: | a | b | c |"]
    path.write_text("# X\n")
    assert oracle.load_not_reproduced(path, harness).errors == [
        f"{path.name}: no '## Records' section"
    ]
    # A load error is an error of the oracle.
    bad = oracle.NotReproduced([], False, ["bad row"])
    assert "bad row" in check(records=bad)["errors"]


# The assert finder.

SOURCE = """
import pytest
from sqlfluff.utils.testing.cli import invoke_assert_code
from sqlfluff.utils.testing.rules import assert_rule_fail_in_sql
from test.helpers import other_helper


def helper(x):
    assert x > 1
    return x


def test_a():
    assert helper(2)
    invoke_assert_code(ret_code=1, args=[], assert_stdout_contains="x")
    invoke_assert_code(0, [], None, None, "", "err")
    with pytest.raises(ValueError):
        int("x")


@pytest.mark.parametrize("p", [1, 2])
def test_param(p):
    invoke_assert_code(args=[])


class TestC:
    def test_m(self):
        pytest.fail("no")


def test_mock(m):
    m.assert_called_once()


def test_imported():
    assert_rule_fail_in_sql("x", "y")


def test_other():
    other_helper()


def test_star(a):
    invoke_assert_code(**a)
"""


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "test" / "a_test.py"
    path.parent.mkdir()
    path.write_text(SOURCE)
    return tmp_path


def _ids(root, node):
    return [a.id for a in asserts.find_asserts(root, f"test/a_test.py::{node}")]


def test_find_asserts(source):
    assert _ids(source, "test_a") == [
        "L9",
        "L14",
        "L15:assert_stdout_contains",
        "L15:ret_code",
        "L16:assert_stderr_contains",
        "L16:ret_code",
        "L17:raises",
    ]
    assert _ids(source, "test_param[1]") == ["L23:ret_code"]
    assert _ids(source, "TestC::test_m") == ["L28:fail"]


@pytest.mark.parametrize(
    ("node", "error"),
    [
        ("test_mock", "assert_called_once is an assert helper that the finder does"),
        ("test_imported", "assert_rule_fail_in_sql is an assert helper"),
        ("test_other", "other_helper comes from the test helper module test.helpers"),
        ("test_star", "invoke_assert_code with *args or **kwargs"),
        ("test_none", "no test function in a_test.py"),
        ("TestD::test_m", "no test function in a_test.py"),
    ],
)
def test_find_asserts_fails_closed(source, node, error):
    with pytest.raises(AssertSourceError, match=error.replace("*", r"\*")):
        asserts.find_asserts(source, f"test/a_test.py::{node}")


# T17: the test helper assert_rule_raises_violations_in_file of
# sqlfluff.utils.testing.rules has one check (one id). Each other helper of
# that module, and a helper of that name from another module, is refused.
HELPER_SOURCE = """
from sqlfluff.utils.testing.rules import assert_rule_raises_violations_in_file
from sqlfluff.utils.testing.rules import load_test_cases


def test_file():
    assert_rule_raises_violations_in_file("LT01", "a.sql", [(1, 2)], None)


def test_keywords():
    assert_rule_raises_violations_in_file(
        rule="LT01", fpath="a.sql", violations=[], fluff_config=None
    )


def test_load():
    load_test_cases("x")
"""
OTHER_HELPER_SOURCE = """
from test.helpers import assert_rule_raises_violations_in_file


def test_file():
    assert_rule_raises_violations_in_file("LT01", "a.sql", [], None)
"""


def test_find_asserts_of_the_rule_test_helper(tmp_path):
    (tmp_path / "test").mkdir()
    (tmp_path / "test" / "a_test.py").write_text(HELPER_SOURCE)
    (tmp_path / "test" / "b_test.py").write_text(OTHER_HELPER_SOURCE)
    assert _ids(tmp_path, "test_file") == ["L7:violations"]
    assert _ids(tmp_path, "test_keywords") == ["L11:violations"]
    with pytest.raises(AssertSourceError, match="load_test_cases comes from the"):
        asserts.find_asserts(tmp_path, "test/a_test.py::test_load")
    with pytest.raises(AssertSourceError, match="is not the helper of sqlfluff"):
        asserts.find_asserts(tmp_path, "test/b_test.py::test_file")
    node = (
        "test/rules/std_test.py"
        "::test__rules__std_file[LT01-indentation_errors.sql-violations0]"
    )
    ids = [a.id for a in asserts.find_asserts(SQLFLUFF_ROOT, node)]
    assert ids == ["L80:violations"]
    ids = [a.id for a in asserts.find_asserts(SQLFLUFF_ROOT, REJECTED)]
    assert ids == ["L106:raises"]


def test_the_pilot_asserts():
    ids = [a.id for a in asserts.find_asserts(SQLFLUFF_ROOT, DIRECTED)]
    assert ids == ["L90:ret_code", "L104", "L105", "L108"]
    ids = [a.id for a in asserts.find_asserts(SQLFLUFF_ROOT, INTERNAL)]
    assert ids == ["L1180"]


# The trace step and the oracle with the oracle tools.


def _env(home: Path) -> dict[str, str]:
    env = {
        k: v for k, v in os.environ.items() if k not in {"PYTHONPATH", "VIRTUAL_ENV"}
    }
    env.update(HOME=str(home), XDG_CONFIG_HOME=str(home), PYTHONDONTWRITEBYTECODE="1")
    return env


@needs_oracles
def test_oracle_run_is_the_recorded_result(tmp_path):
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS / "oracle"),
            "--out",
            str(tmp_path / "oracle.json"),
            "--check",
            str(RESULTS / "oracle.json"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr[-3000:]
    assert f'"agree": {len(CASES.nodes)}' in proc.stdout


TREE_TEST = """
import multiprocessing
import os
import subprocess
import sys

import sqlfluff


def test_lint():
    assert sqlfluff.lint("SELECT 1\\n", rules=["CV02"]) == []


def test_lint_and_program():
    assert sqlfluff.lint("SELECT 1\\n", rules=["CV02"]) == []
    subprocess.run(["true"], check=True)


def test_python_child():
    subprocess.run([sys.executable, "-c", "pass"], check=True)


def read(_):
    return 1


def test_spawn_pool():
    with multiprocessing.get_context("spawn").Pool(1) as pool:
        assert pool.map(read, [1]) == [1]


def test_fork():
    pid = os.fork()
    if pid == 0:
        os._exit(0)
    os.waitpid(pid, 0)


def test_untraced_cli(monkeypatch):
    # T20 traces a command or get_config call of a node (Command.main,
    # get_config); in another traced call (here a Linter string call) each is
    # still an untraced call.
    from sqlfluff.cli.commands import version
    from sqlfluff.core import Linter

    render = Linter.render_string

    def render_and_run(self, *args, **kwargs):
        try:
            version.main([])
        except SystemExit:
            pass
        return render(self, *args, **kwargs)

    monkeypatch.setattr(Linter, "render_string", render_and_run)
    Linter(dialect="ansi").lint_string("SELECT 1\\n")


def test_untraced_api():
    from sqlfluff.api.simple import get_simple_config

    get_simple_config(dialect="ansi")


import pytest


@pytest.fixture
def broken_teardown():
    yield
    raise RuntimeError("teardown")


def test_teardown_error(broken_teardown):
    assert sqlfluff.lint("SELECT 2\\n", rules=["CV02"]) == []
"""
TREE_MODULE_CALL = """
import sqlfluff

RESULT = sqlfluff.lint("SELECT 1\\n")


def test_x():
    assert isinstance(RESULT, list)
"""


def _lint_node(node_id: str, line: int, sql: str = "SELECT 1\n") -> caseformat.Node:
    case = caseformat.Case(
        name="lint",
        run="api",
        function="lint",
        sql=sql,
        rules=["CV02"],
        checks={"violations": [{"count": 0}]},
    )
    return caseformat.Node(
        node_id, "rules", "x.yml", [case], {f"L{line}": ["lint:violations[0]"]}
    )


@needs_oracles
def test_trace_step_fails_closed(tmp_path):
    root = tmp_path / "root"
    (root / "test").mkdir(parents=True)
    (root / "test" / "tree_test.py").write_text(TREE_TEST)
    (root / "test" / "module_test.py").write_text(TREE_MODULE_CALL)
    name = "test/tree_test.py::"
    nodes = [
        name + n
        for n in (
            "test_lint",
            "test_lint_and_program",
            "test_python_child",
            "test_spawn_pool",
            "test_fork",
            "test_untraced_cli",
            "test_untraced_api",
        )
    ] + ["test/module_test.py::test_x"]
    teardown = name + "test_teardown_error"
    out = tmp_path / "trace.json"
    python = tools_dir() / "sqlfluff-oracle" / "bin" / "python"
    proc = subprocess.run(
        [
            str(python),
            str(SCRIPTS / "trace-nodes"),
            "--out",
            str(out),
            "--root",
            str(root),
        ]
        + nodes
        + [teardown],
        capture_output=True,
        text=True,
        env=_env(tmp_path),
        check=False,
    )
    assert proc.returncode == 0, proc.stderr[-3000:]
    trace = json.loads(out.read_text())
    traced = trace["nodes"]
    assert {n: traced[n]["outcome"] for n in nodes} == dict.fromkeys(nodes, "passed")

    # The call passes and the teardown fails: pytest gives an error, and the
    # oracle refuses the node.
    assert traced[teardown]["outcome"] == "error"
    line = next(
        i for i, text in enumerate(TREE_TEST.splitlines(), 1) if "SELECT 2" in text
    )
    bad = oracle.check_node(
        _lint_node(teardown, line, "SELECT 2\n"), traced[teardown], "pass", root, []
    )
    assert bad.errors == ["the pytest outcome is error"]
    assert oracle.check_internal(teardown, traced[teardown])["errors"]

    # The node with only a simple-API call agrees with its case.
    good = oracle.check_node(
        _lint_node(name + "test_lint", 11), traced[name + "test_lint"], "pass", root, []
    )
    assert good.errors == [] and good.trace == "pass"
    # An untraced subprocess: the same call and a program.
    bad = oracle.check_node(
        _lint_node(name + "test_lint_and_program", 15),
        traced[name + "test_lint_and_program"],
        "pass",
        root,
        [],
    )
    assert bad.errors == ["starts a process: program (subprocess.Popen)"]
    # A new Python process, a spawn pool, and a fork.
    child = traced[name + "test_python_child"]["processes"]
    assert child == ["program (subprocess.Popen)", "new Python process"]
    assert "new Python process" in traced[name + "test_spawn_pool"]["processes"]
    assert traced[name + "test_fork"]["processes"] == ["fork"]
    # Untraced calls of the CLI and of the simple API.
    assert traced[name + "test_untraced_cli"]["untraced"] == [
        "a sqlfluff CLI command (Command.main)",
        "the CLI config (get_config)",
    ]
    assert traced[name + "test_untraced_api"]["untraced"] == [
        "the simple-API config (get_simple_config)"
    ]
    # A python-internal node with a traced call.
    assert oracle.check_internal(name + "test_lint", traced[name + "test_lint"])[
        "errors"
    ] == ["class python-internal, but the trace has 1 api calls"]
    for node in ("test_python_child", "test_fork", "test_untraced_cli"):
        assert oracle.check_internal(name + node, traced[name + node])["errors"]
    # A call in the collection is outside the nodes.
    assert len(trace["outside"]["calls"]) == 1
    errors = oracle.trace_errors(trace, "sqlfluff", nodes)
    assert any("1 calls outside the nodes" in e for e in errors), errors


# T16: the trace step and the oracle on the new maps, with the oracle tools.

TREE_MAPS = """
import os
import tempfile

import sqlfluff
from click.testing import CliRunner
from sqlfluff.cli.commands import lint
from sqlfluff.core import FluffConfig, Linter

SQL = "SELECT a  FROM b\\n"
FIXED = "SELECT a FROM b\\n"


def config():
    return FluffConfig(
        configs={"indentation": {"tab_space_size": 2}},
        overrides={"dialect": "ansi", "rules": "LT01"},
    )


def write(folder, name, text):
    with open(os.path.join(folder, name), "w") as f:
        f.write(text)


def test_string_lint():
    result = Linter(config=config()).lint_string(SQL)
    assert [v.rule_code() for v in result.violations] == ["LT01"]


def test_string_fix():
    cfg = FluffConfig.from_kwargs(dialect="ansi", rules=["LT01"])
    cfg.set_value(["rules", "layout.long_lines", "ignore_comment_lines"], True)
    result = Linter(config=cfg).lint_string(SQL, fix=True)
    assert len(result.violations) == 1
    assert result.fix_string()[0] == FIXED


def test_api_lint():
    assert len(sqlfluff.lint(SQL, config=config(), rules=["CV02"])) == 1


def test_api_fix():
    assert sqlfluff.fix(SQL, config=config()) == FIXED


def test_path_overrides():
    cfg = FluffConfig(overrides={"dialect": "ansi", "rules": "LT01"})
    assert len(Linter(config=cfg).lint_path("test/a.sql").check_tuples()) == 1


def test_tmp_file():
    folder = tempfile.mkdtemp()
    write(folder, "a.sql", SQL)
    args = ["--dialect=ansi", "--rules", "LT01", os.path.join(folder, "a.sql")]
    assert CliRunner().invoke(lint, args).exit_code == 1


def test_tmp_path_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    write(tmp_path, ".sqlfluff", "[sqlfluff]\\ndialect = ansi\\n")
    write(tmp_path, "a.sql", SQL)
    assert CliRunner().invoke(lint, ["--rules", "LT01", "a.sql"]).exit_code == 1


def test_tmp_config():
    folder = tempfile.mkdtemp()
    write(folder, ".sqlfluff", "[sqlfluff]\\ndialect = ansi\\n")
    write(folder, "a.sql", SQL)
    args = ["--rules", "LT01", os.path.join(folder, "a.sql")]
    assert CliRunner().invoke(lint, args).exit_code == 1


def test_set_core():
    cfg = FluffConfig(overrides={"dialect": "ansi"})
    cfg.set_value(["core", "rules"], "LT01")
    assert Linter(config=cfg).lint_string(SQL).violations


def test_unknown_key():
    cfg = config()
    cfg._configs["core"]["not_a_key"] = 1
    assert Linter(config=cfg).lint_string(SQL).violations


def test_not_a_scalar():
    cfg = config()
    cfg._configs["core"]["sql_file_exts"] = [".sql"]
    assert Linter(config=cfg).lint_string(SQL).violations


def test_changed_after_linter():
    cfg = config()
    linter = Linter(config=cfg)
    cfg.set_value(["indentation", "tab_space_size"], 8)
    assert linter.lint_string(SQL).violations


def test_parse_string():
    assert Linter(config=config()).parse_string(SQL).tree
"""
TREE_SQL = "SELECT a  FROM b\n"
TREE_FIXED = "SELECT a FROM b\n"
TREE_CONFIG = (
    "[sqlfluff]\ndialect = ansi\nrules = LT01\n\n"
    "[sqlfluff:indentation]\ntab_space_size = 2\n"
)


def _cli_case(name, argv, exit_code, **inputs):
    checks = {"exit_code": exit_code, **inputs.pop("checks", {})}
    return caseformat.Case(name=name, run="cli", argv=argv, checks=checks, **inputs)


def _tree_node(root, node_id, cases):
    """A node that cites each assert of its source test with a check of its
    first case (check 4)."""
    ids = [a.id for a in asserts.find_asserts(root, node_id)]
    cite = {aid: [f"{cases[0].name}:exit_code"] for aid in ids}
    return caseformat.Node(node_id, "rules", "x.yml", cases, cite)


def _stdin_case(name, argv, exit_code, config, **checks):
    return _cli_case(
        name,
        argv,
        exit_code,
        stdin=TREE_SQL,
        cwd="tmp",
        files={".sqlfluff": config},
        checks=checks,
    )


@needs_oracles
def test_trace_step_maps_the_calls_of_t16(tmp_path):
    root = tmp_path / "root"
    (root / "test").mkdir(parents=True)
    (root / "test" / "maps_test.py").write_text(TREE_MAPS)
    (root / "test" / "a.sql").write_text(TREE_SQL)
    name = "test/maps_test.py::"
    names = [
        line[4:].split("(")[0]
        for line in TREE_MAPS.splitlines()
        if line.startswith("def test_")
    ]
    out = tmp_path / "trace.json"
    python = tools_dir() / "sqlfluff-oracle" / "bin" / "python"
    proc = subprocess.run(
        [str(python), str(SCRIPTS / "trace-nodes"), "--out", str(out)]
        + ["--root", str(root)]
        + [name + n for n in names],
        capture_output=True,
        text=True,
        env=_env(tmp_path),
        check=False,
    )
    assert proc.returncode == 0, proc.stderr[-3000:]
    trace = json.loads(out.read_text())
    traced = trace["nodes"]
    assert {n: traced[name + n]["outcome"] for n in names} == dict.fromkeys(
        names, "passed"
    )
    assert oracle.trace_errors(trace, "sqlfluff", [name + n for n in names]) == []
    lint_stdin = ["lint", "-f", "json", "-"]
    one = {"violations": [{"select": {"code": "LT01"}, "count": 1}]}
    fix_config = (
        "[sqlfluff]\ndialect = ansi\nrules = LT01\n\n"
        "[sqlfluff:rules:layout.long_lines]\nignore_comment_lines = 1\n"
    )
    good = {
        # A Linter string call: lint on stdin with the .sqlfluff file.
        "test_string_lint": [_stdin_case("lint", lint_stdin, 1, TREE_CONFIG, **one)],
        # With fix: 2 cases. set_value(True) stores 1 (coerce_value), and
        # the file gives 1.
        "test_string_fix": [
            _stdin_case("lint", lint_stdin, 1, fix_config, **one),
            _stdin_case(
                "fix", ["fix", "-"], 0, fix_config, stdout={"equals": TREE_FIXED}
            ),
        ],
        # A simple-API call with a config: sqlfluff uses only the config.
        "test_api_lint": [_stdin_case("lint", lint_stdin, 1, TREE_CONFIG, **one)],
        "test_api_fix": [
            _stdin_case(
                "fix", ["fix", "-"], 0, TREE_CONFIG, stdout={"equals": TREE_FIXED}
            )
        ],
        # A Linter path call with a config from overrides: lint options.
        "test_path_overrides": [
            _cli_case(
                "lint",
                ["lint", "-f", "json", "--dialect", "ansi", "--rules", "LT01"]
                + ["test/a.sql"],
                1,
                checks=one,
            )
        ],
        # A temporary folder in an argument, and as the working folder.
        "test_tmp_file": [
            _cli_case(
                "lint",
                ["lint", "--dialect=ansi", "--rules", "LT01", "{tmp}/a.sql"],
                1,
                cwd="tmp",
                files={"a.sql": TREE_SQL},
            )
        ],
        "test_tmp_path_cwd": [
            _cli_case(
                "lint",
                ["lint", "--rules", "LT01", "a.sql"],
                1,
                cwd="tmp",
                files={".sqlfluff": "[sqlfluff]\ndialect = ansi\n", "a.sql": TREE_SQL},
            )
        ],
        # A config file in the temporary folder of a call in the sqlfluff
        # root (T18): the run of the call in the folder gives the same
        # outputs. test_trace_step_maps_the_calls_of_t18 has the refusal.
        "test_tmp_config": [
            _cli_case(
                "lint",
                ["lint", "--rules", "LT01", "{tmp}/a.sql"],
                1,
                cwd="tmp",
                files={".sqlfluff": "[sqlfluff]\ndialect = ansi\n", "a.sql": TREE_SQL},
            )
        ],
    }
    for test, cases in good.items():
        node = _tree_node(root, name + test, cases)
        result = oracle.check_node(node, traced[name + test], "pass", root, [])
        assert result.errors == [] and result.trace == "pass", (test, result.errors)
    data = traced[name + "test_path_overrides"]["calls"][0]["inputs"]["overrides"]
    assert data["values"] == {"dialect": "ansi", "rules": "LT01"}
    assert data["proof"] == []

    # Mutations: a changed config value and a changed stdin.
    node = _tree_node(root, name + "test_string_lint", good["test_string_lint"])
    node.cases[0].files[".sqlfluff"] = TREE_CONFIG.replace("= 2", "= 3")
    errors = oracle.check_node(
        node, traced[name + "test_string_lint"], "pass", root, []
    ).errors
    assert any("case lint: input files" in e for e in errors), errors
    node.cases[0].files[".sqlfluff"] = TREE_CONFIG
    node.cases[0].stdin = "SELECT 1\n"
    errors = oracle.check_node(
        node, traced[name + "test_string_lint"], "pass", root, []
    ).errors
    assert any("case lint: input stdin" in e for e in errors), errors

    # The calls that the maps do not know: each is an error with a message.
    refused = {
        "test_set_core": "the keys ['core:rule_allowlist'] are different",
        "test_unknown_key": (
            "the config of the Linter: core:not_a_key: the map knows only the"
            " keys of the default config"
        ),
        "test_not_a_scalar": "core:sql_file_exts: the value ['.sql'] is not a scalar",
        "test_changed_after_linter": "changed after the Linter was made",
        "test_parse_string": "an untraced Linter call: a Linter render",
    }
    for test, error in refused.items():
        node = _tree_node(root, name + test, [_cli_case("lint", ["lint"], 0)])
        errors = oracle.check_node(node, traced[name + test], "pass", root, []).errors
        assert any(error in e for e in errors), (test, errors)
    # parse_string is also a parse.
    assert traced[name + "test_parse_string"]["untraced_linter"] == [
        "a Linter render (Linter.render_string)",
        "a Linter parse (Linter.parse_rendered)",
    ]


# T17: the trace step and the oracle on the maps of T17, with the oracle
# tools: a Linter made with dialect, rules, and exclude_rules; the test helper
# assert_rule_raises_violations_in_file; and an error in pytest.raises that
# the CLI gives (an error call). Each call that the maps do not know is an
# error with a message.

TREE_T17 = """
import pytest
from sqlfluff.core import FluffConfig, Linter
from sqlfluff.core.rules import get_ruleset
from sqlfluff.utils.testing.rules import assert_rule_raises_violations_in_file

SQL = "SELECT a  FROM b\\n"
FIXED = "SELECT a FROM b\\n"


def test_kwargs_string():
    linter = Linter(dialect="ansi", rules=["LT01"])
    assert linter.lint_string(SQL, fix=True).fix_string()[0] == FIXED


def test_kwargs_path():
    linter = Linter(dialect="ansi", rules=["LT01"], exclude_rules=["LT02"])
    assert len(linter.lint_path("test/a.sql").check_tuples()) == 1


def test_helper():
    assert_rule_raises_violations_in_file(
        rule="LT01",
        fpath="test/a.sql",
        violations=[(1, 9)],
        fluff_config=FluffConfig(overrides={"dialect": "ansi", "rules": "LT01"}),
    )


def test_rulepack_error():
    config = FluffConfig(
        configs={"rules": {"allow_scalar": "blah"}}, overrides={"dialect": "ansi"}
    )
    with pytest.raises(ValueError):
        get_ruleset().get_rulepack(config)


def test_helper_fails():
    assert_rule_raises_violations_in_file(
        rule="LT01",
        fpath="test/a.sql",
        violations=[(1, 10)],
        fluff_config=FluffConfig(overrides={"dialect": "ansi", "rules": "LT01"}),
    )


def test_kwargs_other_argument():
    assert Linter(dialect="ansi", rules=["LT01"], user_rules=[]).lint_string(SQL)


def test_linter_error():
    with pytest.raises(KeyError):
        Linter(dialect="not_a_dialect")


def test_config_error():
    with pytest.raises(ValueError):
        FluffConfig(configs={"core": {"templater": "nope"}})


def test_rulepack_error_unknown_key():
    # T22 maps capitalisation_policy only in capitalisation.functions.
    config = FluffConfig(
        configs={"rules": {"capitalisation.types": {"capitalisation_policy": "x"}}},
        overrides={"dialect": "ansi"},
    )
    with pytest.raises(ValueError):
        get_ruleset().get_rulepack(config)


def test_no_cli_state_after_the_error_calls():
    # The trace runs the CLI for the error calls above; the test must not
    # see it (limit 5 of the design record).
    import logging

    import colorama.initialise

    logger = logging.getLogger("sqlfluff")
    assert logger.propagate and logger.handlers == []
    assert colorama.initialise.wrapped_stdout is None
    assert not colorama.initialise.atexit_done
"""
T17_CONFIG = "[sqlfluff]\ndialect = ansi\nrules = LT01\n"
T17_ERROR_CONFIG = (
    "[sqlfluff]\ndialect = ansi\n\n[sqlfluff:rules]\nallow_scalar = blah\n"
)
T17_LT01 = {
    "violations": [
        {"records": [{"code": "LT01", "start_line_no": 1, "start_line_pos": 9}]}
    ]
}
T17_PATH_ARGV = ["lint", "-f", "json", "--dialect", "ansi", "--rules", "LT01"]


def _t17_good() -> dict[str, list[caseformat.Case]]:
    return {
        # A Linter string call of a Linter with dialect and rules: the
        # config model of its config (FluffConfig(overrides=...)).
        "test_kwargs_string": [
            _stdin_case("lint", ["lint", "-f", "json", "-"], 1, T17_CONFIG, **T17_LT01),
            _stdin_case(
                "fix", ["fix", "-"], 0, T17_CONFIG, stdout={"equals": TREE_FIXED}
            ),
        ],
        # A Linter path call of such a Linter: the overrides as lint options.
        "test_kwargs_path": [
            _cli_case(
                "lint",
                [*T17_PATH_ARGV, "--exclude-rules", "LT02", "test/a.sql"],
                1,
                checks=T17_LT01,
            )
        ],
        # The test helper: the case of its one Linter path call.
        "test_helper": [
            _cli_case("lint", [*T17_PATH_ARGV, "test/a.sql"], 1, checks=T17_LT01)
        ],
        # An error of RuleSet.get_rulepack that the CLI gives.
        "test_rulepack_error": [
            _cli_case(
                "rejected",
                ["lint", "-"],
                2,
                cwd="tmp",
                files={".sqlfluff": T17_ERROR_CONFIG},
                checks={
                    "stderr": {
                        "contains": [
                            "User Error: Invalid option 'blah' for allow_scalar"
                        ]
                    }
                },
            )
        ],
    }


def _t17_trace(tmp_path) -> tuple[Path, str, dict]:
    root = tmp_path / "root"
    (root / "test").mkdir(parents=True)
    (root / "test" / "t17_test.py").write_text(TREE_T17)
    (root / "test" / "a.sql").write_text(TREE_SQL)
    name = "test/t17_test.py::"
    names = [
        line[4:].split("(")[0]
        for line in TREE_T17.splitlines()
        if line.startswith("def test_")
    ]
    out = tmp_path / "trace.json"
    python = tools_dir() / "sqlfluff-oracle" / "bin" / "python"
    proc = subprocess.run(
        [str(python), str(SCRIPTS / "trace-nodes"), "--out", str(out)]
        + ["--root", str(root)]
        + [name + n for n in names],
        capture_output=True,
        text=True,
        env=_env(tmp_path),
        check=False,
    )
    assert proc.returncode == 0, proc.stderr[-3000:]
    trace = json.loads(out.read_text())
    outcomes = {n: trace["nodes"][name + n]["outcome"] for n in names}
    want = dict.fromkeys(names, "passed")
    want["test_helper_fails"] = "failed"
    assert outcomes == want
    assert oracle.trace_errors(trace, "sqlfluff", [name + n for n in names]) == []
    return root, name, trace


@needs_oracles
def test_trace_step_maps_the_calls_of_t17(tmp_path):
    root, name, trace = _t17_trace(tmp_path)
    traced = trace["nodes"]
    good = _t17_good()
    for test, cases in good.items():
        node = _tree_node(root, name + test, cases)
        result = oracle.check_node(node, traced[name + test], "pass", root, [])
        assert result.errors == [] and result.trace == "pass", (test, result.errors)
    # The proof of each map in the trace.
    linter = traced[name + "test_kwargs_string"]["calls"][0]["inputs"]["linter"]
    assert linter["kwargs_config"]["values"] == {"dialect": "ansi", "rules": "LT01"}
    assert linter["kwargs_config"]["proof"] == []
    helper = traced[name + "test_helper"]["calls"]
    assert [c["kind"] for c in helper] == ["helper"]
    assert [c["kind"] for c in helper[0]["inner"]] == ["linter"]
    error = traced[name + "test_rulepack_error"]["calls"][0]
    assert error["kind"] == "error"
    assert error["cli"]["errors"] == [
        {"function": "RuleSet.get_rulepack", "error": error["error"]}
    ]
    assert error["error"].startswith("SQLFluffUserError: Invalid option 'blah'")
    # An error call that maps is not python-internal.
    errors = oracle.check_internal(
        name + "test_rulepack_error", traced[name + "test_rulepack_error"]
    )["errors"]
    assert errors == [
        f"class python-internal, but the error {error['error']!r} of"
        " RuleSet.get_rulepack maps to a CLI case"
    ]
    # The helper raised: its case passes on the traced output, pytest gives
    # failed (check 2).
    node = _tree_node(root, name + "test_helper_fails", good["test_helper"])
    errors = oracle.check_node(
        node, traced[name + "test_helper_fails"], "fail", root, []
    ).errors
    assert errors == [
        "check 2: the checks on the traced outputs give pass, pytest gives failed"
    ]

    # The calls that the maps do not know: each is an error with a message.
    refused = {
        "test_kwargs_other_argument": "case lint: Linter arguments ['user_rules']"
        " other than config, dialect, rules, and exclude_rules",
        "test_linter_error": "case lint: the CLI does not give the same error: the"
        " test gets \"KeyError: 'Unknown dialect'\" from Linter, the CLI run gets []",
        # T19 (trace oracle and case runner, extension 4) maps an error of
        # FluffConfig, but this one only if the CLI gives it first: the test
        # gets the dialect error, the CLI (require_dialect=False) gets the
        # templater error.
        "test_config_error": "case lint: the CLI does not give the same error: the"
        " test gets 'SQLFluffUserError: No dialect was specified. You must"
        " configure a dialect or specify one on the command line using --dialect"
        " after the command. Available dialects:' from FluffConfig, the CLI run"
        " gets [{'function': 'FluffConfig.from_root', 'error':"
        " \"SQLFluffUserError: Requested templater 'nope' which is not currently"
        ' available. Try one of raw, jinja, python, placeholder"}]',
        "test_rulepack_error_unknown_key": "the config model:"
        " rules:capitalisation.types:capitalisation_policy: the map knows only"
        " the keys of the default config",
    }
    for test, error in refused.items():
        node = _tree_node(root, name + test, [_cli_case("lint", ["lint"], 0)])
        errors = oracle.check_node(node, traced[name + test], "pass", root, []).errors
        assert any(error in e for e in errors), (test, errors)
    # The refusals of the helper map, on changed copies of the traced helper
    # call: an inner call that is not the call of the helper arguments
    # (method, path, or config), a call in another folder, and a helper that
    # raised before its inner call.
    helper_data = traced[name + "test_helper"]
    not_the_call = (
        "case lint: the inner Linter call is not the call of the helper"
        " assert_rule_raises_violations_in_file"
    )
    helper_refused = [
        (
            lambda c: c["inner"][0]["inputs"].update(method="lint_paths"),
            not_the_call,
        ),
        (
            lambda c: c["inner"][0]["inputs"].update(paths=["test/b.sql"]),
            not_the_call,
        ),
        (
            lambda c: c["inputs"]["args"].update(fluff_config={"method": "other"}),
            not_the_call,
        ),
        (
            lambda c: c["inputs"].update(cwd="/tmp/x"),
            "case lint: a test helper call in the folder /tmp/x",
        ),
        (
            lambda c: c.update(raised="AssertionError: x", inner=[]),
            "case lint: the test helper assert_rule_raises_violations_in_file"
            " raised AssertionError: x",
        ),
    ]
    for change, error in helper_refused:
        call = copy.deepcopy(helper_data["calls"][0])
        change(call)
        node = _tree_node(root, name + "test_helper", good["test_helper"])
        data = {**helper_data, "calls": [call]}
        errors = oracle.check_node(node, data, "pass", root, []).errors
        assert error in errors, (error, errors)
    # T19 gives the configs of a FluffConfig error to the CLI as a .sqlfluff
    # file (before T19: no CLI input).
    config_error = traced[name + "test_config_error"]["calls"][0]["inputs"]
    assert config_error["cli_input"] == {
        "files": {".sqlfluff": "[sqlfluff]\ntemplater = nope\n"}
    }
    # The CLI run of the Linter error gave exit code 2 with no Linter error.
    linter_error = traced[name + "test_linter_error"]["calls"][0]["cli"]
    assert linter_error["argv"] == ["lint", "--dialect", "not_a_dialect", "-"]
    assert linter_error["exit_code"] == 2 and linter_error["errors"] == []


def _run_tree_oracle(monkeypatch, tmp_path, root, trace, nodes, tool="sqlfluff") -> int:
    """Run scripts/s7-tests/oracle on a trace of the test tree, for one oracle
    tool (sqlfluff if the test gives no tool), with these case nodes (each one
    passes in the report)."""
    script = _oracle_script()
    cases = dataclasses.replace(CASES, nodes=nodes)
    monkeypatch.setattr(script.caseformat, "load", lambda: cases)
    # The rows of the recorded not-reproduced record are of the recorded
    # nodes, not of the nodes of the test tree: the tree has no row.
    no_rows = oracle.NotReproduced([], RECORDS.pointer)
    monkeypatch.setattr(script.oracle, "load_not_reproduced", lambda: no_rows)
    monkeypatch.setattr(script, "SQLFLUFF_ROOT", root)
    monkeypatch.setattr(script, "sqlfluff_ref", lambda _: caseformat.SQLFLUFF_COMMIT)
    ids = {n.id for n in nodes}
    trace = {**trace, "nodes": {k: v for k, v in trace["nodes"].items() if k in ids}}
    trace_path = tmp_path / "tree-trace.json"
    trace_path.write_text(json.dumps(trace), encoding="utf8")
    report = {
        "nodes": [{"id": n.id, "results": {tool: {"status": "pass"}}} for n in nodes],
        "excluded": [],
    }
    report_path = tmp_path / "tree-report.json"
    report_path.write_text(json.dumps(report), encoding="utf8")
    argv = ["--tool", tool, "--trace", f"{tool}={trace_path}"]
    argv += ["--report", str(report_path), "--out", str(tmp_path / "oracle.json")]
    return script.main(argv)


def _t17_files(case):
    case.files[".sqlfluff"] = case.files[".sqlfluff"].replace("LT01", "LT02")


# A changed input of each map of T17 gives exit code 1 with a message.
T17_EXIT_MUTATIONS = [
    ("Linter arguments", "test_kwargs_string", 0, _t17_files, "case lint: input files"),
    (
        "Linter arguments in a path call",
        "test_kwargs_path",
        0,
        lambda c: c.argv.remove("--exclude-rules"),
        "case lint: input argv",
    ),
    (
        "test helper",
        "test_helper",
        0,
        lambda c: c.argv.__setitem__(-1, "test/b.sql"),
        "case lint: input argv",
    ),
    (
        "error call",
        "test_rulepack_error",
        0,
        lambda c: setattr(c, "stdin", "SELECT 1\n"),
        "case rejected: input stdin",
    ),
]


@needs_oracles
def test_a_changed_input_of_each_t17_map_makes_the_oracle_exit_1(
    tmp_path, monkeypatch, capsys
):
    root, name, trace = _t17_trace(tmp_path)
    good = _t17_good()

    def nodes():
        return [_tree_node(root, name + t, copy.deepcopy(c)) for t, c in good.items()]

    assert _run_tree_oracle(monkeypatch, tmp_path, root, trace, nodes()) == 0
    out = capsys.readouterr()
    assert "error:" not in out.err
    assert f'"agree": {len(good)}' in out.out
    for _, test, index, change, error in T17_EXIT_MUTATIONS:
        changed = nodes()
        node = next(n for n in changed if n.id == name + test)
        change(node.cases[index])
        assert _run_tree_oracle(monkeypatch, tmp_path, root, trace, changed) == 1
        lines = capsys.readouterr().err.splitlines()
        assert f"error: sqlfluff: {name}{test}: {error}" in "\n".join(lines), lines


# T18 (convert the rule tests, part 3, the Jinja rule nodes): the trace step
# and the oracle on the extra keys of the config model (the Jinja context and
# delimiters, the keys of a layout type) and on a config file in the
# temporary folder of a CLI call in the sqlfluff root, with the oracle tools.
# Each call that the maps do not know is an error with a message.

TREE_T18 = """
import os
import tempfile

import sqlfluff
from click.testing import CliRunner
from sqlfluff.cli.commands import fix, lint
from sqlfluff.core import FluffConfig, Linter

SQL = "SELECT {{ x }}  FROM b\\n"
FIXED = "SELECT {{ x }} FROM b\\n"
ALIGN = "select\\n    {{ x }} as a,\\n    bbbbbbbb as b\\n"
ALIGNED = "select\\n    {{ x }}  as a,\\n    bbbbbbbb as b\\n"


def write(folder, name, text):
    with open(os.path.join(folder, name), "w") as f:
        f.write(text)


def layout(cfg):
    cfg._configs.setdefault("layout", {}).setdefault("type", {}).setdefault(
        "alias_expression", {}
    ).update(
        {
            "spacing_before": "align",
            "align_within": "select_clause",
            "align_scope": "bracketed",
        }
    )
    return cfg


def test_jinja_string():
    config = FluffConfig.from_string(
        "[sqlfluff]\\ndialect = ansi\\nrules = JJ01\\n"
        "[sqlfluff:templater:jinja]\\n"
        "variable_start_string = <%\\nvariable_end_string = %>\\n"
        "[sqlfluff:templater:jinja:context]\\nfoo = bar\\n"
    )
    result = Linter(config=config).lint_string("SELECT <%foo%>\\n")
    assert [v.rule_code() for v in result.violations] == ["JJ01"]


def test_layout_api_fix():
    cfg = layout(FluffConfig.from_kwargs(dialect="ansi", rules=["LT01"]))
    cfg._configs["templater"]["jinja"].setdefault("context", {})["x"] = "a"
    assert sqlfluff.fix(ALIGN, config=cfg) == ALIGNED


def test_tmp_config_root():
    folder = tempfile.mkdtemp()
    write(folder, ".sqlfluff", "[sqlfluff:templater:jinja:context]\\nx = a\\n")
    write(folder, "a.sql", SQL)
    path = os.path.join(folder, "a.sql")
    args = ["--dialect=ansi", "--rules", "LT01", path]
    assert CliRunner().invoke(lint, args).exit_code == 1
    assert CliRunner().invoke(fix, args).exit_code == 0
    with open(path) as f:
        assert f.read() == FIXED


def test_tmp_config_root_other_outputs():
    folder = tempfile.mkdtemp()
    write(folder, ".sqlfluff", "[sqlfluff]\\noutput_line_length = 30\\n")
    write(folder, "a.sql", SQL)
    args = ["--dialect=ansi", "--rules", "LT01", os.path.join(folder, "a.sql")]
    assert CliRunner().invoke(lint, args).exit_code == 1


PEP8 = (
    "[sqlfluff]\\noutput_line_length = 30\\n\\n"
    "[sqlfluff:templater:jinja:context]\\nx = a\\n"
)


def test_tmp_pep8_root_other_outputs():
    folder = tempfile.mkdtemp()
    write(folder, "pep8.ini", PEP8)
    write(folder, "a.sql", SQL)
    args = ["--dialect=ansi", "--rules", "LT01", os.path.join(folder, "a.sql")]
    assert CliRunner().invoke(lint, args).exit_code == 1


def test_function_in_context():
    cfg = FluffConfig.from_kwargs(dialect="ansi", rules=["LT01"])
    cfg._configs["templater"]["jinja"].setdefault("context", {})["x"] = lambda: "a"
    assert sqlfluff.lint(SQL, config=cfg)


def test_other_jinja_key():
    cfg = FluffConfig.from_kwargs(dialect="ansi", rules=["LT01"])
    cfg._configs["templater"]["jinja"]["not_a_key"] = "a"
    assert sqlfluff.lint(SQL, config=cfg)
"""
TREE_T18_SQL = "SELECT {{ x }}  FROM b\n"
TREE_T18_FIXED = "SELECT {{ x }} FROM b\n"
TREE_T18_PEP8 = (
    "[sqlfluff]\noutput_line_length = 30\n\n[sqlfluff:templater:jinja:context]\nx = a\n"
)
TREE_T18_ALIGN = "select\n    {{ x }} as a,\n    bbbbbbbb as b\n"
TREE_T18_ALIGNED = "select\n    {{ x }}  as a,\n    bbbbbbbb as b\n"
TREE_T18_LAYOUT = (
    "[sqlfluff]\ndialect = ansi\nrules = LT01\n\n"
    "[sqlfluff:layout:type:alias_expression]\nalign_scope = bracketed\n"
    "align_within = select_clause\nspacing_before = align\n\n"
    "[sqlfluff:templater:jinja:context]\nx = a\n"
)
TREE_T18_JINJA = (
    "[sqlfluff]\ndialect = ansi\nrules = JJ01\n\n"
    "[sqlfluff:templater:jinja]\nvariable_end_string = %>\n"
    "variable_start_string = <%\n\n"
    "[sqlfluff:templater:jinja:context]\nfoo = bar\n"
)


@needs_oracles
def test_trace_step_maps_the_calls_of_t18(tmp_path):
    root = tmp_path / "root"
    (root / "test").mkdir(parents=True)
    (root / "test" / "t18_test.py").write_text(TREE_T18)
    name = "test/t18_test.py::"
    names = [
        line[4:].split("(")[0]
        for line in TREE_T18.splitlines()
        if line.startswith("def test_")
    ]
    out = tmp_path / "trace.json"
    python = tools_dir() / "sqlfluff-oracle" / "bin" / "python"
    proc = subprocess.run(
        [str(python), str(SCRIPTS / "trace-nodes"), "--out", str(out)]
        + ["--root", str(root)]
        + [name + n for n in names],
        capture_output=True,
        text=True,
        env=_env(tmp_path),
        check=False,
    )
    assert proc.returncode == 0, proc.stderr[-3000:]
    trace = json.loads(out.read_text())
    traced = trace["nodes"]
    assert {n: traced[name + n]["outcome"] for n in names} == dict.fromkeys(
        names, "passed"
    )
    assert oracle.trace_errors(trace, "sqlfluff", [name + n for n in names]) == []
    folder_config = "[sqlfluff:templater:jinja:context]\nx = a\n"
    folder_files = {".sqlfluff": folder_config, "a.sql": TREE_T18_SQL}
    args = ["--dialect=ansi", "--rules", "LT01", "{tmp}/a.sql"]
    good = {
        # A Linter string call with the Jinja context and delimiters.
        "test_jinja_string": [
            _cli_case(
                "lint",
                ["lint", "-f", "json", "-"],
                1,
                stdin="SELECT <%foo%>\n",
                cwd="tmp",
                files={".sqlfluff": TREE_T18_JINJA},
                checks={"violations": [{"records": [{"code": "JJ01"}]}]},
            )
        ],
        # A simple-API fix with the keys of a layout type and a Jinja
        # context.
        "test_layout_api_fix": [
            _cli_case(
                "fix",
                ["fix", "-"],
                0,
                stdin=TREE_T18_ALIGN,
                cwd="tmp",
                files={".sqlfluff": TREE_T18_LAYOUT},
                checks={"stdout": {"equals": TREE_T18_ALIGNED}},
            )
        ],
        # 2 calls in the sqlfluff root with a .sqlfluff file in the folder.
        "test_tmp_config_root": [
            _cli_case("lint", ["lint", *args], 1, cwd="tmp", files=folder_files),
            _cli_case(
                "fix",
                ["fix", *args],
                0,
                cwd="tmp",
                files=folder_files,
                checks={"files": {"a.sql": TREE_T18_FIXED}},
            ),
        ],
    }
    for test, cases in good.items():
        node = _tree_node(root, name + test, cases)
        result = oracle.check_node(node, traced[name + test], "pass", root, [])
        assert result.errors == [] and result.trace == "pass", (test, result.errors)
    # The run in the folder: the same outputs as the call.
    for call in traced[name + "test_tmp_config_root"]["calls"]:
        outputs = dict(call["outputs"])
        proof = outputs.pop("cwd_outputs")
        assert proof == outputs, proof

    # Mutations: a changed Jinja context, layout key, and folder config.
    mutations = [
        ("test_jinja_string", 0, "foo = bar", "foo = baz"),
        ("test_layout_api_fix", 0, "bracketed", "select_clause"),
        ("test_tmp_config_root", 1, "x = a", "x = b"),
    ]
    for test, index, old, new in mutations:
        node = _tree_node(root, name + test, copy.deepcopy(good[test]))
        files = node.cases[index].files
        files[".sqlfluff"] = files[".sqlfluff"].replace(old, new)
        errors = oracle.check_node(node, traced[name + test], "pass", root, []).errors
        case = node.cases[index].name
        assert any(f"case {case}: input files" in e for e in errors), (test, errors)

    # The calls that the maps do not know: each is an error with a message.
    # output_line_length of the folder config changes the lint output only
    # when the folder is the working folder (the CLI reads it from there):
    # a case in the folder (cwd: tmp) is still an error.
    refused = {
        "test_tmp_config_root_other_outputs": (
            "the temporary folder has the config or ignore files ['.sqlfluff'];"
            " the run of the call in the folder gives other outputs: ['stdout']"
        ),
        "test_function_in_context": (
            "templater:jinja:context:x: the value {'<object>': 'builtins.function'}"
            " is not a scalar"
        ),
        "test_other_jinja_key": (
            "templater:jinja:not_a_key: the map knows only the keys of the default"
            " config and the extra keys"
        ),
    }
    for test, error in refused.items():
        case = _cli_case("lint", ["lint"], 0, cwd="tmp")
        node = _tree_node(root, name + test, [case])
        errors = oracle.check_node(node, traced[name + test], "pass", root, []).errors
        assert any(error in e for e in errors), (test, errors)
    # T21 (trace oracle and case runner, extension 6; goal: the trace oracle
    # maps and proves the other calls of the CLI nodes, and fails closed on
    # each other call): that call maps to a case in the sqlfluff root with
    # the folder (tmp_folder), which is the call as it ran.
    test = "test_tmp_config_root_other_outputs"
    case = _cli_case(
        "lint",
        ["lint", *args],
        1,
        tmp_folder=True,
        files={
            ".sqlfluff": "[sqlfluff]\noutput_line_length = 30\n",
            "a.sql": TREE_T18_SQL,
        },
    )
    node = _tree_node(root, name + test, [case])
    result = oracle.check_node(node, traced[name + test], "pass", root, [])
    assert result.errors == [] and result.trace == "pass", result.errors
    # The review finding B3 of T21: the pinned sqlfluff reads pep8.ini (the
    # config loader), so a pep8.ini file in the folder also needs the run of
    # the call in the folder. A case in the folder (cwd: tmp) is an error, and
    # the call maps to a case in the sqlfluff root with the folder.
    test = "test_tmp_pep8_root_other_outputs"
    pep8 = {"pep8.ini": TREE_T18_PEP8, "a.sql": TREE_T18_SQL}
    (call,) = traced[name + test]["calls"]
    assert "cwd_outputs" in call["outputs"]
    in_folder = _cli_case("lint", ["lint", *args], 1, cwd="tmp", files=pep8)
    node = _tree_node(root, name + test, [in_folder])
    errors = oracle.check_node(node, traced[name + test], "pass", root, []).errors
    error = (
        "the temporary folder has the config or ignore files ['pep8.ini'];"
        " the run of the call in the folder gives other outputs: ['stdout']"
    )
    assert any(error in e for e in errors), errors
    case = _cli_case("lint", ["lint", *args], 1, tmp_folder=True, files=pep8)
    node = _tree_node(root, name + test, [case])
    result = oracle.check_node(node, traced[name + test], "pass", root, [])
    assert result.errors == [] and result.trace == "pass", result.errors


def test_config_file_names_are_those_of_the_pinned_sqlfluff():
    # The review finding B3 of T21: the config files of the oracle and of
    # the trace are the files that the config loader of the pinned sqlfluff
    # reads in a folder, and the ignore file.
    loader = SQLFLUFF_ROOT / "src" / "sqlfluff" / "core" / "config" / "loader.py"
    tree = ast.parse(loader.read_text("utf8"))
    lists = [
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and [getattr(t, "id", None) for t in node.targets] == ["filename_options"]
    ]
    assert len(lists) == 1
    names = {ast.literal_eval(e) for e in lists[0].elts}
    assert names == {"setup.cfg", "tox.ini", "pep8.ini", ".sqlfluff", "pyproject.toml"}
    want = names | {".sqlfluffignore"}
    assert oracle.CONFIG_FILES == want
    script = ast.parse((SCRIPTS / "trace-nodes").read_text("utf8"))
    (traced,) = [
        node.value
        for node in script.body
        if isinstance(node, ast.Assign)
        and [getattr(t, "id", None) for t in node.targets] == ["CONFIG_FILES"]
    ]
    assert set(ast.literal_eval(traced)) == want
    # A call in the sqlfluff root with each of these files in its temporary
    # folder, and no run of the call in the folder, is no case in the folder.
    for config in sorted(want):
        call = {"outputs": {"exit_code": 0, "stdout": "", "stderr": ""}}
        tmp = {"cwd_paths": [], "files": {config: "", "a.sql": "SELECT 1\n"}}
        assert oracle._in_root(call, tmp) == (
            f"the temporary folder has the config or ignore files [{config!r}];"
            " the case runs in the folder, the call did not, and the trace has"
            " no run of the call in the folder"
        )


# T8 (Rust dispatch tests cp01, cp03, cp04: classification and conversion):
# the trace step and the oracle on an error of FluffConfig.from_string, on a
# mock or spy node (python-internal), and on a node that skips with no Rust
# parser, with the oracle tools. Each call that the maps do not know is an
# error with a message.

TREE_T8 = """
import os
from unittest import mock

import pytest
from sqlfluff.core import FluffConfig, Linter
from sqlfluff.core.errors import SQLFluffUserError

BAD = "[sqlfluff]\\ndialect=ansi\\nuse_rust_parser=False\\nuse_rust_rules=True\\n"
GOOD = "[sqlfluff]\\ndialect=ansi\\nrules=LT01\\n"


def test_string_error():
    with pytest.raises(SQLFluffUserError, match="use_rust_parser"):
        FluffConfig.from_string(BAD)


def test_string_error_overrides():
    with pytest.raises(SQLFluffUserError):
        FluffConfig.from_string(BAD, overrides={"dialect": "ansi"})


def test_spy():
    with mock.patch("os.getloadavg", wraps=os.getloadavg) as spy:
        Linter(config=FluffConfig.from_string(GOOD)).lint_string("SELECT 1\\n")
    assert not spy.called


def test_no_mock():
    assert Linter(config=FluffConfig.from_string(GOOD)).lint_string("SELECT 1\\n")


@pytest.mark.skipif(True, reason="Rust parser not available")
def test_rust_only():
    pass


@pytest.mark.skipif(True, reason="another reason")
def test_other_skip():
    pass
"""
T8_ERROR = (
    "SQLFluffUserError: use_rust_rules is enabled but use_rust_parser is"
    " disabled. Rust-native rules require the Rust parser (they read its parse"
    " arena), so this combination does nothing. Set use_rust_parser to 'auto' or"
    " 'True', or disable use_rust_rules."
)
T8_BAD = "[sqlfluff]\ndialect=ansi\nuse_rust_parser=False\nuse_rust_rules=True\n"


@needs_oracles
def test_trace_step_maps_the_calls_of_t8(tmp_path, monkeypatch, capsys):
    root = tmp_path / "root"
    (root / "test").mkdir(parents=True)
    (root / "test" / "t8_test.py").write_text(TREE_T8)
    name = "test/t8_test.py::"
    names = [
        line[4:].split("(")[0]
        for line in TREE_T8.splitlines()
        if line.startswith("def test_")
    ]
    out = tmp_path / "trace.json"
    python = tools_dir() / "sqlfluff-oracle" / "bin" / "python"
    proc = subprocess.run(
        [str(python), str(SCRIPTS / "trace-nodes"), "--out", str(out)]
        + ["--root", str(root)]
        + [name + n for n in names],
        capture_output=True,
        text=True,
        env=_env(tmp_path),
        check=False,
    )
    assert proc.returncode == 0, proc.stderr[-3000:]
    trace = json.loads(out.read_text())
    traced = trace["nodes"]
    assert oracle.trace_errors(trace, "sqlfluff", [name + n for n in names]) == []
    assert {n: traced[name + n]["outcome"] for n in names} == {
        "test_string_error": "passed",
        "test_string_error_overrides": "passed",
        "test_spy": "passed",
        "test_no_mock": "passed",
        "test_rust_only": "skipped",
        "test_other_skip": "skipped",
    }

    # The error of FluffConfig.from_string: the config string is the
    # .sqlfluff file, and the CLI loads it with FluffConfig.from_root.
    error = traced[name + "test_string_error"]["calls"][0]
    assert error["error"] == T8_ERROR
    assert error["inputs"]["function"] == "FluffConfig.from_string"
    assert error["cli"]["errors"] == [
        {"function": "FluffConfig.from_root", "error": T8_ERROR}
    ]
    case = _cli_case(
        "rejected",
        ["lint", "-"],
        2,
        cwd="tmp",
        stdin="",
        files={".sqlfluff": T8_BAD},
        checks={"stdout": {"contains": ["Error loading config: use_rust_rules"]}},
    )
    node = _tree_node(root, name + "test_string_error", [case])
    result = oracle.check_node(
        node, traced[name + "test_string_error"], "pass", root, []
    )
    assert result.errors == [] and result.trace == "pass", result.errors
    assert _run_tree_oracle(monkeypatch, tmp_path, root, trace, [node]) == 0
    assert '"agree": 1' in capsys.readouterr().out
    changed = copy.deepcopy(node)
    changed.cases[0].checks["stdout"]["contains"] = ["User Error"]
    assert _run_tree_oracle(monkeypatch, tmp_path, root, trace, [changed]) == 1
    assert "check 2" in capsys.readouterr().err
    # With overrides: T8 refused them. T19 (trace oracle and case runner,
    # extension 4) gives the overrides dialect, rules, and exclude_rules as
    # lint options (a CLI option is an override); the test tree of T19 has
    # the refusal of each other override.
    overrides = traced[name + "test_string_error_overrides"]
    assert overrides["calls"][0]["cli"]["argv"] == ["lint", "--dialect", "ansi", "-"]
    with_options = copy.deepcopy(case)
    with_options.argv = ["lint", "--dialect", "ansi", "-"]
    node = _tree_node(root, name + "test_string_error_overrides", [with_options])
    result = oracle.check_node(node, overrides, "pass", root, [])
    assert result.errors == [] and result.trace == "pass", result.errors
    node = _tree_node(root, name + "test_string_error_overrides", [case])
    errors = oracle.check_node(node, overrides, "pass", root, []).errors
    assert any("case rejected: input argv" in e for e in errors), errors

    # A spy node is python-internal: it has a Linter string call and a mock.
    spy = traced[name + "test_spy"]
    assert spy["mocks"] == ["os.getloadavg"]
    assert [c["kind"] for c in spy["calls"]] == ["linter_string"]
    assert oracle.check_internal(name + "test_spy", spy)["errors"] == []
    # A node with a Linter string call and no mock is not python-internal.
    errors = oracle.check_internal(name + "test_no_mock", traced[name + "test_no_mock"])
    assert errors["errors"] == [
        "class python-internal, but the trace has 1 linter_string calls and the"
        " node patches nothing with unittest.mock"
    ]
    # A node that skips with no Rust parser: only with the tool sqlfluff.
    rust_only = traced[name + "test_rust_only"]
    assert rust_only["skip_reason"] == oracle.RUST_ONLY_SKIP
    result = oracle.check_internal(name + "test_rust_only", rust_only, "sqlfluff")
    assert result["errors"] == [] and result["skip_reason"] == oracle.RUST_ONLY_SKIP
    result = oracle.check_internal(name + "test_rust_only", rust_only, "sqlfluff-rs")
    assert result["errors"] == [
        "the pytest outcome is skipped; the trace of a node that does not pass can"
        " be incomplete"
    ]
    other = traced[name + "test_other_skip"]
    assert other["skip_reason"] == "Skipped: another reason"
    errors = oracle.check_internal(name + "test_other_skip", other, "sqlfluff")[
        "errors"
    ]
    assert errors and errors[0].startswith("the pytest outcome is skipped")


# T22 (convert the rule tests, part 3; goal: each other rule node, not Rust
# dispatch, is a black-box case or is excluded with a class): the trace step
# and the oracle on a fifth test tree. A Linter.lint_string call with
# fix=True whose violations are not those of a lint run maps only to its fix
# case if the node reads only fix_string() of the result; the
# capitalisation_policy of the functions is an extra key of the config
# model. Each other call is an error with a message.

TREE_T22 = """
import pytest
from sqlfluff.core import FluffConfig, Linter
from sqlfluff.core.rules import get_ruleset

SQL = "select a, I as I from b\\n"
FIXED = "select a, i from b\\n"


def linter():
    return Linter(dialect="ansi", rules=["AL09", "CP02"])


def rulepack(section, **values):
    config = FluffConfig(
        configs={"rules": {section: values}}, overrides={"dialect": "ansi"}
    )
    with pytest.raises(ValueError):
        get_ruleset().get_rulepack(config)


def test_fix_only():
    result = linter().lint_string(SQL, fix=True)
    fixed, _ = result.fix_string()
    assert fixed == FIXED
    assert linter().lint_string(fixed).check_tuples() == []


def test_same_violations():
    linter = Linter(dialect="ansi", rules=["LT01"])
    result = linter.lint_string("SELECT a  FROM b\\n", fix=True)
    assert result.fix_string()[0] == "SELECT a FROM b\\n"


def test_functions_policy():
    rulepack("capitalisation.functions", capitalisation_policy="blah")


def test_reads_violations():
    result = linter().lint_string(SQL, fix=True)
    assert len(result.violations) == 2


def test_reads_check_tuples():
    result = linter().lint_string(SQL, fix=True)
    assert result.check_tuples() == [("AL09", 1, 11), ("CP02", 1, 11)]


def test_unpacks_the_result():
    path, *_ = linter().lint_string(SQL, fix=True)
    assert path == "<string input>"


def test_wrapped():
    result = linter().lint_string_wrapped(SQL, fix=True)
    assert result.paths[0].files[0].fix_string()[0] == FIXED


def test_types_policy():
    rulepack("capitalisation.types", capitalisation_policy="blah")


def test_functions_other_key():
    rulepack("capitalisation.functions", capitalisation_policy="blah", not_a_key="x")
"""
T22_SQL = "select a, I as I from b\n"
T22_FIXED = "select a, i from b\n"
T22_CONFIG = "[sqlfluff]\ndialect = ansi\nrules = AL09,CP02\n"
T22_ERROR_CONFIG = (
    "[sqlfluff]\ndialect = ansi\n\n"
    "[sqlfluff:rules:capitalisation.functions]\ncapitalisation_policy = blah\n"
)
T22_REFUSED = {
    "test_reads_violations": f"case fix: {FIX_RUN}, and the node reads"
    " ['violations'] of the result; the map allows only ['fix_string']",
    "test_reads_check_tuples": f"case fix: {FIX_RUN}, and the node reads"
    " ['check_tuples'] of the result; the map allows only ['fix_string']",
    "test_unpacks_the_result": f"case fix: {FIX_RUN}, and the node reads"
    " ['__iter__'] of the result; the map allows only ['fix_string']",
    "test_wrapped": f"case fix: {FIX_RUN}, and the trace watches the reads only"
    " of the result of Linter.lint_string, not of Linter.lint_string_wrapped",
    "test_types_policy": "the config model:"
    " rules:capitalisation.types:capitalisation_policy: the map knows only the"
    " keys of the default config and the extra keys",
    "test_functions_other_key": "the config model:"
    " rules:capitalisation.functions:not_a_key: the map knows only the keys of"
    " the default config and the extra keys",
}


def _t22_good() -> dict[str, list[caseformat.Case]]:
    def stdin_case(name, argv, exit_code, sql, config, **checks):
        return _cli_case(
            name,
            argv,
            exit_code,
            stdin=sql,
            cwd="tmp",
            files={".sqlfluff": config},
            checks=checks,
        )

    return {
        # The fix call maps only to its fix case; then the lint of the fixed
        # SQL.
        "test_fix_only": [
            stdin_case(
                "fix",
                ["fix", "-"],
                0,
                T22_SQL,
                T22_CONFIG,
                stdout={"equals": T22_FIXED},
            ),
            stdin_case(
                "lint_fixed",
                ["lint", "-f", "json", "-"],
                0,
                T22_FIXED,
                T22_CONFIG,
                violations=[{"records": []}],
            ),
        ],
        # The same violations: the lint case and the fix case, as before T22.
        "test_same_violations": [
            stdin_case("lint", ["lint", "-f", "json", "-"], 1, TREE_SQL, T17_CONFIG),
            stdin_case(
                "fix",
                ["fix", "-"],
                0,
                TREE_SQL,
                T17_CONFIG,
                stdout={"equals": TREE_FIXED},
            ),
        ],
        # The capitalisation_policy of the functions in an error call.
        "test_functions_policy": [
            _cli_case(
                "rejected",
                ["lint", "-"],
                2,
                cwd="tmp",
                stdin="",
                files={".sqlfluff": T22_ERROR_CONFIG},
                checks={
                    "stderr": {
                        "contains": [
                            "User Error: Invalid option 'blah' for"
                            " capitalisation_policy configuration."
                        ]
                    }
                },
            )
        ],
    }


def _t22_trace(tmp_path) -> tuple[Path, str, dict]:
    root = tmp_path / "root"
    (root / "test").mkdir(parents=True)
    (root / "test" / "t22_test.py").write_text(TREE_T22)
    name = "test/t22_test.py::"
    names = [
        line[4:].split("(")[0]
        for line in TREE_T22.splitlines()
        if line.startswith("def test_")
    ]
    out = tmp_path / "trace.json"
    python = tools_dir() / "sqlfluff-oracle" / "bin" / "python"
    proc = subprocess.run(
        [str(python), str(SCRIPTS / "trace-nodes"), "--out", str(out)]
        + ["--root", str(root)]
        + [name + n for n in names],
        capture_output=True,
        text=True,
        env=_env(tmp_path),
        check=False,
    )
    assert proc.returncode == 0, proc.stderr[-3000:]
    trace = json.loads(out.read_text())
    outcomes = {n: trace["nodes"][name + n]["outcome"] for n in names}
    assert outcomes == dict.fromkeys(names, "passed")
    assert oracle.trace_errors(trace, "sqlfluff", [name + n for n in names]) == []
    return root, name, trace


@needs_oracles
def test_trace_step_maps_the_calls_of_t22(tmp_path):
    root, name, trace = _t22_trace(tmp_path)
    traced = trace["nodes"]
    good = _t22_good()
    for test, cases in good.items():
        node = _tree_node(root, name + test, cases)
        result = oracle.check_node(node, traced[name + test], "pass", root, [])
        assert result.errors == [] and result.trace == "pass", (test, result.errors)
    # The reads of each watched result: only a fix run with other violations
    # than its lint run is watched.
    reads = {
        test: [c.get("reads") for c in data["calls"]]
        for test, data in ((t, traced[name + t]) for t in [*good, *T22_REFUSED])
    }
    assert reads == {
        "test_fix_only": [["fix_string"], None],
        "test_same_violations": [None],
        "test_functions_policy": [None],
        "test_reads_violations": [["violations"]],
        "test_reads_check_tuples": [["check_tuples"]],
        "test_unpacks_the_result": [["__iter__"]],
        "test_wrapped": [None],
        "test_types_policy": [None],
        "test_functions_other_key": [None],
    }
    fix = traced[name + "test_fix_only"]["calls"][0]["outputs"]
    assert fix["records"] != fix["lint"]["records"]
    error = traced[name + "test_functions_policy"]["calls"][0]
    assert error["cli"]["errors"] == [
        {"function": "RuleSet.get_rulepack", "error": error["error"]}
    ]
    # Each call that the maps do not know is an error with a message.
    for test, error in T22_REFUSED.items():
        node = _tree_node(root, name + test, [_cli_case("fix", ["fix", "-"], 0)])
        errors = oracle.check_node(node, traced[name + test], "pass", root, []).errors
        assert any(error in e for e in errors), (test, errors)


# A changed input of each map of T22 gives exit code 1 with a message.
T22_EXIT_MUTATIONS = [
    (
        "fix run with other violations",
        "test_fix_only",
        0,
        lambda c: setattr(c, "stdin", T22_FIXED),
        "case fix: input stdin",
    ),
    (
        "a lint case of a fix run with other violations",
        "test_fix_only",
        0,
        lambda c: setattr(c, "argv", ["lint", "-f", "json", "-"]),
        "case fix: input argv",
    ),
    (
        "capitalisation_policy of the functions",
        "test_functions_policy",
        0,
        lambda c: c.files.update(
            {".sqlfluff": T22_ERROR_CONFIG.replace("functions", "types")}
        ),
        "case rejected: input files",
    ),
]


@needs_oracles
def test_the_oracle_script_on_the_maps_of_t22(tmp_path, monkeypatch, capsys):
    root, name, trace = _t22_trace(tmp_path)
    good = _t22_good()

    def nodes():
        return [_tree_node(root, name + t, copy.deepcopy(c)) for t, c in good.items()]

    assert _run_tree_oracle(monkeypatch, tmp_path, root, trace, nodes()) == 0
    out = capsys.readouterr()
    assert "error:" not in out.err
    assert f'"agree": {len(good)}' in out.out
    for _, test, index, change, error in T22_EXIT_MUTATIONS:
        changed = nodes()
        node = next(n for n in changed if n.id == name + test)
        change(node.cases[index])
        assert _run_tree_oracle(monkeypatch, tmp_path, root, trace, changed) == 1
        lines = capsys.readouterr().err.splitlines()
        assert f"error: sqlfluff: {name}{test}: {error}" in "\n".join(lines), lines
    # An unmapped call: each refused node of the tree with a case.
    for test, error in T22_REFUSED.items():
        node = _tree_node(root, name + test, [_cli_case("fix", ["fix", "-"], 0)])
        assert _run_tree_oracle(monkeypatch, tmp_path, root, trace, [node]) == 1
        err = capsys.readouterr().err
        assert f"error: sqlfluff: {name}{test}: " in err and error in err, err


# T19 (trace oracle and case runner, extension 4; goal: the trace oracle maps
# and proves each config call of the config nodes that a CLI command shows,
# and fails closed on each other call): the trace step and the oracle on a
# sixth test tree, with the oracle tools. An error of a FluffConfig
# construction maps to "lint [options] -" in a folder with the .sqlfluff file
# of its inputs, if the CLI run gives the same error first; a simple-API
# parse with a config maps to "parse -f json -", if the parse tree of the CLI
# run is the tree of the call. Each other config call is an error with a
# message.

TREE_T19 = """
import pytest
import sqlfluff
from sqlfluff.core import FluffConfig
from sqlfluff.core.errors import SQLFluffUserError

OUTDATED = {
    "core": {"dialect": "ansi"},
    "rules": {"L003": {"lint_templated_tokens": True}},
}
BAD_TEMPLATER = "[sqlfluff]\\ntemplater = nope\\n"
BAD_FILE = "[sqlfluff]\\ndialect = ansi\\ntemplater = nope\\n"
ANSI = {"dialect": "ansi"}
SQL = "SELECT a  FROM b\\n"


def test_configs_error():
    with pytest.raises(SQLFluffUserError):
        FluffConfig(configs=OUTDATED)


def test_overrides_error():
    with pytest.raises(SQLFluffUserError):
        FluffConfig(configs={"core": ANSI}, overrides={"templater": "nope"})


def test_kwargs_error():
    with pytest.raises(SQLFluffUserError):
        FluffConfig.from_kwargs(rules=["LT01", "LT02"])


def test_string_overrides_error():
    with pytest.raises(SQLFluffUserError):
        FluffConfig.from_string(BAD_TEMPLATER, overrides={"dialect": "ansi"})


def test_parse_config():
    config = FluffConfig(overrides={"dialect": "ansi"})
    assert sqlfluff.parse(SQL, config=config)


def test_path_error(tmp_path):
    (tmp_path / ".sqlfluff").write_text(BAD_FILE)
    with pytest.raises(SQLFluffUserError):
        FluffConfig.from_path(str(tmp_path))


def test_root_error(tmp_path, monkeypatch):
    (tmp_path / ".sqlfluff").write_text(BAD_FILE)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SQLFluffUserError):
        FluffConfig.from_root()


def test_extra_config_path():
    with pytest.raises(SQLFluffUserError):
        FluffConfig(overrides={"templater": "nope"}, extra_config_path="x.cfg")


def test_list_value():
    with pytest.raises(SQLFluffUserError):
        core = {"dialect": "ansi", "templater": "nope", "ignore": ["parsing"]}
        FluffConfig(configs={"core": core})


def test_string_other_override():
    with pytest.raises(SQLFluffUserError):
        overrides = {"dialect": "ansi", "max_line_length": 10}
        FluffConfig.from_string(BAD_TEMPLATER, overrides=overrides)


def test_other_cli_error():
    with pytest.raises(KeyError):
        FluffConfig.from_kwargs(dialect="not_a_dialect")


def test_verify_outside():
    config = FluffConfig(require_dialect=False)
    with pytest.raises(SQLFluffUserError):
        config.verify_dialect_specified()


def test_parse_raises():
    with pytest.raises(sqlfluff.api.APIParsingError):
        sqlfluff.parse("SELECT (", config=FluffConfig(overrides=ANSI))


def test_parse_config_path():
    config = FluffConfig(overrides={"dialect": "ansi"})
    assert sqlfluff.parse(SQL, config=config, config_path="x.cfg")


def test_parse_unknown_key():
    config = FluffConfig(configs={"core": {"dialect": "ansi", "not_a_key": 1}})
    assert sqlfluff.parse(SQL, config=config)


def test_returned_config():
    config = FluffConfig.from_string("[sqlfluff]\\ndialect = mysql\\n")
    assert config.get("dialect") == "mysql"
"""
T19_OUTDATED = (
    "[sqlfluff]\ndialect = ansi\n\n"
    "[sqlfluff:rules:L003]\nlint_templated_tokens = True\n"
)
T19_TEMPLATER = "Requested templater 'nope' which is not currently available."
T19_DIALECT = "User Error: No dialect was specified."
T19_PARSE_CONFIG = "[sqlfluff]\ndialect = ansi\n"
T19_FILES_ONLY = (
    "failed: the trace gives the CLI only the inputs of FluffConfig, from_kwargs,"
    " and from_string, not config files"
)
T19_REFUSED = {
    "test_path_error": "of FluffConfig.from_path; the oracle maps only an error of"
    f" {list(oracle.ERROR_FUNCTIONS)} (FluffConfig.from_path {T19_FILES_ONLY})",
    "test_root_error": "of FluffConfig.from_root; the oracle maps only an error of"
    f" {list(oracle.ERROR_FUNCTIONS)} (FluffConfig.from_root {T19_FILES_ONLY})",
    "test_extra_config_path": "of FluffConfig: the FluffConfig arguments"
    " ['extra_config_path']: the trace gives the CLI only configs and overrides",
    "test_list_value": "of FluffConfig: the config model: core:ignore: the value"
    " ['parsing'] is not a scalar",
    "test_string_other_override": "of FluffConfig.from_string:"
    " FluffConfig.from_string with the overrides ['max_line_length']: the lint"
    " options give only dialect, rules, and exclude_rules as texts",
    "test_other_cli_error": "the CLI does not give the same error: the test gets"
    " \"KeyError: 'Unknown dialect'\" from FluffConfig.from_kwargs, the CLI run"
    " gets []",
    "test_verify_outside": "of FluffConfig.verify_dialect_specified; the oracle maps"
    " only an error of",
    "test_parse_raises": "the simple-API parse with a config raised APIParsingError:",
    "test_parse_config_path": "simple-API argument config_path='x.cfg' with a"
    " config; the oracle maps only the default",
    "test_parse_unknown_key": "the config of the simple-API parse: core:not_a_key:"
    " the map knows only the keys of the default config and the extra keys",
    "test_returned_config": "cases with no traced call: ['x']",
}


def _t19_good() -> dict[str, list[caseformat.Case]]:
    def error_case(name, argv, stream, text, files=None):
        return _cli_case(
            name,
            argv,
            2,
            cwd="tmp",
            stdin="",
            files=files or {},
            checks={stream: {"contains": [text]}},
        )

    return {
        # The configs as the .sqlfluff file: the CLI message names that file.
        "test_configs_error": [
            error_case(
                "outdated",
                ["lint", "-"],
                "stdout",
                "Error loading config: Config file '{tmp}/.sqlfluff' set an"
                " outdated config value rules:L003:lint_templated_tokens.",
                {".sqlfluff": T19_OUTDATED},
            )
        ],
        # The overrides in [sqlfluff] over the configs.
        "test_overrides_error": [
            error_case(
                "templater",
                ["lint", "-"],
                "stdout",
                T19_TEMPLATER,
                {".sqlfluff": "[sqlfluff]\ndialect = ansi\ntemplater = nope\n"},
            )
        ],
        # The arguments of from_kwargs as lint options; the CLI checks the
        # dialect later.
        "test_kwargs_error": [
            error_case(
                "no_dialect",
                ["lint", "--rules", "LT01,LT02", "-"],
                "stderr",
                T19_DIALECT,
            )
        ],
        # The config string as the .sqlfluff file, its overrides as options.
        "test_string_overrides_error": [
            error_case(
                "templater",
                ["lint", "--dialect", "ansi", "-"],
                "stdout",
                T19_TEMPLATER,
                {".sqlfluff": "[sqlfluff]\ntemplater = nope\n"},
            )
        ],
        # A simple-API parse with a config.
        "test_parse_config": [
            _cli_case(
                "parse",
                ["parse", "-f", "json", "-"],
                0,
                cwd="tmp",
                stdin="SELECT a  FROM b\n",
                files={".sqlfluff": T19_PARSE_CONFIG},
                checks={"stdout": {"contains": ['"select_clause"']}},
            )
        ],
    }


def _t19_trace(tmp_path, tool="sqlfluff") -> tuple[Path, str, dict]:
    root = tmp_path / "root"
    (root / "test").mkdir(parents=True, exist_ok=True)
    (root / "test" / "t19_test.py").write_text(TREE_T19)
    name = "test/t19_test.py::"
    names = [
        line[4:].split("(")[0]
        for line in TREE_T19.splitlines()
        if line.startswith("def test_")
    ]
    out = tmp_path / f"trace-{tool}.json"
    python = tools_dir() / f"{tool}-oracle" / "bin" / "python"
    flags = ["--rust"] if tool == oracle.RUST_TOOL else []
    proc = subprocess.run(
        [str(python), str(SCRIPTS / "trace-nodes"), *flags, "--out", str(out)]
        + ["--root", str(root)]
        + [name + n for n in names],
        capture_output=True,
        text=True,
        env=_env(tmp_path),
        check=False,
    )
    assert proc.returncode == 0, proc.stderr[-3000:]
    trace = json.loads(out.read_text())
    outcomes = {n: trace["nodes"][name + n]["outcome"] for n in names}
    assert outcomes == dict.fromkeys(names, "passed")
    assert oracle.trace_errors(trace, tool, [name + n for n in names]) == []
    return root, name, trace


@needs_oracles
@pytest.mark.parametrize("tool", oracle.TOOLS)
def test_trace_step_maps_the_calls_of_t19(tmp_path, tool):
    root, name, trace = _t19_trace(tmp_path, tool)
    traced = trace["nodes"]
    for test, cases in _t19_good().items():
        node = _tree_node(root, name + test, cases)
        result = oracle.check_node(node, traced[name + test], "pass", root, [])
        assert result.errors == [] and result.trace == "pass", (test, result.errors)
    # The CLI runs of the proofs: the function of each first error.
    first = {
        test: traced[name + test]["calls"][0]["cli"]["errors"][:1]
        for test in [
            "test_configs_error",
            "test_overrides_error",
            "test_kwargs_error",
            "test_string_overrides_error",
        ]
    }
    assert {t: [e["function"] for e in errors] for t, errors in first.items()} == {
        "test_configs_error": ["FluffConfig.from_root"],
        "test_overrides_error": ["FluffConfig.from_root"],
        "test_kwargs_error": ["FluffConfig.verify_dialect_specified"],
        "test_string_overrides_error": ["FluffConfig.from_root"],
    }
    # The CLI message names the .sqlfluff file of the case; the test message
    # names the configs.
    configs = traced[name + "test_configs_error"]["calls"][0]
    assert "'<provided configs>'" in configs["error"]
    assert first["test_configs_error"][0]["error"] == configs["error"].replace(
        "<provided configs>", "{tmp}/.sqlfluff"
    )
    parse = traced[name + "test_parse_config"]["calls"][0]
    assert parse["cli"]["argv"] == ["parse", "-f", "json", "-"]
    assert json.loads(parse["cli"]["stdout"]) == [
        {"filepath": "stdin", "segments": parse["outputs"]}
    ]
    # Each config call that a CLI command does not show is an error with a
    # message.
    for test, error in T19_REFUSED.items():
        node = _tree_node(root, name + test, [_cli_case("x", ["lint", "-"], 2)])
        errors = oracle.check_node(node, traced[name + test], "pass", root, []).errors
        assert any(error in e for e in errors), (test, errors)


# A changed input of each map of T19 gives exit code 1 with a message, also a
# changed proof of the parse map.
T19_EXIT_MUTATIONS = [
    (
        "configs of FluffConfig",
        "test_configs_error",
        lambda c: c.files.update({".sqlfluff": T19_OUTDATED.replace("L003", "L004")}),
        "case outdated: input files",
    ),
    (
        "overrides of FluffConfig",
        "test_overrides_error",
        lambda c: c.argv.insert(1, "--dialect"),
        "case templater: input argv",
    ),
    (
        "arguments of FluffConfig.from_kwargs",
        "test_kwargs_error",
        lambda c: c.argv.__setitem__(2, "LT01"),
        "case no_dialect: input argv",
    ),
    (
        "overrides of FluffConfig.from_string",
        "test_string_overrides_error",
        lambda c: c.argv.__delitem__(slice(1, 3)),
        "case templater: input argv",
    ),
    (
        "SQL of a simple-API parse",
        "test_parse_config",
        lambda c: setattr(c, "stdin", "SELECT a FROM b\n"),
        "case parse: input stdin",
    ),
    (
        "config of a simple-API parse",
        "test_parse_config",
        lambda c: c.files.update({".sqlfluff": "[sqlfluff]\ndialect = mysql\n"}),
        "case parse: input files",
    ),
]


@needs_oracles
def test_the_oracle_script_on_the_maps_of_t19(tmp_path, monkeypatch, capsys):
    root, name, trace = _t19_trace(tmp_path)
    good = _t19_good()

    def nodes():
        return [_tree_node(root, name + t, copy.deepcopy(c)) for t, c in good.items()]

    assert _run_tree_oracle(monkeypatch, tmp_path, root, trace, nodes()) == 0
    out = capsys.readouterr()
    assert "error:" not in out.err
    assert f'"agree": {len(good)}' in out.out
    for _, test, change, error in T19_EXIT_MUTATIONS:
        changed = nodes()
        node = next(n for n in changed if n.id == name + test)
        change(node.cases[0])
        assert _run_tree_oracle(monkeypatch, tmp_path, root, trace, changed) == 1
        lines = capsys.readouterr().err.splitlines()
        assert f"error: sqlfluff: {name}{test}: {error}" in "\n".join(lines), lines
    # The parse tree of the CLI run must be the tree of the call.
    changed = copy.deepcopy(trace)
    changed["nodes"][name + "test_parse_config"]["calls"][0]["outputs"] = {"file": None}
    assert _run_tree_oracle(monkeypatch, tmp_path, root, changed, nodes()) == 1
    err = capsys.readouterr().err
    assert (
        f"error: sqlfluff: {name}test_parse_config: case parse: the parse tree of"
        " the CLI run is not the parse tree that the simple-API parse returned"
    ) in err, err
    # Each config call that a CLI command does not show.
    for test, error in T19_REFUSED.items():
        node = _tree_node(root, name + test, [_cli_case("x", ["lint", "-"], 2)])
        assert _run_tree_oracle(monkeypatch, tmp_path, root, trace, [node]) == 1
        err = capsys.readouterr().err
        assert f"error: sqlfluff: {name}{test}: " in err and error in err, err


# T20 (trace oracle and case runner, extension 5; goal: the trace oracle maps
# and proves the CLI calls of the CLI nodes that do not use CliRunner.invoke,
# and fails closed on each other call): the trace step and the oracle on a
# seventh test tree, with the oracle tools. A command call (Command.main)
# maps to the CLI case of its argv, with its exit code and the files of its
# temporary folder; a get_config call maps to "lint [options] -" if each
# get_config call of the CLI run gives the same config. Each other command or
# get_config call is an error with a message.

TREE_T20 = """
import os
import shutil
import sys
import tempfile
from pathlib import Path
from unittest import mock

import pytest
from sqlfluff.cli.commands import cli, fix, get_config, lint, version

SQL = "SELECT a from b\\n"


def test_command_tmp(tmpdir):
    (Path(str(tmpdir)) / "a.sql").write_text(SQL)
    with tmpdir.as_cwd():
        with pytest.raises(SystemExit) as e:
            fix(["--dialect", "ansi", "--fixed-suffix", "_x", "--rules", "CP01"])
    assert e.value.code == 0


def test_command_root():
    with pytest.raises(SystemExit) as e:
        version([])
    assert e.value.code == 0


def test_command_group():
    with pytest.raises(SystemExit) as e:
        cli(["lint", "--dialect", "ansi", "a.sql"])
    assert e.value.code == 1


def test_config():
    config = get_config(None, True, nocolor=False, require_dialect=False)
    assert config.get("color") is True


def test_config_options():
    config = get_config(
        "x.cfg",
        False,
        nocolor=True,
        verbose=2,
        dialect="ansi",
        rules="LT01",
        exclude_rules="LT02",
        templater="raw",
        require_dialect=False,
    )
    assert config.get("max_line_length") == 50


def test_command_prog_name():
    with pytest.raises(SystemExit):
        version.main([], prog_name="x")


def test_command_not_standalone():
    version.main([], standalone_mode=False)


def test_command_stdin():
    with pytest.raises(BaseException):
        lint(["--dialect", "ansi", "-"])


def test_command_no_color(monkeypatch):
    monkeypatch.setenv("NO_COLOR", "1")
    with pytest.raises(SystemExit):
        version([])


def test_command_mock():
    with mock.patch("sqlfluff.cli.commands.apply_recursion_limit"):
        with pytest.raises(SystemExit):
            version([])


def test_command_two_folders(tmp_path):
    other = tempfile.mkdtemp()
    try:
        with pytest.raises(SystemExit):
            lint(["--dialect", "ansi", str(tmp_path), other])
    finally:
        shutil.rmtree(other)


def test_command_root_and_tmp(tmp_path):
    (tmp_path / "b.sql").write_text(SQL)
    with pytest.raises(SystemExit):
        lint(["--dialect", "ansi", "a.sql", str(tmp_path / "b.sql")])


def test_config_raises():
    with pytest.raises(SystemExit):
        get_config(None, False, nocolor=None, dialect="nope", require_dialect=False)


def test_config_require_dialect():
    get_config(None, False, nocolor=None, dialect="ansi")


def test_config_other_argument():
    get_config(None, False, nocolor=None, encoding="utf-8", require_dialect=False)


def test_config_tmp(tmp_path):
    (tmp_path / "x.cfg").write_text("[sqlfluff]\\n")
    get_config(str(tmp_path / "x.cfg"), False, nocolor=None, require_dialect=False)


def test_config_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    get_config(None, False, nocolor=None, require_dialect=False)


def test_command_no_args(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["sqlfluff"])
    with pytest.raises(SystemExit):
        version.main()


def test_command_args_text():
    with pytest.raises(SystemExit):
        version.main("x")


def test_command_complete_var():
    with pytest.raises(SystemExit):
        version.main([], complete_var="_S7_COMPLETE")


def test_command_windows_expand_args():
    with pytest.raises(SystemExit):
        version.main([], windows_expand_args=False)


def test_command_extra():
    with pytest.raises(SystemExit):
        version.main([], max_content_width=80)


def test_command_root_config(tmp_path):
    (tmp_path / ".sqlfluff").write_text("[sqlfluff]\\ndialect = ansi\\n")
    (tmp_path / "b.sql").write_text(SQL)
    with pytest.raises(SystemExit):
        lint([str(tmp_path / "b.sql")])


def test_config_ignore_none():
    get_config(None, None, nocolor=None, require_dialect=False)


def test_config_path_object():
    get_config(Path("x.cfg"), False, nocolor=None, require_dialect=False)


def test_config_flag_number():
    get_config(None, False, nocolor=1, require_dialect=False)


def test_config_verbose_zero():
    get_config(None, False, nocolor=None, verbose=0, require_dialect=False)


def test_config_rules_list():
    get_config(None, False, nocolor=None, rules=["LT01"], require_dialect=False)
"""
T20_SQL = "SELECT a from b\n"
T20_X_CFG = "[sqlfluff]\nmax_line_length = 50\n"
T20_REFUSED = {
    "test_command_prog_name": "Command.main prog_name='x'",
    "test_command_not_standalone": "Command.main standalone_mode=False",
    "test_command_stdin": "the argument '-': the command reads the stdin of the node",
    "test_command_no_color": "the environment variable NO_COLOR='1': the case"
    " runner does not give it",
    "test_command_mock": "the node patches"
    " ['sqlfluff.cli.commands.apply_recursion_limit'] with unittest.mock: the case"
    " runs with no patch",
    "test_command_two_folders": "2 temporary folders",
    "test_command_root_and_tmp": "the arguments ['a.sql'] are paths in the"
    " sqlfluff root; the case runs in the temporary folder",
    "test_config_raises": "the get_config call raised SystemExit: 2; the map knows"
    " only a call that returns",
    "test_config_require_dialect": "get_config with require_dialect=True: each CLI"
    " command loads its config with require_dialect=False",
    "test_config_other_argument": "the get_config argument encoding='utf-8': no"
    " lint option of the map gives it",
    "test_config_tmp": "get_config extra_config_path='{tmp}/x.cfg'",
    "test_config_cwd": "a get_config call in the folder ",
    "test_command_no_args": "Command.main with no args: the command reads sys.argv",
    "test_command_args_text": "Command.main args of type str",
    "test_command_complete_var": "Command.main complete_var='_S7_COMPLETE'",
    "test_command_windows_expand_args": "Command.main windows_expand_args=False",
    "test_command_extra": "Command.main arguments ['max_content_width']",
    "test_command_root_config": "the temporary folder has the config or ignore"
    " files ['.sqlfluff']; the case runs in the folder, the call did not, and the"
    " trace has no run of the call in the folder",
    "test_config_ignore_none": "get_config ignore_local_config=None",
    "test_config_path_object": "the get_config call: extra_config_path of type"
    " <class 'pathlib.",
    "test_config_flag_number": "the get_config argument nocolor=1: no lint option"
    " of the map gives it",
    "test_config_verbose_zero": "the get_config argument verbose=0: no lint option"
    " of the map gives it",
    "test_config_rules_list": "the get_config argument rules=['LT01']: no lint"
    " option of the map gives it",
}


# T21 (trace oracle and case runner, extension 6): these 2 command calls ran
# in the sqlfluff root with a temporary folder. A case in the folder (cwd:
# tmp) is still an error with the message of T20_REFUSED; the call now maps to
# a case in the sqlfluff root with the folder (_t20_in_root).
T20_IN_ROOT = ("test_command_root_and_tmp", "test_command_root_config")


def _t20_refused_case(test: str) -> caseformat.Case:
    cwd = "tmp" if test in T20_IN_ROOT else "sqlfluff"
    return _cli_case("x", ["lint", "-"], 2, cwd=cwd)


def _t20_in_root() -> dict[str, list[caseformat.Case]]:
    return {
        "test_command_root_and_tmp": [
            _cli_case(
                "lint",
                ["lint", "--dialect", "ansi", "a.sql", "{tmp}/b.sql"],
                1,
                tmp_folder=True,
                files={"b.sql": T20_SQL},
            )
        ],
        "test_command_root_config": [
            _cli_case(
                "lint",
                ["lint", "{tmp}/b.sql"],
                1,
                tmp_folder=True,
                files={".sqlfluff": "[sqlfluff]\ndialect = ansi\n", "b.sql": T20_SQL},
            )
        ],
    }


def _t20_good() -> dict[str, list[caseformat.Case]]:
    return {
        # A command in its temporary folder: the files before and after.
        "test_command_tmp": [
            _cli_case(
                "fix",
                ["fix", "--dialect", "ansi", "--fixed-suffix", "_x", "--rules", "CP01"],
                0,
                cwd="tmp",
                files={"a.sql": T20_SQL},
                checks={"files": {"a_x.sql": "SELECT a FROM b\n"}},
            )
        ],
        # A command in the sqlfluff root, and the group of the commands.
        "test_command_root": [_cli_case("version", ["version"], 0)],
        "test_command_group": [
            _cli_case("lint", ["lint", "--dialect", "ansi", "a.sql"], 1)
        ],
        # get_config: the lint options of its arguments.
        "test_config": [
            _cli_case(
                "config", ["lint", "--ignore-local-config", "--color", "-"], 2, stdin=""
            )
        ],
        "test_config_options": [
            _cli_case(
                "config",
                [
                    "lint",
                    "--config",
                    "x.cfg",
                    "--nocolor",
                    "-vv",
                    "--dialect",
                    "ansi",
                    "--rules",
                    "LT01",
                    "--exclude-rules",
                    "LT02",
                    "--templater",
                    "raw",
                    "-",
                ],
                0,
                stdin="",
                checks={"stdout": {"contains": ["max_line_length:    50"]}},
            )
        ],
    }


def _t20_trace(tmp_path, tool="sqlfluff") -> tuple[Path, str, dict]:
    root = tmp_path / "root"
    (root / "test").mkdir(parents=True, exist_ok=True)
    (root / "test" / "t20_test.py").write_text(TREE_T20)
    (root / "a.sql").write_text(T20_SQL)
    (root / "x.cfg").write_text(T20_X_CFG)
    name = "test/t20_test.py::"
    names = [
        line[4:].split("(")[0]
        for line in TREE_T20.splitlines()
        if line.startswith("def test_")
    ]
    out = tmp_path / f"trace-{tool}.json"
    python = tools_dir() / f"{tool}-oracle" / "bin" / "python"
    flags = ["--rust"] if tool == oracle.RUST_TOOL else []
    env = _env(tmp_path)
    env.pop("NO_COLOR", None)
    proc = subprocess.run(
        [str(python), str(SCRIPTS / "trace-nodes"), *flags, "--out", str(out)]
        + ["--root", str(root)]
        + [name + n for n in names],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr[-3000:]
    trace = json.loads(out.read_text())
    outcomes = {n: trace["nodes"][name + n]["outcome"] for n in names}
    assert outcomes == dict.fromkeys(names, "passed")
    assert oracle.trace_errors(trace, tool, [name + n for n in names]) == []
    return root, name, trace


@needs_oracles
@pytest.mark.parametrize("tool", oracle.TOOLS)
def test_trace_step_maps_the_calls_of_t20(tmp_path, tool):
    root, name, trace = _t20_trace(tmp_path, tool)
    traced = trace["nodes"]
    for test, cases in _t20_good().items():
        node = _tree_node(root, name + test, cases)
        result = oracle.check_node(node, traced[name + test], "pass", root, [])
        assert result.errors == [] and result.trace == "pass", (test, result.errors)
        assert [c["kind"] for c in traced[name + test]["calls"]] == [
            "config" if test.startswith("test_config") else "command"
        ]
        assert traced[name + test]["untraced"] == []
    # The command call: its exit code and the files of its folder; the trace
    # does not read its streams.
    command = traced[name + "test_command_tmp"]["calls"][0]
    assert command["outputs"] == {
        "exit_code": 0,
        "files": {"a.sql": T20_SQL, "a_x.sql": "SELECT a FROM b\n"},
    }
    # The get_config call: each get_config call of the CLI run (2 in the lint
    # command) gives the config of the call.
    for test in ("test_config", "test_config_options"):
        call = traced[name + test]["calls"][0]
        assert len(call["cli"]["configs"]) == 2
        assert all(c == call["outputs"] for c in call["cli"]["configs"])
    # A stdout check of a command call is an error: the trace has no stdout.
    case = _cli_case(
        "version", ["version"], 0, checks={"stdout": {"contains": ["4.4.0"]}}
    )
    node = _tree_node(root, name + "test_command_root", [case])
    errors = oracle.check_node(
        node, traced[name + "test_command_root"], "pass", root, []
    ).errors
    assert errors == ["case version: a stdout check; a command call has no stdout"]
    # Each other command or get_config call is an error with a message.
    for test, error in T20_REFUSED.items():
        node = _tree_node(root, name + test, [_t20_refused_case(test)])
        errors = oracle.check_node(node, traced[name + test], "pass", root, []).errors
        assert any(error in e for e in errors), (test, errors)
    # T21 (trace oracle and case runner, extension 6): the 2 command calls
    # in the sqlfluff root with a temporary folder map to a case in the
    # sqlfluff root with the folder (tmp_folder).
    for test, cases in _t20_in_root().items():
        node = _tree_node(root, name + test, cases)
        result = oracle.check_node(node, traced[name + test], "pass", root, [])
        assert result.errors == [] and result.trace == "pass", (test, result.errors)


# A changed input of each map of T20 gives exit code 1 with a message, also a
# changed proof of the get_config map.
T20_EXIT_MUTATIONS = [
    (
        "argv of a command call",
        "test_command_tmp",
        lambda c: c.argv.__setitem__(4, "_y"),
        "case fix: input argv",
    ),
    (
        "files of a command call",
        "test_command_tmp",
        lambda c: c.files.update({"a.sql": "SELECT 1\n"}),
        "case fix: input files",
    ),
    (
        "folder of a command call",
        "test_command_root",
        lambda c: setattr(c, "cwd", "tmp"),
        "case version: input cwd",
    ),
    (
        "subcommand of the group",
        "test_command_group",
        lambda c: c.argv.__setitem__(0, "fix"),
        "case lint: input argv",
    ),
    (
        "option of a get_config call",
        "test_config",
        lambda c: c.argv.__setitem__(2, "--nocolor"),
        "case config: input argv",
    ),
    (
        "config file of a get_config call",
        "test_config_options",
        lambda c: c.argv.__setitem__(2, "y.cfg"),
        "case config: input argv",
    ),
]


@needs_oracles
def test_the_oracle_script_on_the_maps_of_t20(tmp_path, monkeypatch, capsys):
    root, name, trace = _t20_trace(tmp_path)
    good = _t20_good()

    def nodes():
        return [_tree_node(root, name + t, copy.deepcopy(c)) for t, c in good.items()]

    assert _run_tree_oracle(monkeypatch, tmp_path, root, trace, nodes()) == 0
    out = capsys.readouterr()
    assert "error:" not in out.err
    assert f'"agree": {len(good)}' in out.out
    for _, test, change, error in T20_EXIT_MUTATIONS:
        changed = nodes()
        node = next(n for n in changed if n.id == name + test)
        change(node.cases[0])
        assert _run_tree_oracle(monkeypatch, tmp_path, root, trace, changed) == 1
        lines = capsys.readouterr().err.splitlines()
        assert f"error: sqlfluff: {name}{test}: {error}" in "\n".join(lines), lines
    # Each get_config call of the CLI run must give the config of the call.
    changed = copy.deepcopy(trace)
    proof = changed["nodes"][name + "test_config"]["calls"][0]["cli"]
    proof["configs"][0]["configs"]["core"]["nocolor"] = True
    assert _run_tree_oracle(monkeypatch, tmp_path, root, changed, nodes()) == 1
    err = capsys.readouterr().err
    assert (
        f"error: sqlfluff: {name}test_config: case config: get_config call 0 of the"
        " CLI run gives another config than the call of the node: the keys"
        " ['configs:core:nocolor'] are different"
    ) in err, err
    # Each command or get_config call that the oracle does not map.
    for test, error in T20_REFUSED.items():
        node = _tree_node(root, name + test, [_t20_refused_case(test)])
        assert _run_tree_oracle(monkeypatch, tmp_path, root, trace, [node]) == 1
        err = capsys.readouterr().err
        assert f"error: sqlfluff: {name}{test}: " in err and error in err, err


# T21 (trace oracle and case runner, extension 6; goal: the trace oracle maps
# and proves the other calls of the CLI nodes, and fails closed on each other
# call): the trace step and the oracle on an eighth test tree, with the
# oracle tools. (a) and (c): a call in the sqlfluff root with a temporary
# folder that a case in the folder cannot give (paths in the root, or a config
# file in the folder with other outputs there) maps to a case in the root
# with the folder (tmp_folder). (b): a CLI call with the worker pool of the
# sqlfluff runner maps to its CLI case; with sqlfluff[rs], each worker has the
# Rust settings. (d): a file that is not UTF-8 text is in the case as its
# bytes. Each other process is an error with a message.

TREE_T21 = """
import multiprocessing
import os
import subprocess
import sys
import tempfile
from unittest import mock

import pytest
from click.testing import CliRunner
from sqlfluff.cli import commands
from sqlfluff.cli.commands import fix, lint

SQL = "SELECT a from b\\n"
ANNOTATION = ["--format", "github-annotation", "--write-output"]


def test_root_and_folder(tmp_path):
    out = str(tmp_path / "out.json")
    args = ["--dialect", "ansi", "a.sql", "b.sql", *ANNOTATION, out]
    assert CliRunner().invoke(lint, args).exit_code == 1
    assert '"file": "b.sql"' in (tmp_path / "out.json").read_text()


def test_root_and_folder_no_file(tmp_path):
    out = str(tmp_path / "out.json")
    args = ["--dialect", "ansi", "a.sql", "--format", "none", "--write-output", out]
    assert CliRunner().invoke(lint, args).exit_code == 1
    assert not (tmp_path / "out.json").exists()


def test_folder_config_other_outputs(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[tool.sqlfluff.core\\n")
    (tmp_path / "q.sql").write_text(SQL)
    result = CliRunner().invoke(lint, ["--dialect", "ansi", str(tmp_path / "q.sql")])
    assert result.exit_code == 2
    assert "User Error" in result.stderr


def test_command_root_and_folder(tmp_path):
    (tmp_path / "c.sql").write_text(SQL)
    with pytest.raises(SystemExit) as e:
        lint(["--dialect", "ansi", "a.sql", str(tmp_path / "c.sql")])
    assert e.value.code == 1


def test_bytes():
    folder = tempfile.mkdtemp()
    path = os.path.join(folder, "u.sql")
    with open(path, "w", encoding="utf-32") as f:
        f.write(SQL)
    args = ["--dialect", "ansi", "--rules", "CP01", path]
    assert CliRunner().invoke(lint, args).exit_code == 1
    assert CliRunner().invoke(fix, args).exit_code == 0
    with open(path, encoding="utf-32") as f:
        assert f.read() == "SELECT a FROM b\\n"


def test_processes():
    args = ["--dialect", "ansi", "--processes", "2", "a.sql", "b.sql"]
    result = CliRunner().invoke(lint, args)
    assert result.exit_code == 1
    assert "CP01" in result.stdout


def test_processes_folder_config(tmp_path):
    (tmp_path / ".sqlfluff").write_text("[sqlfluff]\\ndialect = ansi\\n")
    (tmp_path / "c.sql").write_text(SQL)
    (tmp_path / "d.sql").write_text(SQL)
    args = ["--processes", "2", str(tmp_path / "c.sql"), str(tmp_path / "d.sql")]
    assert CliRunner().invoke(lint, args).exit_code == 1


def _in_the_command(start):
    real = commands.get_linter_and_formatter

    def run(*args, **kwargs):
        start()
        return real(*args, **kwargs)

    return mock.patch.object(commands, "get_linter_and_formatter", run)


def _python():
    subprocess.run([sys.executable, "-c", "pass"], check=True)


def _pool():
    with multiprocessing.get_context("spawn").Pool(1) as pool:
        assert pool.map(abs, [-1]) == [1]


def test_other_process_in_call():
    with _in_the_command(_python):
        assert CliRunner().invoke(lint, ["--dialect", "ansi", "a.sql"]).exit_code == 1


def test_other_pool_in_call():
    with _in_the_command(_pool):
        assert CliRunner().invoke(lint, ["--dialect", "ansi", "a.sql"]).exit_code == 1


def test_command_processes():
    with pytest.raises(SystemExit):
        lint(["--dialect", "ansi", "--processes", "2", "a.sql", "b.sql"])
"""
T21_SQL = "SELECT a from b\n"
T21_BAD_TOML = "[tool.sqlfluff.core\n"
T21_ANNOTATION = ["--format", "github-annotation", "--write-output", "{tmp}/out.json"]
T21_REFUSED = {
    "test_other_process_in_call": "the CLI call starts 1 Python processes that are"
    " not worker processes of a pool of the sqlfluff runner",
    "test_other_pool_in_call": "the CLI call starts 1 worker processes, but the"
    " pools of the sqlfluff runner in the call have 0 processes",
    "test_command_processes": "starts a process: new Python process",
}
# A case in the temporary folder (cwd: tmp) of a call that ran in the sqlfluff
# root and that such a case cannot give: the error of the case.
T21_NOT_IN_THE_FOLDER = {
    "test_root_and_folder": "the arguments ['a.sql', 'b.sql'] are paths in the"
    " sqlfluff root; the case runs in the temporary folder",
    "test_folder_config_other_outputs": "the temporary folder has the config or"
    " ignore files ['pyproject.toml']; the run of the call in the folder gives"
    " other outputs: ['stdout', 'stderr']",
    "test_command_root_and_folder": "the arguments ['a.sql'] are paths in the"
    " sqlfluff root; the case runs in the temporary folder",
    "test_processes_folder_config": "the temporary folder has the config or ignore"
    " files ['.sqlfluff'], and the call has a worker pool: the order of the files"
    " in its output can change between 2 runs, so the run of the call in the"
    " folder is no proof of a case in the folder",
}


def _utf32(text: str) -> dict[str, str]:
    """The content of a UTF-32 file in the case format (not UTF-8 text)."""
    return caseformat.file_content(text.encode("utf-32"))


def _t21_good() -> dict[str, list[caseformat.Case]]:
    bytes_argv = ["--dialect", "ansi", "--rules", "CP01", "{tmp}/u.sql"]
    return {
        # (a): 2 paths in the sqlfluff root and an output file in the folder.
        # The check of the new file is a text matcher.
        "test_root_and_folder": [
            _cli_case(
                "lint",
                ["lint", "--dialect", "ansi", "a.sql", "b.sql", *T21_ANNOTATION],
                1,
                tmp_folder=True,
                checks={
                    "stdout": {"equals": ""},
                    "files": {
                        "out.json": {
                            "startswith": '[{"file": "a.sql", ',
                            "contains": ['}, {"file": "b.sql", '],
                        }
                    },
                },
            )
        ],
        # The format "none" writes no file: the folder stays empty.
        "test_root_and_folder_no_file": [
            _cli_case(
                "lint",
                ["lint", "--dialect", "ansi", "a.sql", "--format", "none"]
                + ["--write-output", "{tmp}/out.json"],
                1,
                tmp_folder=True,
            )
        ],
        # (c): a config file in the folder; the call in the root gives a
        # user error on stderr, the run in the folder an error on stdout.
        "test_folder_config_other_outputs": [
            _cli_case(
                "lint",
                ["lint", "--dialect", "ansi", "{tmp}/q.sql"],
                2,
                tmp_folder=True,
                files={"pyproject.toml": T21_BAD_TOML, "q.sql": T21_SQL},
                checks={
                    "stdout": {"equals": ""},
                    "stderr": {
                        "contains": [
                            "User Error: Failed to parse TOML config file",
                            "{tmp}/pyproject.toml",
                        ]
                    },
                },
            )
        ],
        # A command call (Command.main) in the root with the folder.
        "test_command_root_and_folder": [
            _cli_case(
                "lint",
                ["lint", "--dialect", "ansi", "a.sql", "{tmp}/c.sql"],
                1,
                tmp_folder=True,
                files={"c.sql": T21_SQL},
            )
        ],
        # (d): the bytes of a UTF-32 file, before and after the fix.
        "test_bytes": [
            _cli_case(
                "lint",
                ["lint", *bytes_argv],
                1,
                cwd="tmp",
                files={"u.sql": _utf32(T21_SQL)},
            ),
            _cli_case(
                "fix",
                ["fix", *bytes_argv],
                0,
                cwd="tmp",
                files={"u.sql": _utf32(T21_SQL)},
                checks={"files": {"u.sql": _utf32("SELECT a FROM b\n")}},
            ),
        ],
        # (b): the worker pool of the sqlfluff runner.
        "test_processes": [
            _cli_case(
                "lint",
                ["lint", "--dialect", "ansi", "--processes", "2", "a.sql", "b.sql"],
                1,
                checks={"stdout": {"contains": ["CP01"]}},
            )
        ],
        # (b) with a config file in the folder: the case is in the root with
        # the folder. The checks do not need the order of the 2 files.
        "test_processes_folder_config": [
            _cli_case(
                "lint",
                ["lint", "--processes", "2", "{tmp}/c.sql", "{tmp}/d.sql"],
                1,
                tmp_folder=True,
                files={
                    ".sqlfluff": "[sqlfluff]\ndialect = ansi\n",
                    "c.sql": T21_SQL,
                    "d.sql": T21_SQL,
                },
                checks={
                    "stdout": {
                        "contains": ["== [{tmp}/c.sql] FAIL", "== [{tmp}/d.sql] FAIL"]
                    }
                },
            )
        ],
    }


def _t21_trace(tmp_path, tool="sqlfluff") -> tuple[Path, str, dict]:
    root = tmp_path / "root"
    (root / "test").mkdir(parents=True, exist_ok=True)
    (root / "test" / "t21_test.py").write_text(TREE_T21)
    (root / "a.sql").write_text(T21_SQL)
    (root / "b.sql").write_text(T21_SQL)
    name = "test/t21_test.py::"
    names = [
        line[4:].split("(")[0]
        for line in TREE_T21.splitlines()
        if line.startswith("def test_")
    ]
    out = tmp_path / f"trace-{tool}.json"
    python = tools_dir() / f"{tool}-oracle" / "bin" / "python"
    flags = ["--rust"] if tool == oracle.RUST_TOOL else []
    env = _env(tmp_path)
    env.pop("NO_COLOR", None)
    proc = subprocess.run(
        [str(python), str(SCRIPTS / "trace-nodes"), *flags, "--out", str(out)]
        + ["--root", str(root)]
        + [name + n for n in names],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr[-3000:]
    trace = json.loads(out.read_text())
    outcomes = {n: trace["nodes"][name + n]["outcome"] for n in names}
    assert outcomes == dict.fromkeys(names, "passed")
    assert oracle.trace_errors(trace, tool, [name + n for n in names]) == []
    return root, name, trace


@needs_oracles
@pytest.mark.parametrize("tool", oracle.TOOLS)
def test_trace_step_maps_the_calls_of_t21(tmp_path, tool):
    root, name, trace = _t21_trace(tmp_path, tool)
    traced = trace["nodes"]
    rust = tool == oracle.RUST_TOOL
    for test, cases in _t21_good().items():
        node = _tree_node(root, name + test, cases)
        result = oracle.check_node(node, traced[name + test], "pass", root, [])
        assert result.errors == [] and result.trace == "pass", (test, result.errors)
        assert traced[name + test]["processes"] == [], test
    # (a) and (c): the case in the sqlfluff root has the folder, with its
    # files before the call; the files after the call are the outputs.
    call = traced[name + "test_root_and_folder"]["calls"][0]
    assert call["inputs"]["cwd"] == "{sqlfluff}"
    assert call["inputs"]["tmp"]["files"] == {}
    assert call["inputs"]["tmp"]["cwd_paths"] == ["a.sql", "b.sql"]
    assert list(call["outputs"]["files"]) == ["out.json"]
    assert (
        traced[name + "test_root_and_folder_no_file"]["calls"][0]["outputs"]["files"]
        == {}
    )
    # (c): the run of the call in the folder gives other outputs (an error of
    # the config load on stdout, not a user error on stderr).
    call = traced[name + "test_folder_config_other_outputs"]["calls"][0]
    in_folder = call["outputs"]["cwd_outputs"]
    assert in_folder["stdout"].startswith("Error loading config: Failed to parse")
    assert in_folder["stderr"] == "" and call["outputs"]["stdout"] == ""
    # A case in the folder of such a call is an error with the reason.
    for test, error in T21_NOT_IN_THE_FOLDER.items():
        case = dataclasses.replace(_t21_good()[test][0], cwd="tmp", tmp_folder=False)
        node = _tree_node(root, name + test, [case])
        errors = oracle.check_node(node, traced[name + test], "pass", root, []).errors
        assert errors == [f"case lint: {error}"], (test, errors)
    # A case in the root with no folder (tmp_folder) is not the case of the
    # call.
    case = dataclasses.replace(_t21_good()["test_root_and_folder"][0])
    case.tmp_folder = False
    node = _tree_node(root, name + "test_root_and_folder", [case])
    errors = oracle.check_node(
        node, traced[name + "test_root_and_folder"], "pass", root, []
    ).errors
    assert errors == [
        "case lint: input tmp_folder: the case gives False, the trace True"
    ]
    # (d): the trace has the bytes of the file, before and after each call.
    calls = traced[name + "test_bytes"]["calls"]
    before, after = _utf32(T21_SQL), _utf32("SELECT a FROM b\n")
    assert set(before) == {"base64"} and before != after
    assert [c["inputs"]["tmp"]["files"] for c in calls] == [{"u.sql": before}] * 2
    assert [c["outputs"]["files"] for c in calls] == [
        {"u.sql": before},
        {"u.sql": after},
    ]
    # A text matcher on a file that is not UTF-8 text fails.
    cases = _t21_good()["test_bytes"]
    cases[1].checks["files"] = {"u.sql": {"contains": ["SELECT"]}}
    node = _tree_node(root, name + "test_bytes", cases)
    result = oracle.check_node(node, traced[name + "test_bytes"], "pass", root, [])
    assert result.cases[1]["reason"] == "files.u.sql: the content is not UTF-8 text"
    assert result.errors == [
        "check 2: the checks on the traced outputs give fail, pytest gives passed"
    ]
    # (b): the pool of the sqlfluff runner and its worker processes. A worker
    # that the pool stops before it starts Python has no record. With
    # sqlfluff[rs], each worker has the Rust settings, and its parse runs
    # count: the Python parser does not run.
    call = traced[name + "test_processes"]["calls"][0]
    assert call["pools"] == [2]
    workers = [p for p in call["processes"] if p["kind"] == "worker"]
    assert 1 <= len(workers) <= 2
    assert all(p["rust"] is rust for p in workers)
    assert {p["kind"] for p in call["processes"]} <= {"worker", "tracker"}
    description = (
        "Keywords must be consistent."
        if rust
        else "Keywords must be consistently upper case."
    )
    assert description in call["outputs"]["stdout"]
    if rust:
        assert trace["parse_runs"]["Parser"] == 0
    # A call with a pool and a config file in its temporary folder: the trace
    # runs the call again in a copy of the folder (cwd_outputs, T18). The pool
    # and the workers of that run are in the record of the call. The order of
    # the 2 files in the output can change between the 2 runs (the runner
    # gives each result when its worker ends), so that run is no proof: the
    # case is always in the sqlfluff root with the folder.
    call = traced[name + "test_processes_folder_config"]["calls"][0]
    assert call["pools"] == [2, 2] and "cwd_outputs" in call["outputs"]
    workers = [p for p in call["processes"] if p["kind"] == "worker"]
    assert 2 <= len(workers) <= 4
    assert all(p["rust"] is rust for p in workers)
    assert {p["kind"] for p in call["processes"]} <= {"worker", "tracker"}
    (mapped,) = oracle.map_call(call)
    assert mapped.in_root == T21_NOT_IN_THE_FOLDER["test_processes_folder_config"]
    assert mapped.inputs["cwd"] == "sqlfluff" and mapped.inputs["tmp_folder"] is True
    # Without the pool and its processes, the run in the folder decides the
    # form.
    no_pool = {k: v for k, v in call.items() if k not in ("pools", "processes")}
    (mapped,) = oracle.map_call(no_pool)
    assert mapped.in_root is None or "gives other outputs: ['stdout']" in mapped.in_root
    # Each other process is an error with a message.
    for test, error in T21_REFUSED.items():
        node = _tree_node(root, name + test, [_cli_case("x", ["lint", "-"], 2)])
        errors = oracle.check_node(node, traced[name + test], "pass", root, []).errors
        assert any(error in e for e in errors), (test, errors)
    # A Python process that is not a pool worker has the kind "other"; the
    # program start is also a process of the node.
    other = traced[name + "test_other_process_in_call"]
    assert [p["kind"] for p in other["calls"][0]["processes"]] == ["other"]
    assert other["processes"] == ["program (subprocess.Popen)"]
    # A pool that is not of the sqlfluff runner: the call has no pool record.
    pool = traced[name + "test_other_pool_in_call"]["calls"][0]
    assert "pools" not in pool
    assert "worker" in [p["kind"] for p in pool["processes"]]
    # The processes of a command call (Command.main) are processes of the
    # node: the trace gives them to no call.
    command = traced[name + "test_command_processes"]
    assert "processes" not in command["calls"][0]
    assert set(command["processes"]) == {"new Python process"}


def _t21_base64(case):
    case.files["u.sql"] = _utf32("SELECT a from c\n")


# A changed input of each map of T21 gives exit code 1 with a message.
T21_EXIT_MUTATIONS = [
    (
        "a case in the root with no folder",
        "test_root_and_folder",
        0,
        lambda c: setattr(c, "tmp_folder", False),
        "case lint: input tmp_folder: the case gives False, the trace True",
    ),
    (
        "the output file of a call in the root",
        "test_root_and_folder",
        0,
        lambda c: c.argv.__setitem__(-1, "{tmp}/x.json"),
        "case lint: input argv",
    ),
    (
        "a path in the root",
        "test_root_and_folder",
        0,
        lambda c: c.argv.__setitem__(4, "c.sql"),
        "case lint: input argv",
    ),
    (
        "a file of the folder that the call did not have",
        "test_root_and_folder_no_file",
        0,
        lambda c: c.files.update({"x.sql": ""}),
        "case lint: input files",
    ),
    (
        "the config file of the folder",
        "test_folder_config_other_outputs",
        0,
        lambda c: c.files.update({"pyproject.toml": "[tool.sqlfluff.core]\n"}),
        "case lint: input files",
    ),
    (
        "a case in the folder of a call in the root",
        "test_folder_config_other_outputs",
        0,
        lambda c: (setattr(c, "cwd", "tmp"), setattr(c, "tmp_folder", False)),
        "case lint: the temporary folder has the config or ignore files"
        " ['pyproject.toml']; the run of the call in the folder gives other"
        " outputs: ['stdout', 'stderr']",
    ),
    (
        "the file of a command call in the root",
        "test_command_root_and_folder",
        0,
        lambda c: c.files.update({"c.sql": "SELECT 1\n"}),
        "case lint: input files",
    ),
    (
        "the bytes of a file",
        "test_bytes",
        0,
        _t21_base64,
        "case lint: input files",
    ),
    (
        "the bytes of a file as text",
        "test_bytes",
        1,
        lambda c: c.files.update({"u.sql": T21_SQL}),
        "case fix: input files",
    ),
    (
        "the bytes of a changed file",
        "test_bytes",
        1,
        lambda c: c.checks["files"].update({"u.sql": _utf32("SELECT a FROM c\n")}),
        "check 2: the checks on the traced outputs give fail, pytest gives passed",
    ),
    (
        "the number of processes",
        "test_processes",
        0,
        lambda c: c.argv.__setitem__(4, "3"),
        "case lint: input argv",
    ),
    (
        "a case in the folder of a call with a pool and a config file",
        "test_processes_folder_config",
        0,
        lambda c: (setattr(c, "cwd", "tmp"), setattr(c, "tmp_folder", False)),
        "case lint: the temporary folder has the config or ignore files"
        " ['.sqlfluff'], and the call has a worker pool: the order of the files in"
        " its output can change between 2 runs, so the run of the call in the"
        " folder is no proof of a case in the folder",
    ),
    (
        "the config file of a call with a pool",
        "test_processes_folder_config",
        0,
        lambda c: c.files.update({".sqlfluff": "[sqlfluff]\ndialect = tsql\n"}),
        "case lint: input files",
    ),
]


def _t21_processes(trace, name):
    return trace["nodes"][name + "test_processes"]["calls"][0]


def test_the_kind_of_a_new_python_process():
    # T21 (trace oracle and case runner, extension 6): trace/s7trace.py reads
    # the kind of a new Python process from its command line. Only a child
    # process of multiprocessing with the start method "spawn" is a worker,
    # and only the resource tracker of multiprocessing is a tracker. Each
    # other command line is the kind "other", which the oracle refuses.
    loader = importlib.machinery.SourceFileLoader(
        "s7_tests_s7trace", str(SCRIPTS / "trace" / "s7trace.py")
    )
    spec = importlib.util.spec_from_loader(loader.name, loader)
    s7trace = importlib.util.module_from_spec(spec)
    loader.exec_module(s7trace)
    assert (s7trace.WORKER, s7trace.TRACKER) == (oracle.WORKER, oracle.TRACKER)
    assert s7trace.OTHER not in (oracle.WORKER, oracle.TRACKER)
    python = sys.executable
    spawn = "from multiprocessing.spawn import spawn_main; spawn_main(tracker_fd=5)"
    tracker = "from multiprocessing.resource_tracker import main;main(4)"
    kinds = {
        s7trace.WORKER: [
            [python, "-c", spawn, "--multiprocessing-fork"],
            [python, "-B", "-s", "-c", spawn, "--multiprocessing-fork"],
        ],
        s7trace.TRACKER: [[python, "-c", tracker], [python, "-B", "-c", tracker]],
        s7trace.OTHER: [
            # The code of a multiprocessing child with no mark of it.
            [python, "-c", spawn],
            # The mark with other code, with a script, and with a module.
            [python, "-c", "pass", "--multiprocessing-fork"],
            [python, "worker.py", "--multiprocessing-fork"],
            [python, "-m", "sqlfluff", "--multiprocessing-fork"],
            # The code is not the start of the command.
            [python, "-c", f"import os; {spawn}", "--multiprocessing-fork"],
            [python, "-c", f"import os; {tracker}"],
            # The code is an argument of a script, not the -c command.
            [python, "worker.py", spawn, "--multiprocessing-fork"],
            [python, "-c", "pass"],
            [python, "-m", "sqlfluff", "lint", "a.sql"],
            [python, "-c"],
            [python],
            [],
        ],
    }
    for kind, lines in kinds.items():
        for argv in lines:
            assert s7trace.process_kind(argv) == kind, argv


def _t21_process_mutations(tool: str) -> list[tuple]:
    """Each changed process record of a CLI call with a worker pool, in a
    trace of the tool, with the message of the oracle script (exit code 1).
    A worker that the change adds has the Rust settings of the tool, so the
    message is that of the change only."""
    rust = tool == oracle.RUST_TOOL
    worker = {"kind": "worker", "rust": rust}
    return [
        (
            "more workers than the pools have",
            lambda call: call["processes"].extend([dict(worker), dict(worker)]),
            "worker processes, but the pools of the sqlfluff runner in the call"
            " have 2 processes",
        ),
        (
            "no pool of the sqlfluff runner",
            lambda call: call.pop("pools"),
            "worker processes, but the pools of the sqlfluff runner in the call"
            " have 0 processes",
        ),
        (
            "a pool size that is not a count",
            lambda call: call.update(pools=[True, 2]),
            "the worker pools [True, 2] of the CLI call",
        ),
        (
            "a process that is not a pool worker",
            lambda call: call["processes"].append({"kind": "other", "rust": False}),
            "the CLI call starts 1 Python processes that are not worker processes"
            " of a pool of the sqlfluff runner",
        ),
        (
            "a process with no kind",
            lambda call: call["processes"].append({}),
            "the CLI call starts 1 Python processes that are not worker processes"
            " of a pool of the sqlfluff runner",
        ),
        (
            "a process record that is not a mapping",
            lambda call: call["processes"].append("worker"),
            "the CLI call starts 1 Python processes that are not worker processes"
            " of a pool of the sqlfluff runner",
        ),
        (
            "pools that are not a list",
            lambda call: call.update(pools={"a": 2}),
            "the worker pools {'a': 2} of the CLI call",
        ),
        (
            "2 resource trackers",
            lambda call: call["processes"].extend(
                [{"kind": "tracker", "rust": False}] * 2
            ),
            "resource trackers, not 1",
        ),
        (
            "a worker with the Rust settings of the other tool",
            lambda call: call["processes"][0].update(rust=not rust),
            f"a worker process of a CLI call has the Rust settings {not rust!r},"
            f" not {rust!r}; the trace is not of the tool {tool}",
        ),
        (
            "a worker whose Rust settings failed",
            lambda call: call["processes"][0].update(rust="ImportError: x"),
            "a worker process of a CLI call has the Rust settings 'ImportError:"
            f" x', not {rust!r}; the trace is not of the tool {tool}",
        ),
    ]


# The oracle script on the test tree, with each oracle tool: exit code 0 on
# the tree, and exit code 1 with a message for a changed input of each map,
# for each changed process record, and for each refused call.
@needs_oracles
@pytest.mark.parametrize("tool", oracle.TOOLS)
def test_the_oracle_script_on_the_maps_of_t21(tmp_path, monkeypatch, capsys, tool):
    root, name, trace = _t21_trace(tmp_path, tool)
    good = _t21_good()

    def nodes():
        return [_tree_node(root, name + t, copy.deepcopy(c)) for t, c in good.items()]

    def run(trace, nodes):
        return _run_tree_oracle(monkeypatch, tmp_path, root, trace, nodes, tool)

    assert run(trace, nodes()) == 0
    out = capsys.readouterr()
    assert "error:" not in out.err
    assert f'{tool}: {{"nodes": {len(good)}, "agree": {len(good)}' in out.out
    for _, test, index, change, error in T21_EXIT_MUTATIONS:
        changed = nodes()
        node = next(n for n in changed if n.id == name + test)
        change(node.cases[index])
        assert run(trace, changed) == 1
        lines = capsys.readouterr().err.splitlines()
        assert f"error: {tool}: {name}{test}: {error}" in "\n".join(lines), lines
    # The process records of the CLI call with the worker pool.
    mutations = _t21_process_mutations(tool)
    assert len(mutations) == 10
    for what, change, error in mutations:
        changed = copy.deepcopy(trace)
        change(_t21_processes(changed, name))
        assert run(changed, nodes()) == 1
        errors = [
            line
            for line in capsys.readouterr().err.splitlines()
            if line.startswith("error: ")
        ]
        # The change gives one error, and it is of the node with the pool.
        assert len(errors) == 1, (what, errors)
        assert errors[0].startswith(f"error: {tool}: {name}test_processes: "), what
        assert error in errors[0], (what, errors)
    # Each process that the oracle does not map.
    for test, error in T21_REFUSED.items():
        node = _tree_node(root, name + test, [_cli_case("x", ["lint", "-"], 2)])
        assert run(trace, [node]) == 1
        err = capsys.readouterr().err
        assert f"error: {tool}: {name}{test}: " in err and error in err, err


S7CONFIG_CHECK = """
import json
import sys

sys.path.insert(0, sys.argv[1])
import s7config

REF = {
    "core": {"dialect": None, "rules": "all", "color": None, "a_path": None},
    "rules": {"x.y": {"flag": False, "name": "a"}},
}


def text(effective):
    try:
        return s7config.config_text(effective, REF)
    except s7config.ConfigMapError as exc:
        return "error: " + str(exc)


def change(core=None, rule=None):
    out = json.loads(json.dumps(REF))
    out["core"].update(core or {})
    out["rules"]["x.y"].update(rule or {})
    return out


def extra(*path, value="v"):
    out = change()
    target = out
    for key in path[:-1]:
        target = target.setdefault(key, {})
    target[path[-1]] = value
    return out


def inputs(configs, overrides):
    try:
        return s7config.input_text(configs, overrides)
    except s7config.ConfigMapError as exc:
        return "error: " + str(exc)


missing = change()
del missing["rules"]["x.y"]["name"]
print(json.dumps({
    "jinja context": text(extra("templater", "jinja", "context", "foo")),
    "jinja delimiter": text(
        extra("templater", "jinja", "block_start_string", value="((")
    ),
    "layout key": text(
        extra("layout", "type", "alias_expression", "align_scope", value="bracketed")
    ),
    "other jinja key": text(extra("templater", "jinja", "not_a_key")),
    "other templater": text(extra("templater", "python", "context", "foo")),
    "nested context": text(extra("templater", "jinja", "context", "a", "b")),
    "other layout key": text(extra("layout", "type", "alias_expression", "x")),
    "function in context": text(
        extra("templater", "jinja", "context", "f", value={"<object>": "f"})
    ),
    "number text in context": text(
        extra("templater", "jinja", "context", "n", value="123")
    ),
    "functions policy": text(
        extra("rules", "capitalisation.functions", "capitalisation_policy")
    ),
    "types policy": text(
        extra("rules", "capitalisation.types", "capitalisation_policy")
    ),
    "other functions key": text(
        extra("rules", "capitalisation.functions", "not_a_key")
    ),
    "same": text(change()),
    "derived": text(change({"color": True})),
    "values": text(change({"dialect": "ansi"}, {"flag": 1, "name": "b c"})),
    "unknown": text(change({"other": 1})),
    "path": text(change({"a_path": "x"})),
    "loads as another value": text(change({"dialect": "True"})),
    "two lines": text(change({"dialect": "a\\nb"})),
    "list": text(change({"rules": ["a"]})),
    "missing": text(missing),
    "differences": s7config.differences(REF, change({"dialect": "ansi"})),
    # T19: the inputs of a FluffConfig construction that failed.
    "inputs": inputs(
        {"core": {"dialect": "ansi", "templater": "x"}, "rules": {"L003": {"a": True}}},
        {"templater": "nope"},
    ),
    "inputs none": inputs(None, None),
    "inputs overrides only": inputs(None, {"dialect": "ansi"}),
    "inputs list": inputs({"core": {"ignore": ["parsing"]}}, None),
    "inputs path": inputs({"templater": {"jinja": {"library_path": "x"}}}, None),
    "inputs top key": inputs({"dialect": "ansi"}, None),
    "inputs not a mapping": inputs(None, ["dialect"]),
    "inputs name": inputs({"core": {"a b": 1}}, None),
}))
"""


@needs_oracles
def test_config_model(tmp_path):
    script = tmp_path / "check.py"
    script.write_text(S7CONFIG_CHECK)
    python = tools_dir() / "sqlfluff-oracle" / "bin" / "python"
    proc = subprocess.run(
        [str(python), "-I", str(script), str(SCRIPTS)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    assert out["same"] == out["derived"] == ""
    assert out["values"] == (
        "[sqlfluff]\ndialect = ansi\n\n[sqlfluff:rules:x.y]\nflag = 1\nname = b c\n"
    )
    assert out["unknown"] == (
        "error: core:other: the map knows only the keys of the default config"
        " and the extra keys"
    )
    # T18: the extra keys (the Jinja context and delimiters, and the keys of a
    # layout type) map; each other key that the default config does not have
    # is an error.
    assert out["jinja context"] == "[sqlfluff:templater:jinja:context]\nfoo = v\n"
    assert out["jinja delimiter"] == (
        "[sqlfluff:templater:jinja]\nblock_start_string = ((\n"
    )
    assert out["layout key"] == (
        "[sqlfluff:layout:type:alias_expression]\nalign_scope = bracketed\n"
    )
    unknown = "the map knows only the keys of the default config and the extra keys"
    assert out["other jinja key"] == f"error: templater:jinja:not_a_key: {unknown}"
    assert out["other templater"] == (f"error: templater:python:context:foo: {unknown}")
    assert out["nested context"] == f"error: templater:jinja:context:a:b: {unknown}"
    assert out["other layout key"] == (
        f"error: layout:type:alias_expression:x: {unknown}"
    )
    assert out["function in context"] == (
        "error: templater:jinja:context:f: the value {'<object>': 'f'} is not a scalar"
    )
    assert out["number text in context"] == (
        "error: templater:jinja:context:n: the text '123' loads as another value"
    )
    # T22: the capitalisation_policy of the functions maps; the same key in
    # another rule section, and another key of the functions, are errors.
    assert out["functions policy"] == (
        "[sqlfluff:rules:capitalisation.functions]\ncapitalisation_policy = v\n"
    )
    assert out["types policy"] == (
        f"error: rules:capitalisation.types:capitalisation_policy: {unknown}"
    )
    assert out["other functions key"] == (
        f"error: rules:capitalisation.functions:not_a_key: {unknown}"
    )
    assert out["path"].startswith("error: core:a_path: a path key")
    assert out["loads as another value"] == (
        "error: core:dialect: the text 'True' loads as another value"
    )
    assert out["two lines"].startswith("error: core:dialect: the text")
    assert out["list"] == "error: core:rules: the value ['a'] is not a scalar"
    assert out["missing"] == (
        "error: the config has no value for the default keys ['rules:x.y:name']"
    )
    assert out["differences"] == ["core:dialect"]
    # T19: each value of the configs, and the overrides in [sqlfluff] over
    # them; a key that the default config does not have is allowed (the proof
    # is the error of the CLI run).
    assert out["inputs"] == (
        "[sqlfluff]\ndialect = ansi\ntemplater = nope\n\n"
        "[sqlfluff:rules:L003]\na = True\n"
    )
    assert out["inputs none"] == ""
    assert out["inputs overrides only"] == "[sqlfluff]\ndialect = ansi\n"
    assert out["inputs list"] == (
        "error: core:ignore: the value ['parsing'] is not a scalar"
    )
    assert out["inputs path"].startswith(
        "error: templater:jinja:library_path: a path key"
    )
    assert out["inputs top key"] == "error: dialect: not a key of a config section"
    assert out["inputs not a mapping"] == (
        "error: the overrides ['dialect'] are not a mapping"
    )
    assert out["inputs name"] == "error: core:a b: a name that an ini file cannot give"


def test_status_file_gives_the_recorded_result():
    status = (REPO_ROOT / "status" / "S7-tests.md").read_text("utf8")
    section = status[status.index("\n## Trace oracle (T3)\n") :]
    for tool in oracle.TOOLS:
        c = RECORDED["tools"][tool]["counts"]
        row = (
            f"| {tool} | {c['nodes']} | {c['agree']} | {c['pass']} | {c['fail']}"
            f" | {c['asserts']} | {c['not_reproduced']} | {c['python_internal']} |"
        )
        assert row in section, row
