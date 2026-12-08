"""The source positions of "sqll parse -f json -m" (scripts/s6/positions.py).

T9 (goal of the task: sqll "parse -f json -m" gives the source position of
each leaf, as sqlfluff does) of S6 (templater parity: sqll passes 100% of the
placeholder and Python format-string templater fixtures that do not need a
Python runtime).

The CI job build runs "positions.py check" with the sqll build: sqll on each
dialect fixture with -m, and with -c and -m, against the recorded output of
sqlfluff. These tests check the 2 records and the list of differences, and
they prove that the check fails closed: a difference with no reason, a
reason with no difference, another input, and another summary are errors.
The check also runs the 2 tools on the 84 parse inputs of the dialect
benchmarks and on the probe cases of the case runner: these tests check the
compare of the leaves and the probe cases, and that each fails closed.
"""

import copy
import importlib.util
import json
import re
import stat
import sys
from types import SimpleNamespace

import pytest
import yaml
from conftest import needs_sqlfluff

from sqll_harness import verify
from sqll_harness.adapters.sqlfluff import SqlfluffAdapter
from sqll_harness.bench import definitions as bench_definitions
from sqll_harness.cases import ERROR, FAIL, PASS
from sqll_harness.compare import POSITION_KEYS
from sqll_harness.paths import REPO_ROOT, SQLFLUFF_ROOT, sqlfluff_ref
from sqll_harness.s6 import scope
from sqll_harness.s7_tests import runner

_spec = importlib.util.spec_from_file_location(
    "positions", REPO_ROOT / "scripts" / "s6" / "positions.py"
)
positions = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(positions)

RECORD = json.loads(positions.RECORD_FILE.read_text("utf8"))
TEMPLATED = json.loads(positions.TEMPLATED_FILE.read_text("utf8"))
REASONS = positions.read_reasons()
CASES = positions.fixtures()
RUNS = ("meta", "code_only_meta")
# The position keys, in the order of the record of sqlfluff.
KEYS = (
    "start_line_no",
    "start_line_pos",
    "start_file_pos",
    "end_line_no",
    "end_line_pos",
    "end_file_pos",
)
OUTPUT_RS = REPO_ROOT / "crates" / "sqll_cli" / "src" / "parse" / "output.rs"
COLON_NODE = (
    "test/core/templaters/placeholder_test.py::"
    "test__templater_param_style[colon_simple_substitution]"
)


def sqll_results() -> dict:
    """The results of a sqll that gives the output of sqlfluff for each run
    that is not in the list of differences."""
    return {
        name: {run: dict(entry[run]) for run in RUNS}
        for name, entry in copy.deepcopy(RECORD["fixtures"]).items()
    }


# The record of the dialect fixtures.


def test_the_runs_are_the_meta_runs():
    assert tuple(positions.RUNS) == RUNS
    assert positions.RUNS == {"meta": ["-m"], "code_only_meta": ["-c", "-m"]}
    assert RECORD["argv"]["meta"][:4] == ["parse", "-f", "json", "-m"]
    assert RECORD["argv"]["code_only_meta"][:5] == ["parse", "-f", "json", "-c", "-m"]
    for argv in RECORD["argv"].values():
        assert argv[-7:] == [
            "--templater",
            "raw",
            "--dialect",
            "D",
            "--ignore-local-config",
            "[--config FILE]",
            "test/fixtures/dialects/D/NAME.sql",
        ]


def test_the_record_has_each_dialect_fixture():
    assert RECORD["kind"] == positions.KIND and RECORD["format"] == positions.FORMAT
    assert RECORD["task"] == "T9"
    assert len(CASES) == len(RECORD["fixtures"]) == positions.FIXTURES == 2306
    assert list(RECORD["fixtures"]) == [positions.fixture_name(c) for c in CASES]
    hashes = positions.input_hashes(CASES)
    assert {n: e["sha256"] for n, e in RECORD["fixtures"].items()} == hashes
    assert RECORD["sqlfluff"]["commit"] == sqlfluff_ref(SQLFLUFF_ROOT)
    assert RECORD["sqlfluff"]["version"] == TEMPLATED["sqlfluff"]["version"] == "4.4.0"


def test_each_run_of_the_record_has_an_output():
    for name, entry in RECORD["fixtures"].items():
        assert set(entry) == {"sha256", *RUNS}, name
        for run in RUNS:
            result = entry[run]
            assert set(result) == {"exit_code", "stdout_sha256", "stdout_bytes"}
            assert result["exit_code"] in (0, 1), name
            assert re.fullmatch(r"[0-9a-f]{64}", result["stdout_sha256"]), name
            assert result["stdout_bytes"] > 0, name
        # With no meta segment and no segment that is not code, the output
        # is smaller.
        assert entry["code_only_meta"]["stdout_bytes"] < entry["meta"]["stdout_bytes"]


