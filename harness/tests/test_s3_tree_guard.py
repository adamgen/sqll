"""S3 T14: the S2 tree guard (scripts/s3/tree_guard.py).

The CI job build runs the guard on the sqll build of each pull request. These
tests prove that the record is complete and that the guard fails for a
changed tree, a changed exit code, and a missing or extra input. The record
of the runs with -m is that of S6 T9 (goal of the task: sqll "parse -f json
-m" gives the source position of each leaf, as sqlfluff does; goal of S6,
templater parity: sqll passes 100% of the placeholder and Python
format-string templater fixtures that do not need a Python runtime): "record
--runs meta" changes only the -m records."""

import copy
import importlib.util
import json
import shutil
import stat
import sys
from pathlib import Path

import pytest

from sqll_harness.bench import definitions as bench_definitions
from sqll_harness.paths import REPO_ROOT

_spec = importlib.util.spec_from_file_location(
    "tree_guard", REPO_ROOT / "scripts" / "s3" / "tree_guard.py"
)
tg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tg)

RECORD = json.loads(tg.RECORD_FILE.read_text("utf8"))
DEFS = bench_definitions.load()


def test_the_record_has_each_parse_input_of_the_definitions():
    parse_inputs = {
        name: entry["sha256"]
        for name, entry in DEFS["inputs"].items()
        if name != "start"
    }
    assert len(parse_inputs) == tg.PARSE_INPUTS == 84
    assert {n: e["sha256"] for n, e in RECORD["inputs"].items()} == parse_inputs


def test_the_record_is_that_of_the_reference_build():
    assert RECORD["kind"] == tg.KIND
    assert RECORD["sqlfluff_ref"] == DEFS["sqlfluff_ref"]
    assert RECORD["reference"]["commit"] == tg.REFERENCE_COMMIT
    # T12 changed ported engine files (status/S3.md), so the reference is not
    # "the port with no engine change".
    assert "before any speed change" in RECORD["reference"]["what"]
    assert "no engine change" not in RECORD["reference"]["what"]
    for entry in RECORD["inputs"].values():
        for run in tg.RUNS:
            assert entry[run]["exit_code"] == 0
            assert entry[run]["stderr"] == ""
            assert entry[run]["stdout_bytes"] > 0


def test_the_meta_records_are_those_of_the_build_with_the_positions():
    # The reference build gives no source positions with -m. The -m records
    # are those of the build of S6 T9, and its output with no option is that
    # of the reference (record_meta).
    assert RECORD["format"] == 2
    meta = RECORD["meta_reference"]
    assert meta["what"] == tg.META_REFERENCE_WHAT
    assert "S6 T9" in meta["what"] and "source position" in meta["what"]
    assert set(meta) == {"what", "version", "source_sha256", "binary_sha256"}
    assert meta["source_sha256"] != RECORD["reference"]["source_sha256"]
    assert RECORD["argv"]["meta"][:5] == ["sqll", "parse", "-f", "json", "-m"]
    # With the 6 position keys in each record, the -m output is larger.
    for entry in RECORD["inputs"].values():
        assert entry["meta"]["stdout_bytes"] > 2 * entry["default"]["stdout_bytes"]


def test_sqll_gives_the_bytes_of_sqlfluff_for_each_input_and_run():
    s = RECORD["sqlfluff"]
    assert s["version"] == "sqlfluff, version 4.4.0"
    assert s["compare"] == {
        "default": "the stdout bytes and the exit code",
        "meta": "the stdout bytes and the exit code",
    }
    assert s["argv"][1][:7] == [
        "sqlfluff",
        "parse",
        "-f",
        "json",
        "--templater",
        "raw",
        "--ignore-local-config",
    ]
    assert "-m" in s["argv"][1] and "-m" not in s["argv"][0]
    assert s["default_equal"] == s["meta_equal"] == tg.PARSE_INPUTS
    assert s["not_equal"] == {"default": [], "meta": []}