def test_the_summary_is_that_of_the_fixtures_and_of_the_differences():
    summary = RECORD["summary"]
    want = {n: {r: e[r] for r in RUNS} for n, e in RECORD["fixtures"].items()}
    assert summary == positions.summary(want, summary["sqll_different"])
    assert summary["fixtures"] == 2306 and summary["runs"] == 4612
    for run in RUNS:
        different = [d for d in summary["sqll_different"] if d.endswith(f" {run}")]
        assert summary["sqll_equal"][run] + len(different) == 2306
        assert sum(summary["sqlfluff_exit_codes"][run].values()) == 2306


def test_sqll_gives_the_output_of_sqlfluff_for_each_run():
    # The real run of the record: no difference, thus no reason.
    assert RECORD["summary"]["sqll_equal"] == {"meta": 2306, "code_only_meta": 2306}
    assert RECORD["summary"]["sqll_different"] == []
    assert REASONS == {}


def test_each_difference_has_a_reason_and_each_reason_a_difference():
    assert sorted(REASONS) == sorted(RECORD["summary"]["sqll_different"])
    assert all(len(reason) > 20 for reason in REASONS.values())


# The check fails closed.


def test_the_record_compares_equal_with_itself():
    assert positions.compare(RECORD, sqll_results(), REASONS) == []


@pytest.mark.parametrize(
    "run, key, value",
    [
        ("meta", "stdout_sha256", "0" * 64),
        ("meta", "stdout_bytes", 1),
        ("code_only_meta", "exit_code", 2),
        ("code_only_meta", "stdout_sha256", "f" * 64),
    ],
)
def test_a_difference_with_no_reason_fails(run, key, value):
    results = sqll_results()
    results["ansi/select_a.sql"][run][key] = value
    errors = positions.compare(RECORD, results, REASONS)
    assert len(errors) == 2
    assert errors[0].startswith(f"ansi/select_a.sql {run}: sqll gives ")
    assert errors[0].endswith(
        "the difference has no reason in positions-differences.txt"
    )
    assert errors[1] == "the summary of the record is not the summary of this run"


def test_a_difference_with_a_reason_that_the_record_does_not_have_fails():
    # A new difference needs a new record: the summary of the record lists
    # each difference.
    results = sqll_results()
    results["tsql/select.sql"]["meta"]["stdout_sha256"] = "0" * 64
    reasons = {**REASONS, "tsql/select.sql meta": "a reason of this test"}
    assert positions.compare(RECORD, results, reasons) == [
        "the summary of the record is not the summary of this run"
    ]
    # With the record of the difference, the reason is sufficient.
    record = copy.deepcopy(RECORD)
    want = {n: {r: e[r] for r in RUNS} for n, e in record["fixtures"].items()}
    different = sorted([*record["summary"]["sqll_different"], "tsql/select.sql meta"])
    record["summary"] = positions.summary(want, different)
    assert positions.compare(record, results, reasons) == []
    assert record["summary"]["sqll_equal"]["meta"] == (
        RECORD["summary"]["sqll_equal"]["meta"] - 1
    )


def test_a_reason_with_no_difference_fails():
    reasons = {**REASONS, "ansi/commit.sql code_only_meta": "a reason of this test"}
    assert positions.compare(RECORD, sqll_results(), reasons) == [
        "ansi/commit.sql code_only_meta: a reason in positions-differences.txt, "
        "but no difference"
    ]


def test_the_list_of_differences_reads_only_difference_lines(tmp_path):
    path = tmp_path / "differences.txt"
    path.write_text(
        "# a comment\n\nansi/a.sql meta: the reason: with a colon\n"
        "tsql/b.sql code_only_meta:   another reason  \n",
        "utf8",
    )
    assert positions.read_reasons(path) == {
        "ansi/a.sql meta": "the reason: with a colon",
        "tsql/b.sql code_only_meta": "another reason",
    }
    bad = [
        "ansi/a.sql meta\n",
        "ansi/a.sql meta: \n",
        "ansi/a.sql meta:no space\n",
        "ansi/a.sql default: a reason\n",
        "ansi/a.sql: a reason\n",
        "ansi/a.sql meta: a reason\nansi/a.sql meta: a reason again\n",
    ]
    for text in bad:
        path.write_text(text, "utf8")
        with pytest.raises(positions.PositionsError, match="not a difference line"):
            positions.read_reasons(path)


def test_the_committed_list_has_the_goal_of_the_task():
    text = " ".join(
        line.lstrip("# ")
        for line in positions.DIFFERENCES_FILE.read_text("utf8").splitlines()
    )
    assert "T9 (goal of the task: sqll" in text
    assert "of S6 (templater parity: sqll passes 100%" in text


def record_errors(monkeypatch, record: dict) -> list[str]:
    """check_record with the sqlfluff version of the record (no tool run)."""
    monkeypatch.setattr(
        positions, "sqlfluff_version", lambda: RECORD["sqlfluff"]["version"]
    )
    return positions.check_record(record, CASES)


def test_a_record_of_other_inputs_fails(monkeypatch):
    assert record_errors(monkeypatch, RECORD) == []
    record = copy.deepcopy(RECORD)
    record["fixtures"]["ansi/select_a.sql"]["sha256"] = "1" * 64
    del record["fixtures"]["tsql/select.sql"]
    record["fixtures"]["tsql/other.sql"] = record["fixtures"]["ansi/commit.sql"]
    assert record_errors(monkeypatch, record) == [
        "tsql/other.sql: in the record, but not a fixture",
        "tsql/select.sql: a fixture, but not in the record",
        "ansi/select_a.sql: the fixture is not the input of the record",
    ]