def test_the_sqlfluff_counts_are_those_of_the_inputs():
    s = RECORD["sqlfluff"]
    rows = RECORD["inputs"].values()
    assert s["default_equal"] == sum(r["sqlfluff"]["default_equal"] for r in rows)
    assert s["meta_equal"] == sum(r["sqlfluff"]["meta_equal"] for r in rows)
    assert all(set(r["sqlfluff"]) == {"default_equal", "meta_equal"} for r in rows)
    assert s["not_equal"]["default"] == [
        n for n, r in RECORD["inputs"].items() if not r["sqlfluff"]["default_equal"]
    ]
    assert s["not_equal"]["meta"] == [
        n for n, r in RECORD["inputs"].items() if not r["sqlfluff"]["meta_equal"]
    ]
    assert s["default_equal"] == len(rows) - len(s["not_equal"]["default"])
    assert s["meta_equal"] == len(rows) - len(s["not_equal"]["meta"])
    assert RECORD["summary"]["sqlfluff_default_equal"] == s["default_equal"]
    assert RECORD["summary"]["sqlfluff_meta_equal"] == s["meta_equal"]


# compare


def observed_of(record):
    return {
        name: {k: v for k, v in entry.items() if k != "sqlfluff"}
        for name, entry in copy.deepcopy(record["inputs"]).items()
    }


def test_the_record_compares_equal_with_itself():
    assert tg.compare(RECORD, observed_of(RECORD)) == []


@pytest.mark.parametrize(
    "key, value",
    [
        ("stdout_sha256", "0" * 64),
        ("stdout_bytes", 1),
        ("exit_code", 1),
        ("stderr", "PRS: x\n"),
    ],
)
def test_a_changed_output_fails(key, value):
    observed = observed_of(RECORD)
    observed["ansi/large"]["meta"][key] = value
    errors = tg.compare(RECORD, observed)
    assert len(errors) == 1
    assert errors[0].startswith(f"ansi/large (meta): {key} is")


def test_a_missing_or_extra_input_fails():
    observed = observed_of(RECORD)
    del observed["tsql/small"]
    observed["tsql/huge"] = observed["tsql/large"]
    errors = tg.compare(RECORD, observed)
    assert "tsql/small: in the record, but not an input" in errors
    assert "tsql/huge: an input, but not in the record" in errors


def test_another_input_fails():
    observed = observed_of(RECORD)
    observed["ansi/small"]["sha256"] = "1" * 64
    assert tg.compare(RECORD, observed) == [
        "ansi/small: the input is not the input of the record"
    ]


def test_a_record_with_fewer_inputs_fails():
    record = copy.deepcopy(RECORD)
    del record["inputs"]["ansi/small"]
    observed = observed_of(record)
    assert tg.compare(record, observed) == ["the record has 83 inputs, not 84"]


# The guard with a binary: a fake sqll prints a tree of each input. A record
# of the fake passes; a fake that changes one tree fails.

FAKE = """#!{python}
import json, sys
args = sys.argv[1:]
if args == ["version", "--build"]:
    print(json.dumps({{"version": {meta!r}, "source_sha256": "s" * 64}}))
    sys.exit(0)
if args == ["--version"]:
    print("sqlfluff, version fake")
    sys.exit(0)
path = args[-1]
leaves = open(path, encoding="utf8").read().split()
if {mutate!r} and path == "ansi/medium.sql":
    leaves[3] = leaves[3] + "x"
meta = [{meta!r}] if "-m" in args else []
tree = {{"file": [{{"raw": leaf}} for leaf in leaves] + meta}}
print(json.dumps([{{"filepath": path, "segments": tree}}]))
"""


def fake(tmp_path: Path, mutate: bool, meta: str = "-m") -> Path:
    """A fake sqll (and sqlfluff). meta is the segment that -m adds."""
    path = tmp_path / (("mutated" if mutate else "fake") + meta)
    text = FAKE.format(python=sys.executable, mutate=mutate, meta=meta)
    path.write_text(text, "utf8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    folder = tmp_path_factory.mktemp("guard") / "inputs"
    return folder, tg.build_inputs(folder)


def test_the_guard_passes_for_the_same_trees_and_fails_for_a_changed_tree(
    inputs, tmp_path
):
    folder, digests = inputs
    observed, _ = tg.observe(fake(tmp_path, False), folder, digests)
    record = {"kind": tg.KIND, "inputs": observed}
    assert tg.guard(fake(tmp_path, False), record, folder) == []
    errors = tg.guard(fake(tmp_path, True), record, folder)
    assert {e.split(":")[0] for e in errors} == {
        "ansi/medium (default)",
        "ansi/medium (meta)",
    }
    assert sum("stdout_sha256" in e for e in errors) == 2


# "record --runs meta": only the -m records change.


def old_record(folder: Path, digests: dict, binary: Path) -> dict:
    """A record of the binary, with the head of the committed record."""
    observed, _ = tg.observe(binary, folder, digests)
    for entry in observed.values():
        entry["sqlfluff"] = {"default_equal": True, "meta_tree_equal": True}
    return {**{key: RECORD[key] for key in tg.HEAD_KEYS}, "inputs": observed}


def sqlfluff_python(tmp_path: Path, binary: Path) -> Path:
    """The Python path of a tool venv where "sqlfluff" is the binary."""
    folder = tmp_path / "venv" / "bin"
    folder.mkdir(parents=True)
    shutil.copy(binary, folder / "sqlfluff")
    return folder / "python"


def test_record_meta_changes_only_the_meta_records(inputs, tmp_path):
    folder, digests = inputs
    old = old_record(folder, digests, fake(tmp_path, False))
    # A build that gives another -m output, and the same output with no
    # option. The fake sqlfluff gives the same -m output.
    new_binary = fake(tmp_path, False, meta="positions")
    python = sqlfluff_python(tmp_path, new_binary)
    record = tg.record_meta(copy.deepcopy(old), new_binary, folder, python)
    assert list(record["inputs"]) == list(old["inputs"])
    for name, entry in record["inputs"].items():
        assert entry["sha256"] == old["inputs"][name]["sha256"]
        assert entry["default"] == old["inputs"][name]["default"]
        assert entry["meta"] != old["inputs"][name]["meta"]
        assert entry["sqlfluff"] == {"default_equal": True, "meta_equal": True}
    for key in ("kind", "task", "about", "sqlfluff_ref", "reference"):
        assert record[key] == old[key]
    assert record["format"] == 2
    assert record["meta_reference"] == {
        "what": tg.META_REFERENCE_WHAT,
        "version": "positions",
        "source_sha256": "s" * 64,
        "binary_sha256": tg.sha256(new_binary.read_bytes()),
    }
    assert record["summary"] == {
        "inputs": 84,
        "exit_code_0": {"default": 84, "meta": 84},
        "sqlfluff_default_equal": 84,
        "sqlfluff_meta_equal": 84,
    }
    assert record["sqlfluff"]["version"] == "sqlfluff, version fake"
    assert record["sqlfluff"]["not_equal"] == {"default": [], "meta": []}
    # The new record passes for the new build. The old build fails in each
    # -m run, and only there.
    observed, _ = tg.observe(new_binary, folder, digests)
    assert tg.compare(record, observed) == []
    errors = tg.compare(record, observed_of(old))
    assert {e.split(":")[0].split(" ", 1)[1] for e in errors} == {"(meta)"}
    assert {e.split(" ")[0] for e in errors} == set(digests)


def test_record_meta_records_where_sqlfluff_gives_another_output(inputs, tmp_path):
    folder, digests = inputs
    old = old_record(folder, digests, fake(tmp_path, False))
    new_binary = fake(tmp_path, False, meta="positions")
    # This sqlfluff gives another -m output for each input.
    python = sqlfluff_python(tmp_path, fake(tmp_path, False, meta="other"))
    record = tg.record_meta(old, new_binary, folder, python)
    assert record["summary"]["sqlfluff_meta_equal"] == 0
    assert record["summary"]["sqlfluff_default_equal"] == 84
    assert record["sqlfluff"]["not_equal"] == {"default": [], "meta": list(digests)}
    assert not any(e["sqlfluff"]["meta_equal"] for e in record["inputs"].values())


def test_record_meta_fails_for_another_output_with_no_option(inputs, tmp_path):
    folder, digests = inputs
    old = old_record(folder, digests, fake(tmp_path, False))
    mutated = fake(tmp_path, True, meta="positions")
    python = sqlfluff_python(tmp_path, mutated)
    with pytest.raises(tg.GuardError) as exc:
        tg.record_meta(old, mutated, folder, python)
    assert "does not give the records of the runs with no option" in str(exc.value)
    assert "ansi/medium (default): stdout_sha256" in str(exc.value)
    assert "(meta)" not in str(exc.value)