def test_a_record_of_another_kind_or_sqlfluff_fails(monkeypatch):
    for key, value in (("kind", "other"), ("format", 0)):
        errors = record_errors(monkeypatch, {**RECORD, key: value})
        assert errors == ["the record is not a sqll-s6-positions record of format 1"]
    for key, value in (("version", "4.4.1"), ("commit", "0" * 40)):
        record = {**RECORD, "sqlfluff": {**RECORD["sqlfluff"], key: value}}
        errors = record_errors(monkeypatch, record)
        assert len(errors) == 1 and errors[0].startswith("the record is of sqlfluff ")


@needs_sqlfluff
def test_the_record_is_that_of_the_installed_sqlfluff():
    assert positions.check_record(RECORD, CASES) == []


def test_the_sample_of_the_check_and_a_changed_sqlfluff_output():
    assert positions.SQLFLUFF_MODES == ("none", "sample", "all")
    assert positions.sample(CASES, "none") == []
    assert positions.sample(CASES, "all") == CASES
    sample = positions.sample(CASES, "sample")
    assert len(sample) == 65 and sample == CASES[:: positions.SAMPLE_STEP]
    # The sample has many dialects.
    assert len({c.dialect for c in sample}) > 20
    again = {
        positions.fixture_name(c): copy.deepcopy(
            {r: RECORD["fixtures"][positions.fixture_name(c)][r] for r in RUNS}
        )
        for c in sample
    }
    assert positions.compare_sqlfluff(RECORD, again) == []
    name = positions.fixture_name(sample[3])
    again[name]["meta"]["stdout_sha256"] = "0" * 64
    errors = positions.compare_sqlfluff(RECORD, again)
    assert len(errors) == 1 and errors[0].startswith(f"{name} meta: sqlfluff gives ")


# The record of the templated files.


def by_node() -> dict[str, dict]:
    return {case["node"]: case for case in TEMPLATED["cases"]}


# The 48 cases of the S6 case files, then the 3 invented files.
S6_ENTRIES = TEMPLATED["cases"][:48]
EXTRA_ENTRIES = TEMPLATED["cases"][48:]


def test_the_templated_record_has_each_case_with_the_meta_option():
    assert TEMPLATED["kind"] == positions.TEMPLATED_KIND
    assert TEMPLATED["format"] == positions.FORMAT and TEMPLATED["task"] == "T9"
    assert TEMPLATED["sqlfluff"] == RECORD["sqlfluff"]
    assert TEMPLATED["argv"] == {
        "meta": ["parse", "-f", "json", "-m", "case.sql"],
        "code_only_meta": ["parse", "-f", "json", "-c", "-m", "case.sql"],
    }
    cases = positions.templated_cases()
    assert positions.TEMPLATED_CASES == 48 and len(positions.EXTRA_CASES) == 3
    assert len(cases) == len(TEMPLATED["cases"]) == 51
    for case, entry in zip(cases, TEMPLATED["cases"], strict=True):
        assert (entry["node"], entry["case"]) == (case["node"], case["case"])
        assert entry["source_str"] == case["files"][positions.CASE_SQL]
        assert entry["dialect"] == "ansi"
    templaters = [entry["templater"] for entry in TEMPLATED["cases"]]
    assert {t: templaters.count(t) for t in set(templaters)} == {
        "placeholder": 24,
        "python": 24,
        "jinja": 3,
    }
    for entry in S6_ENTRIES:
        file = entry["node"].split("::")[0]
        assert file == f"test/core/templaters/{entry['templater']}_test.py"
    # The invented files, with the jinja templater of sqlfluff.
    for (name, sql), entry in zip(
        positions.EXTRA_CASES.items(), EXTRA_ENTRIES, strict=True
    ):
        assert entry["node"] == f"scripts/s6/positions.py::EXTRA_CASES[{name}]"
        assert (entry["case"], entry["templater"]) == (name, "jinja")
        assert entry["source_str"] == sql


def test_the_slices_of_each_templated_file_cover_the_two_texts():
    with_templated = 0
    for entry in S6_ENTRIES:
        source, templated = 0, 0
        for kind, s0, s1, t0, t1 in entry["sliced_file"]:
            assert (s0, t0) == (source, templated), entry["node"]
            assert s1 >= s0 and t1 >= t0
            if kind == "literal":
                assert entry["source_str"][s0:s1] == entry["templated_str"][t0:t1]
            source, templated = s1, t1
        assert source == len(entry["source_str"]), entry["node"]
        assert templated == len(entry["templated_str"]), entry["node"]
        starts = [raw[1] for raw in entry["raw_sliced"]]
        assert starts == sorted(starts)
        kinds = {s[0] for s in entry["sliced_file"]}
        assert kinds <= {"literal", "templated"}, entry["node"]
        with_templated += "templated" in kinds
    assert with_templated == 44
    # The invented files have the other slice types. In the loop, the source
    # positions go back.
    kinds = [{s[0] for s in entry["sliced_file"]} for entry in EXTRA_ENTRIES]
    assert kinds == [
        {"literal", "block_start", "block_end", "comment"},
        {"literal", "templated"},
        {"literal", "templated", "block_start", "block_end"},
    ]
    loop = [s[1] for s in EXTRA_ENTRIES[2]["sliced_file"]]
    assert loop != sorted(loop)
    # The Rust test has the same counts.
    rust = OUTPUT_RS.read_text("utf8")
    assert "assert_eq!((templated, unparsable, placeholders), (46, 4, 2));" in rust


def leaves(record: dict, out: list) -> list:
    """The leaves of a parse record with positions: (type, text, start file
    position, end file position)."""
    keys = [key for key in record if key not in POSITION_KEYS]
    assert len(keys) == 1 and tuple(record)[:6] == KEYS
    value = record[keys[0]]
    if isinstance(value, dict):
        leaves(value, out)
    elif isinstance(value, list):
        for child in value:
            leaves(child, out)
    else:
        out.append((keys[0], value, record["start_file_pos"], record["end_file_pos"]))
    return out


# The 3 nodes where sqlfluff gives 2 leaves for one templated slice (a
# format with a width: the fill is a whitespace leaf). The first leaf starts
# 1 after the start of the slice, and the second leaf starts at the start of
# the slice. The 2 leaves end at the end of the slice.
TWO_LEAVES_IN_A_SLICE = [
    "test__templater_python_dot_notation_variables"
    "[SELECT {foo.bar!r:>10}-SELECT   'foobar']",
    "test__templater_python_ignore_templating[SELECT * FROM {foo.bar!r:>10}"
    "-templating-context9-SELECT * FROM    foo_bar-None]",
    "test__templater_python_ignore_templating[SELECT * FROM {foo.bar!a:>10}"
    "-templating-context10-SELECT * FROM    foo_bar-None]",
]


def test_each_record_of_a_templated_file_has_the_position_keys():
    failed = {run: 0 for run in RUNS}
    not_in_order = []
    for entry in TEMPLATED["cases"]:
        for run in RUNS:
            output = entry["runs"][run]
            assert output["exit_code"] in (0, 1)
            failed[run] += output["exit_code"]
            (file,) = json.loads(output["stdout"])
            assert file["filepath"] == positions.CASE_SQL
            found = leaves(file["segments"], [])
            # The leaves are in the order of the source. The exceptions are
            # a template loop, and 2 leaves in one templated slice.
            starts = [leaf[2] for leaf in found]
            if starts != sorted(starts) and entry["case"] != "jinja_loop":
                not_in_order.append((entry["node"].split("::")[1], run))
                (index,) = [
                    i for i in range(1, len(starts)) if starts[i] < starts[i - 1]
                ]
                (templated,) = [s for s in entry["sliced_file"] if s[0] == "templated"]
                first = found[index - 1]
                assert first[0] == "whitespace"
                assert first[2:] == (templated[1] + 1, templated[2])
                assert found[index][2] == templated[1]
                (second,) = [
                    leaf
                    for leaf in found[index:]
                    if leaf[2:] == (templated[1], templated[2])
                ]
                assert second[0] in ("quoted_literal", "naked_identifier")
            assert all(0 <= a <= b <= len(entry["source_str"]) for _, _, a, b in found)
            metas = [
                leaf for leaf in found if leaf[0] in ("indent", "dedent", "placeholder")
            ]
            if run == "meta":
                # The last leaf is the end of the file, at the end of the
                # source text.
                assert found[-1][0] == "end_of_file", entry["node"]
                assert found[-1][2:] == (len(entry["source_str"]),) * 2
            else:
                assert not metas, entry["node"]
    # 4 cases have an unparsable section.
    assert failed == {"meta": 4, "code_only_meta": 4}
    # With -c, the whitespace leaf is not in the record.
    assert not_in_order == [(node, "meta") for node in TWO_LEAVES_IN_A_SLICE]


def test_the_leaf_of_a_templated_slice_has_the_source_range_of_the_slice():
    # The values of the Rust unit test
    # a_leaf_of_a_templated_slice_has_the_source_range_of_the_slice.
    entry = by_node()[COLON_NODE]
    assert entry["sliced_file"] == [
        ["literal", 0, 94, 0, 94],
        ["templated", 94, 102, 94, 96],
        ["literal", 102, 114, 96, 108],
        ["templated", 114, 125, 108, 120],
        ["literal", 125, 138, 120, 133],
    ]
    assert entry["source_str"][94:102] == ":user_id"
    assert entry["source_str"][114:125] == ":start_date"
    (file,) = json.loads(entry["runs"]["meta"]["stdout"])
    found = leaves(file["segments"], [])
    assert len(found) == 39
    assert ("numeric_literal", "42", 94, 102) in found
    assert ("quoted_literal", "'2021-10-01'", 114, 125) in found
    assert set(KEYS) == POSITION_KEYS
    root = [file["segments"][key] for key in KEYS]
    assert root == [1, 1, 0, 5, 13, 138]
    rust = OUTPUT_RS.read_text("utf8")
    assert '("quoted_literal", "\'2021-10-01\'", [4, 48, 114, 4, 59, 125]),' in rust
    assert '("numeric_literal", "42", [4, 28, 94, 4, 36, 102]),' in rust
    assert "const COLON_LEAVES: [(&str, &str, [u64; 6]); 39]" in rust


def test_the_invented_files_give_the_placeholder_segments_and_the_loop():
    # A placeholder segment has its source text as its value, and the range
    # of its tag in the source.
    block, non_ascii, loop = (
        leaves(json.loads(entry["runs"]["meta"]["stdout"])[0]["segments"], [])
        for entry in EXTRA_ENTRIES
    )
    assert [leaf for leaf in block if leaf[0] == "placeholder"] == [
        ("placeholder", "{% if true %}", 8, 21),
        ("placeholder", "{% endif %}", 24, 35),
        ("placeholder", "{# c #}", 43, 50),
    ]
    # The file positions count code points.
    assert ("quoted_literal", "'\u00e9\U0001f600'", 7, 11) in non_ascii
    assert ("quoted_literal", "'\u00fc'", 18, 29) in non_ascii
    # Each pass of the loop has the source range of the same tag.
    assert [leaf for leaf in loop if leaf[2:] == (32, 39)] == [
        ("naked_identifier", "a", 32, 39),
        ("naked_identifier", "b", 32, 39),
    ]
    assert ("placeholder", "{% for c in ['a', 'b'] %}", 7, 32) in loop
    for entry in EXTRA_ENTRIES:
        assert [entry["runs"][run]["exit_code"] for run in RUNS] == [0, 0]
        assert '"placeholder"' not in entry["runs"]["code_only_meta"]["stdout"]


def test_the_rust_test_reads_the_templated_record():
    rust = OUTPUT_RS.read_text("utf8")
    assert f"fn {positions.TEMPLATED_TEST}()" in rust
    assert 'const RECORD: &str = "../../results/S6/positions-templated.json";' in rust
    assert f'const RECORD_KIND: &str = "{positions.TEMPLATED_KIND}";' in rust
    assert f"const CASES: usize = {positions.TEMPLATED_CASES};" in rust
    assert f"const EXTRA_CASES: usize = {len(positions.EXTRA_CASES)};" in rust


# The parse inputs of the dialect benchmarks.


def at(start: int, end: int) -> dict:
    """The position keys of a segment in line 1 of a text."""
    return dict(zip(KEYS, (1, start + 1, start, 1, end + 1, end), strict=True))


def output(tree: dict, exit_code: int = 0) -> SimpleNamespace:
    """The result of a "parse -f json -m" process."""
    stdout = json.dumps([{"filepath": "a.sql", "segments": tree}]) + "\n"
    return SimpleNamespace(returncode=exit_code, stdout=stdout)


def tree(*, end: int = 8, shape: str = "list") -> dict:
    """The record of "SELECT 1\n" with positions (not all segments)."""
    children = [
        {**at(0, 6), "keyword": "SELECT"},
        {**at(6, 6), "indent": ""},
        {**at(6, 7), "whitespace": " "},
        {**at(7, end), "select_clause_element": {**at(7, end), "literal": "1"}},
    ]
    if shape == "empty":
        children = None
    return {**at(0, 9), "file": children}


def test_the_position_keys_are_those_of_the_harness():
    assert positions.POSITION_KEYS == KEYS and set(KEYS) == POSITION_KEYS


def test_the_leaves_of_a_record_have_the_6_position_values():
    assert positions.leaves_of(output(tree()).stdout) == [
        ["keyword", "SELECT", 1, 1, 0, 1, 7, 6],
        ["indent", "", 1, 7, 6, 1, 7, 6],
        ["whitespace", " ", 1, 7, 6, 1, 8, 7],
        ["literal", "1", 1, 8, 7, 1, 9, 8],
    ]
    # A segment with no children has no leaf.
    assert positions.leaves_of(output(tree(shape="empty")).stdout) == []
    bad = [
        "x",
        "[]",
        '[{"filepath": "a.sql"}]',
        '[{"filepath": "a.sql", "segments": null}]',
        '[{"filepath": "a.sql", "segments": {"file": "x"}}]',
        output({**at(0, 1), "file": [{"keyword": "x"}]}).stdout,
        output({**at(0, 1), "file": "x", "other": "y"}).stdout,
        output({"file": "x", **at(0, 1)}).stdout,
        output({**at(0, 1), "file": ["x"]}).stdout,
    ]
    for stdout in bad:
        with pytest.raises(positions.PositionsError):
            positions.leaves_of(stdout)


def test_the_compare_of_the_leaves_passes_for_the_same_output():
    assert positions.compare_leaves("ansi/small", output(tree()), output(tree())) == (
        4,
        [],
    )


def test_the_compare_of_the_leaves_fails_closed():
    want = output(tree())
    count, errors = positions.compare_leaves("ansi/small", output(tree(end=9)), want)
    assert count == 4 and errors == [
        "ansi/small: leaf 3: sqll gives ['literal', '1', 1, 8, 7, 1, 10, 9], "
        "sqlfluff gives ['literal', '1', 1, 8, 7, 1, 9, 8]"
    ]
    fewer = tree()
    del fewer["file"][1]
    assert positions.compare_leaves("ansi/small", output(fewer), want) == (
        4,
        ["ansi/small: sqll gives 3 leaves, not 4"],
    )
    # The same leaves, but another position in a segment that is not a leaf.
    parent = tree()
    parent["end_file_pos"] = 10
    assert positions.compare_leaves("ansi/small", output(parent), want) == (
        4,
        ["ansi/small: the stdout of sqll is not that of sqlfluff"],
    )
    assert positions.compare_leaves("ansi/small", output(tree(), 1), want) == (
        4,
        ["ansi/small: sqll has the exit code 1, sqlfluff has 0"],
    )
    # A record with no position keys (the output of sqll before this task).
    old = output({"file": {"keyword": "SELECT"}})
    count, errors = positions.compare_leaves("ansi/small", old, want)
    assert count == 4 and errors == [
        "ansi/small: sqll: not a record with positions: ['file']"
    ]
    # An output of sqlfluff with no leaf proves nothing.
    empty = output(tree(shape="empty"))
    assert positions.compare_leaves("ansi/small", empty, empty) == (
        0,
        ["ansi/small: the sqlfluff output has no leaf"],
    )
    count, errors = positions.compare_leaves("ansi/small", want, old)
    assert count == 0 and errors[0].startswith("ansi/small: sqlfluff: not a record")


def test_the_bench_inputs_are_the_84_parse_inputs(bench_folder):
    folder, names = bench_folder
    defs = bench_definitions.load()
    assert positions.BENCH_INPUTS == len(names) == 84
    assert names == sorted(name for name in defs["inputs"] if name != "start")
    assert len({name.split("/")[0] for name in names}) == 28
    assert {name.split("/")[1] for name in names} == {"small", "medium", "large"}
    assert all((folder / f"{name}.sql").is_file() for name in names)
    assert positions.bench_argv(folder / "tool", "tsql/large") == [
        str(folder / "tool"),
        "parse",
        "-f",
        "json",
        "-m",
        "--templater",
        "raw",
        "--dialect",
        "tsql",
        "--ignore-local-config",
        "tsql/large.sql",
    ]


@pytest.fixture(scope="module")
def bench_folder(tmp_path_factory):
    folder = tmp_path_factory.mktemp("positions") / "inputs"
    return folder, positions.bench_inputs(folder)


# A fake tool: "parse -f json -m" gives one leaf for each word of the file,
# with its code point positions. The fake with "shift" gives another end
# position in the last leaf of ansi/medium.sql.
FAKE_TOOL = """#!{python}
import json, sys
path = sys.argv[-1]
keys = {keys!r}
text = open(path, encoding="utf8").read()
records, pos = [], 0
for word in text.split():
    start = text.index(word, pos)
    pos = start + len(word)
    at = dict(zip(keys, (1, start + 1, start, 1, pos + 1, pos)))
    records.append(at | {{"raw": word}})
if {shift!r} and path == "ansi/medium.sql":
    records[-1]["end_file_pos"] += 1
tree = dict(zip(keys, (1, 1, 0, 1, len(text) + 1, len(text)))) | {{"file": records}}
print(json.dumps([{{"filepath": path, "segments": tree}}]))
"""


def fake_tool(folder, shift: bool) -> SimpleNamespace:
    """An adapter of the fake tool (its binary and its _run)."""
    path = folder / ("shift" if shift else "same")
    path.write_text(
        FAKE_TOOL.format(python=sys.executable, keys=KEYS, shift=shift), "utf8"
    )
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return SimpleNamespace(binary=path, _run=SqlfluffAdapter()._run)


def test_the_check_of_the_bench_inputs_counts_each_input(tmp_path):
    same, shift = fake_tool(tmp_path, False), fake_tool(tmp_path, True)
    counts, errors = positions.check_bench_inputs(same, same, 4)
    assert errors == [] and counts["inputs"] == counts["equal"] == 84
    assert counts["leaves"] > 84
    # One input with another position in sqll: 83 of 84.
    changed, errors = positions.check_bench_inputs(shift, same, 4)
    assert changed == {**counts, "equal": 83}
    assert len(errors) == 1
    assert errors[0].startswith("ansi/medium: leaf ") and "sqll gives" in errors[0]


# The probe cases of the case runner.

S6_NODES = {node.id: node for node in scope.load_cases().nodes}
PROBES = positions.probe_nodes()


def test_the_probe_nodes_are_s6_cases_with_the_raw_templater():
    assert positions.PROBE_NODES == 3 and len(PROBES) == 4
    assert positions.PROBE_CONFIG == "[sqlfluff]\ndialect = ansi\ntemplater = raw\n"
    for probe in PROBES:
        (case,) = probe.cases
        assert (case.name, case.run, case.cwd) == ("slices", "cli", "tmp")
        assert case.argv == ["parse", "-f", "json", "-m", "case.sql"]
        assert set(case.files) == {".sqlfluff", "case.sql"}
        assert case.files[".sqlfluff"] == positions.PROBE_CONFIG
        assert set(case.checks) == {"exit_code", "source_slices"}
        # With the raw templater, the leaves are the source text, and each
        # position is a count of code points from the start.
        text, pos = case.files["case.sql"], 0
        assert "".join(leaf[0] for leaf in case.checks["source_slices"]) == text
        for raw, start, end in case.checks["source_slices"]:
            assert (start, end) == (pos, pos + len(raw)), probe.id
            pos = end
        assert pos == len(text) > 0
    # The first 3 are the "slices" case of an S6 node: the SQL text, the
    # exit code, and the leaves of the case file. Only the config is
    # different: the templater of the node gives the same text.
    for probe in PROBES[:3]:
        cases = {case.name: case for case in S6_NODES[probe.id].cases}
        templated, slices = cases["templated"], cases["slices"]
        assert templated.checks["templated"] == templated.files["case.sql"]
        assert probe.cases[0].files["case.sql"] == slices.files["case.sql"]
        assert probe.cases[0].checks == slices.checks
        assert "templater = raw" not in slices.files[".sqlfluff"]
    assert [probe.id.split("::")[1] for probe in PROBES[:3]] == [
        "test__templater_raw",
        "test__templater_param_style[no_changes]",
        "test__templater_python_large_file_check",
    ]
    assert [probe.cases[0].checks["exit_code"] for probe in PROBES] == [1, 0, 0, 0]
    # Each other S6 node with the 2 cases has a templater that changes the
    # text, or an empty SQL text.
    others = 0
    for node_id, node in S6_NODES.items():
        cases = {case.name: case for case in node.cases}
        if node_id in {probe.id for probe in PROBES} or "templated" not in cases:
            continue
        sql = cases["templated"].files["case.sql"]
        assert not sql or cases["templated"].checks["templated"] != sql, node_id
        others += 1
    assert others == 48 - 3


def test_the_invented_probe_case_has_text_that_is_not_ascii():
    probe = PROBES[3]
    assert probe.id == "scripts/s6/positions.py::PROBE_EXTRA"
    case = probe.cases[0]
    sql = case.files["case.sql"]
    assert sql == positions.PROBE_EXTRA["sql"]
    assert case.checks["source_slices"] == positions.PROBE_EXTRA["source_slices"]
    # 3 characters with 2, 4, and 2 bytes: a byte offset is not a position.
    assert (len(sql), len(sql.encode("utf8"))) == (34, 39)
    leaves = {leaf[0]: leaf[1:] for leaf in case.checks["source_slices"] if leaf[0]}
    assert leaves["'\u00e9\U0001f600'"] == [7, 11]
    assert leaves["-- \u00fc"] == [22, 26]
    assert case.checks["source_slices"][-1] == ["", 34, 34]


def test_a_changed_probe_has_another_end_in_its_last_leaf():
    for probe in PROBES:
        changed, reason = positions.changed_probe(probe)
        want = probe.cases[0].checks["source_slices"]
        got = changed.cases[0].checks["source_slices"]
        assert got[:-1] == want[:-1]
        assert got[-1] == [want[-1][0], want[-1][1], want[-1][2] + 1]
        assert changed.id == f"{probe.id} (changed)"
        assert reason == f"source_slices[{len(want) - 1}]: the leaf is "


def probe_results(real: dict[int, tuple], false: dict[int, tuple]):
    """A run_nodes of the case runner that gives a pass for each probe node
    and the failure of the changed leaf for each changed node, but for the
    nodes of real and false: {index: (status, reason)}."""

    def run_nodes(nodes, tools, jobs, adapters, known_tools):
        assert known_tools == positions.PROBE_TOOLS and len(nodes) == 8
        assert [node.id for node in nodes[:4]] == [probe.id for probe in PROBES]
        out = {}
        for tool in tools:
            outcomes = []
            for i, node in enumerate(nodes):
                last = len(node.cases[0].checks["source_slices"]) - 1
                status, reason = PASS, ""
                if i >= 4:
                    status = FAIL
                    reason = f"source_slices[{last}]: the leaf is ['', 0, 0]"
                status, reason = (real if i < 4 else false).get(i % 4, (status, reason))
                case = runner.CaseOutcome("slices", status, reason)
                outcomes.append(runner.NodeOutcome(node.id, tool, [case]))
            out[tool] = outcomes
        return out

    return run_nodes


def test_the_probe_check_passes_for_2_tools_that_pass(monkeypatch):
    monkeypatch.setattr(runner, "run_nodes", probe_results({}, {}))
    adapters = {"sqlfluff": None, "sqll": None}
    assert positions.check_probes(adapters, 1) == (
        {"nodes": 4, "passed": {"sqlfluff": 4, "sqll": 4}},
        [],
    )


def test_the_probe_check_fails_closed(monkeypatch):
    adapters = {"sqlfluff": None, "sqll": None}
    # A probe case that fails, or that the tool does not support.
    for status, reason in (
        (FAIL, "source_slices: a leaf has no position (no -m)"),
        (FAIL, "unsupported: templater raw"),
        (ERROR, "RuntimeError: x"),
    ):
        monkeypatch.setattr(
            runner, "run_nodes", probe_results({1: (status, reason)}, {})
        )
        counts, errors = positions.check_probes(adapters, 1)
        assert counts == {"nodes": 4, "passed": {"sqlfluff": 3, "sqll": 3}}
        assert errors == [
            f"probe: {tool}: {PROBES[1].id}: {reason}" for tool in adapters
        ]
    # A changed case that passes, or that fails for another reason: the
    # check "source_slices" did not read the positions of the tool.
    for status, reason in (
        (PASS, ""),
        (FAIL, "exit_code: 2, not 0"),
        (FAIL, "source_slices[0]: the leaf is ['SELECT', 0, 6]"),
        (ERROR, "source_slices[24]: the leaf is ['', 34, 34]"),
    ):
        monkeypatch.setattr(
            runner, "run_nodes", probe_results({}, {3: (status, reason)})
        )
        counts, errors = positions.check_probes(adapters, 1)
        assert counts == {"nodes": 4, "passed": {"sqlfluff": 4, "sqll": 4}}
        assert len(errors) == 2 and all(
            error.startswith(f"probe: {tool}: {PROBES[3].id} (changed): the result is")
            and error.endswith("not a failure of the changed leaf")
            for tool, error in zip(adapters, errors, strict=True)
        )


@needs_sqlfluff
def test_the_pinned_sqlfluff_passes_each_probe_case():
    # The case runner with the real sqlfluff: the leaves of each probe case
    # are those of sqlfluff with the raw templater, and each changed case
    # fails. The CI job build runs the same check for sqlfluff and sqll.
    assert positions.check_probes({"sqlfluff": SqlfluffAdapter()}, 2) == (
        {"nodes": 4, "passed": {"sqlfluff": 4}},
        [],
    )


# The CI job and scripts/verify.


def test_the_build_job_and_scripts_verify_run_the_check():
    command = f"{positions.COMMAND} check"
    ci = yaml.safe_load((REPO_ROOT / ".github/workflows/ci.yml").read_text("utf8"))
    steps = {s.get("name"): s for s in ci["jobs"]["build"]["steps"]}
    names = list(steps)
    step = "Check the source positions of sqll with sqlfluff"
    assert steps[step]["run"] == command
    # After the build and the tree guard, and then the check of the submodule.
    assert names.index("Build sqll") < names.index(step)
    assert names[names.index(step) - 1] == "Check the sqll trees of the S2 parse inputs"
    after = steps[names[names.index(step) + 1]]
    assert after["run"] == 'scripts/check-submodule "after the positions check"'
    check = {c.name: c for c in verify.checks()}["s6-positions"]
    assert check.command == command and check.s6
    assert check.ci == (f"build: {step}",)


def test_the_documents_give_the_new_behavior():
    doc = " ".join((REPO_ROOT / "harness" / "sqll.md").read_text("utf8").split())
    assert "sqll gives no position keys" not in doc
    assert "sqll gives no source positions" not in doc
    assert "## Source positions" in (REPO_ROOT / "harness/sqll.md").read_text("utf8")
    for text in (
        "`start_line_no`, `start_line_pos`, `start_file_pos`, `end_line_no`, "
        "`end_line_pos`, `end_file_pos`",
        "2306 of 2306 with `-m` and 2306 of 2306 with `-c -m`",
        "`results/S6/positions.json`",
        "`results/S6/positions-templated.json`",
        "`results/S6/positions-differences.txt`",
        "scripts/s6/positions.py check",
        "84 of 84 inputs",
        "sqlfluff 4 of 4, sqll 4 of 4",
    ):
        assert text in doc, text
    # The status file gives the task with its pull request and its results.
    status = (REPO_ROOT / "status" / "S6.md").read_text("utf8")
    assert "\n## Source positions\n" in status
    part = " ".join(status.split("\n## Source positions\n")[1].split())
    for text in (
        "84 of 84 inputs, 208483 leaves",
        "| 2306 of 2306 |",
        "| 51 of 51 |",
        "| sqlfluff 4 of 4, sqll 4 of 4 |",
        "results/S3b/speed/S6-T9.json",
    ):
        assert text in part, text
    # The speed numbers of the status file are those of the record.
    speed = json.loads((REPO_ROOT / "results/S3b/speed/S6-T9.json").read_text("utf8"))[
        "summary"
    ]
    counts = speed["slowdowns"]["counts"]
    assert speed["ok"] and speed["exit_code"] == 0
    assert (counts["slower"], counts["same"], counts["failure"]) == (0, 112, 0)
    assert (
        "HEAD / BASE: 112 benchmarks; slower 0, faster 0, same 112, failure 0" in part
    )
    assert f"BASE `{speed['base'][:12]}`" in part
    assert f"HEAD `{speed['head'][:12]}`" in part
    assert re.search(
        r"T9 \(sqll `parse -f json -m` gives[^.]*\) is in review \(PR #\d+\)",
        " ".join(status.split()),
    )
    assert len(TEMPLATED["cases"]) == 51
