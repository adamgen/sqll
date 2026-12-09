#!/usr/bin/env python3
"""The source positions of "sqll parse -f json -m", compared with sqlfluff.

T9 (goal of the task: sqll "parse -f json -m" gives the source position of
each leaf, as sqlfluff does) of S6 (templater parity: sqll passes 100% of the
placeholder and Python format-string templater fixtures that do not need a
Python runtime).

With -m, "sqlfluff parse -f json" gives the meta segments and the 6 source
position keys of each segment. This script compares the stdout bytes and the
exit code of sqll with those of the pinned sqlfluff, for 4 sets:

1. The dialect fixtures: each SQL file of the dialects suite (2306), with
   the runs "meta" (-m) and "code_only_meta" (-c -m). The argv is that of
   the adapters: --templater raw --dialect D --ignore-local-config, and the
   config of the case as a --config file. The record RECORD_FILE has the
   exit code and the sha256 and size of the stdout of sqlfluff for each
   run. DIFFERENCES_FILE lists each run where sqll gives another output,
   with its reason: "<dialect>/<file>.sql <run>: <reason>".
2. The templated files: each case of the S6 case files that runs
   "parse -f json -m" (48). sqll has no placeholder or python templater
   before T6 and T8, so the record TEMPLATED_FILE has the templated file
   that the templater of sqlfluff gives for the case (the texts and the
   slices), and the exit code and the stdout of sqlfluff for the 2 runs.
   The Rust unit test TEMPLATED_TEST (crates/sqll_cli/src/parse/output.rs)
   parses each templated file with sqll and compares the output. The record
   also has the invented files EXTRA_CASES, with the jinja templater of
   sqlfluff: they give the segments that the 48 cases do not have (a
   placeholder segment, a template loop, and a templated slice after
   characters that are not ASCII).
3. The parse inputs of the dialect benchmarks (84: the small, medium, and
   large input of each dialect; harness/bench.md, "Inputs"), with the raw
   templater and -m. There is no record: each check runs sqll and sqlfluff
   on each input and compares the 6 position values of each leaf (and the
   stdout bytes and the exit code).
4. The probe cases of the case runner (PROBE_EXTRA, probe_nodes): the
   "slices" case of each node of the S6 case files whose templater changes
   no text and whose SQL text is not empty (3 nodes), with the raw templater
   in place of the templater of the node, and one invented case with text
   that is not ASCII. The case runner
   (sqll_harness.s7_tests.runner) runs each case for sqlfluff and for sqll:
   the check "source_slices" must pass for the 2 tools. Thus the only
   reason that an S6 node fails for sqll is its templater. A case with one
   changed position must fail for the 2 tools.

Commands (run them with the harness Python from the repository root):

    flock /tmp/sqll-machine.lock uv run --frozen --project harness python scripts/s6/positions.py record [--templated-only] [--jobs N]
    uv run --frozen --project harness python scripts/s6/positions.py check [--sqlfluff none|sample|all] [--jobs N]

"record" runs sqlfluff on each input (4612 and 102 runs; a long run), then
sqll on each dialect fixture, and writes the 2 records. It does not write
DIFFERENCES_FILE: a person or an agent writes each reason. With
--templated-only, it runs only sqlfluff on the templated files (102 runs)
and writes only TEMPLATED_FILE; it needs no sqll build.

"check" (CI job build, scripts/verify) runs sqll on each dialect
fixture and compares it with RECORD_FILE. It fails closed: on a binary that
is not a fresh build of the worktree, on an input that is not the input of
the record, on a difference with no reason in DIFFERENCES_FILE, on a
reason for a run with no difference, and on a summary that is not that of
the record. It makes the templated record again and fails if it is not
TEMPLATED_FILE. Then it runs the 2 tools on the parse inputs of the dialect
benchmarks (set 3) and the probe cases (set 4). --sqlfluff: "sample" (the
default) also runs sqlfluff again on each fixture number SAMPLE_STEP * n and
compares it with RECORD_FILE; "all" does that for each fixture (the full run
again); "none" runs no sqlfluff on the dialect fixtures.

Each process is a run of the sqll or sqlfluff adapter of the harness (the
environment of isolated_env: no user config, and the strict mode of sqll).

Exit code: 0 pass, 1 a difference, 2 a usage or setup error.
"""

import argparse
import copy
import hashlib
import json
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results" / "S6"
RECORD_FILE = RESULTS / "positions.json"
TEMPLATED_FILE = RESULTS / "positions-templated.json"
DIFFERENCES_FILE = RESULTS / "positions-differences.txt"
TEMPLATED_TEST = "each_templated_file_gives_the_output_of_sqlfluff"
KIND = "sqll-s6-positions"
TEMPLATED_KIND = "sqll-s6-positions-templated"
FORMAT = 1
COMMAND = "uv run --frozen --project harness python scripts/s6/positions.py"
# The runs of each input, with the options that they add to "parse -f json".
RUNS = {"meta": ["-m"], "code_only_meta": ["-c", "-m"]}
FIXTURES = 2306
TEMPLATED_CASES = 48
# Invented files with the jinja templater of sqlfluff, for the segments that
# the placeholder and python templaters do not give: a placeholder segment (a
# block tag or a comment: a slice with no templated text), a template loop
# (the source positions go back), and a templated slice after characters
# that are not ASCII. sqll does not run the Jinja templater: the Rust test
# parses the templated file that sqlfluff gives.
EXTRA_CONFIG = "[sqlfluff]\ndialect = ansi\ntemplater = jinja\n"
EXTRA_CASES = {
    "jinja_block": "SELECT a{% if true %}, b{% endif %}\nFROM t {# c #}\n",
    "jinja_non_ascii": (
        "SELECT '\u00e9\U0001f600' AS a, {{ \"'\u00fc'\" }} AS b -- \u00fc\nFROM t\n"
    ),
    "jinja_loop": "SELECT {% for c in ['a', 'b'] %}{{ c }}, {% endfor %}1\n",
}
# "check --sqlfluff sample" runs sqlfluff again on each fixture number
# SAMPLE_STEP * n (65 fixtures).
SAMPLE_STEP = 36
SQLFLUFF_MODES = ("none", "sample", "all")
# The file name of the SQL file of a case with a templated file.
CASE_SQL = "case.sql"
# The position keys of a record, in the order of sqlfluff.
POSITION_KEYS = (
    "start_line_no",
    "start_line_pos",
    "start_file_pos",
    "end_line_no",
    "end_line_pos",
    "end_file_pos",
)
# The parse inputs of the dialect benchmarks: 3 sizes for each of 28 dialects.
BENCH_INPUTS = 84
# The probe cases of the case runner: the config with the raw templater, the
# number of S6 nodes whose templater changes no text, and the invented case.
# Its leaves are those of "sqlfluff parse -f json -m" (4.4.0): [text, start
# file position, end file position], in code points. "\u00e9" has 2 bytes in
# UTF-8, "\U0001f600" has 4, and "\u00fc" has 2.
PROBE_CONFIG = "[sqlfluff]\ndialect = ansi\ntemplater = raw\n"
PROBE_NODES = 3
PROBE_EXTRA = {
    "sql": "SELECT '\u00e9\U0001f600' AS a,\n  b -- \u00fc\nFROM t\n",
    "source_slices": [
        ["SELECT", 0, 6],
        ["", 6, 6],
        [" ", 6, 7],
        ["'\u00e9\U0001f600'", 7, 11],
        [" ", 11, 12],
        ["", 12, 12],
        ["AS", 12, 14],
        [" ", 14, 15],
        ["a", 15, 16],
        ["", 16, 16],
        [",", 16, 17],
        ["\n", 17, 18],
        ["  ", 18, 20],
        ["b", 20, 21],
        ["", 21, 21],
        [" ", 21, 22],
        ["-- \u00fc", 22, 26],
        ["\n", 26, 27],
        ["FROM", 27, 31],
        [" ", 31, 32],
        ["", 32, 32],
        ["t", 32, 33],
        ["", 33, 33],
        ["\n", 33, 34],
        ["", 34, 34],
    ],
}
PROBE_TOOLS = ("sqlfluff", "sqll")


class PositionsError(Exception):
    """The script cannot run: a setup or input error."""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def dumps(data) -> str:
    return json.dumps(data, indent=1, ensure_ascii=False) + "\n"


# The dialect fixtures.


def fixtures() -> list:
    """The cases of the dialects suite, one for each SQL file."""
    from sqll_harness.paths import SQLFLUFF_ROOT
    from sqll_harness.suites import dialects

    by_sql = {}
    for case in dialects.discover(SQLFLUFF_ROOT):
        by_sql.setdefault(case.sql, case)
    cases = [by_sql[sql] for sql in sorted(by_sql)]
    if len(cases) != FIXTURES:
        raise PositionsError(f"{len(cases)} dialect fixtures, not {FIXTURES}")
    return cases


def fixture_name(case) -> str:
    return f"{case.dialect}/{case.sql.name}"


def parse_argv(binary: Path, case, run: str, config: Path | None) -> list[str]:
    """The argv of the parse of a dialect fixture, as the adapters give it."""
    argv = [str(binary), "parse", "-f", "json", *RUNS[run]]
    argv += ["--templater", "raw", "--dialect", case.dialect, "--ignore-local-config"]
    if config is not None:
        argv += ["--config", str(config)]
    return [*argv, str(case.sql)]


def run_fixture(adapter, case, scratch: Path) -> dict[str, dict]:
    """The exit code and the stdout (sha256 and size) of each run of a tool
    on a dialect fixture."""
    from sqll_harness.adapters.sqlfluff import CONFIG_NAME, sqlfluff_toml
    from sqll_harness.paths import SQLFLUFF_ROOT

    config = None
    if case.extra_config:
        folder = scratch / fixture_name(case).replace("/", "-")
        folder.mkdir(exist_ok=True)
        config = folder / CONFIG_NAME
        config.write_text(sqlfluff_toml(case.extra_config), encoding="utf8")
    out = {}
    for run in RUNS:
        proc = adapter._run(
            parse_argv(adapter.binary, case, run, config), SQLFLUFF_ROOT
        )
        stdout = proc.stdout.encode("utf8")
        out[run] = {
            "exit_code": proc.returncode,
            "stdout_sha256": sha256(stdout),
            "stdout_bytes": len(stdout),
        }
    return out


def run_fixtures(adapter, cases: list, jobs: int, what: str) -> dict[str, dict]:
    """{fixture name: the result of each run} of a tool for the cases."""
    with tempfile.TemporaryDirectory(prefix="sqll-positions-") as tmp:
        scratch = Path(tmp)
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            results = pool.map(lambda c: run_fixture(adapter, c, scratch), cases)
            out = {}
            for n, (case, result) in enumerate(zip(cases, results, strict=True), 1):
                out[fixture_name(case)] = result
                if n % 200 == 0 or n == len(cases):
                    print(f"positions: {what}: {n} of {len(cases)}", flush=True)
    return out


def input_hashes(cases: list) -> dict[str, str]:
    from sqll_harness.paths import SQLFLUFF_ROOT

    return {
        fixture_name(c): sha256((SQLFLUFF_ROOT / c.sql).read_bytes()) for c in cases
    }


def differences(want: dict[str, dict], got: dict[str, dict]) -> list[str]:
    """Each "<fixture> <run>" where the result is not the wanted result."""
    return [
        f"{name} {run}"
        for name in sorted(want)
        for run in RUNS
        if got[name][run] != want[name][run]
    ]


def read_reasons(path: Path = DIFFERENCES_FILE) -> dict[str, str]:
    """{"<fixture> <run>": reason} of the list of differences. A line that
    is empty or starts with "#" is a comment."""
    out = {}
    for number, line in enumerate(path.read_text("utf8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        key, sep, reason = line.partition(": ")
        name, _, run = key.partition(" ")
        if not sep or not reason.strip() or run not in RUNS or key in out:
            raise PositionsError(f"{path.name}, line {number}: not a difference line")
        out[key] = reason.strip()
    return out


def summary(sqlfluff: dict[str, dict], different: list[str]) -> dict:
    codes = {run: {} for run in RUNS}
    for result in sqlfluff.values():
        for run in RUNS:
            code = str(result[run]["exit_code"])
            codes[run][code] = codes[run].get(code, 0) + 1
    return {
        "fixtures": len(sqlfluff),
        "runs": len(sqlfluff) * len(RUNS),
        "sqlfluff_exit_codes": {r: dict(sorted(c.items())) for r, c in codes.items()},
        "sqll_equal": {
            run: len(sqlfluff) - sum(d.endswith(f" {run}") for d in different)
            for run in RUNS
        },
        "sqll_different": different,
    }


def make_record(sqlfluff: dict[str, dict], sqll: dict[str, dict], cases: list) -> dict:
    from sqll_harness.paths import SQLFLUFF_ROOT, sqlfluff_ref

    hashes = input_hashes(cases)
    return {
        "kind": KIND,
        "format": FORMAT,
        "task": "T9",
        "about": (
            'The output of "sqlfluff parse -f json" with -m, and with -c and -m, '
            "for each dialect fixture: the exit code, and the sha256 and the "
            "size of the stdout. scripts/s6/positions.py check compares the "
            "output of sqll with it (stdout bytes and exit code). sqll_different "
            "lists each run where sqll gives another output; each needs a reason "
            "in results/S6/positions-differences.txt."
        ),
        "command": f"{COMMAND} record",
        "sqlfluff": {
            "version": sqlfluff_version(),
            "commit": sqlfluff_ref(SQLFLUFF_ROOT),
        },
        "argv": {
            run: [
                "parse",
                "-f",
                "json",
                *options,
                "--templater",
                "raw",
                "--dialect",
                "D",
                "--ignore-local-config",
                "[--config FILE]",
                "test/fixtures/dialects/D/NAME.sql",
            ]
            for run, options in RUNS.items()
        },
        "cwd": "third_party/sqlfluff",
        "summary": summary(sqlfluff, differences(sqlfluff, sqll)),
        "fixtures": {
            name: {"sha256": hashes[name], **sqlfluff[name]} for name in sqlfluff
        },
    }


def sqlfluff_version() -> str:
    from sqll_harness.adapters.sqlfluff import SqlfluffAdapter

    return SqlfluffAdapter().version()


def check_record(record: dict, cases: list) -> list[str]:
    """The errors of a record that is not the record of the fixtures and of
    the pinned sqlfluff."""
    from sqll_harness.paths import SQLFLUFF_ROOT, sqlfluff_ref

    errors = []
    if record.get("kind") != KIND or record.get("format") != FORMAT:
        return [f"the record is not a {KIND} record of format {FORMAT}"]
    pin = {"version": sqlfluff_version(), "commit": sqlfluff_ref(SQLFLUFF_ROOT)}
    if record.get("sqlfluff") != pin:
        errors.append(f"the record is of sqlfluff {record.get('sqlfluff')}, not {pin}")
    hashes = input_hashes(cases)
    recorded = record.get("fixtures", {})
    for name in sorted(set(recorded) - set(hashes)):
        errors.append(f"{name}: in the record, but not a fixture")
    for name in sorted(set(hashes) - set(recorded)):
        errors.append(f"{name}: a fixture, but not in the record")
    for name in sorted(set(hashes) & set(recorded)):
        if recorded[name].get("sha256") != hashes[name]:
            errors.append(f"{name}: the fixture is not the input of the record")
    return errors


def compare(record: dict, sqll: dict[str, dict], reasons: dict[str, str]) -> list[str]:
    """The errors of the sqll results against the record and the reasons."""
    want = {
        name: {run: entry[run] for run in RUNS}
        for name, entry in record["fixtures"].items()
    }
    different = differences(want, sqll)
    errors = []
    for key in different:
        if key not in reasons:
            name, run = key.split(" ")
            errors.append(
                f"{key}: sqll gives {sqll[name][run]}, sqlfluff gave "
                f"{want[name][run]}; the difference has no reason in "
                f"{DIFFERENCES_FILE.name}"
            )
    for key in sorted(set(reasons) - set(different)):
        errors.append(f"{key}: a reason in {DIFFERENCES_FILE.name}, but no difference")
    if record.get("summary") != summary(want, different):
        errors.append("the summary of the record is not the summary of this run")
    return errors


def sample(cases: list, mode: str) -> list:
    if mode == "all":
        return cases
    return cases[::SAMPLE_STEP] if mode == "sample" else []


def compare_sqlfluff(record: dict, again: dict[str, dict]) -> list[str]:
    """The errors of a new sqlfluff run against the record."""
    return [
        f"{name} {run}: sqlfluff gives {result[run]}, the record has "
        f"{record['fixtures'][name][run]}"
        for name, result in again.items()
        for run in RUNS
        if result[run] != record["fixtures"][name][run]
    ]


# The templated files.


def templated_cases() -> list[dict]:
    """Each case of the S6 case files that runs "parse -f json -m" (its
    node, its case name, and its files), then the invented files."""
    from sqll_harness.s6 import scope

    out = []
    for node in scope.load_cases().nodes:
        for case in node.cases:
            if case.run != "cli" or "-m" not in case.argv:
                continue
            if case.argv != ["parse", "-f", "json", "-m", CASE_SQL]:
                raise PositionsError(f"{node.id}: the argv {case.argv}")
            if case.cwd != "tmp" or case.stdin is not None:
                raise PositionsError(f"{node.id}: not a case of files in a folder")
            out.append({"node": node.id, "case": case.name, "files": case.files})
    if len(out) != TEMPLATED_CASES:
        raise PositionsError(f"{len(out)} cases with -m, not {TEMPLATED_CASES}")
    for name, sql in EXTRA_CASES.items():
        files = {".sqlfluff": EXTRA_CONFIG, CASE_SQL: sql}
        node = f"scripts/s6/positions.py::EXTRA_CASES[{name}]"
        out.append({"node": node, "case": name, "files": files})
    return out


def write_files(folder: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        path = folder / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf8"))


def dump_templated(cases_file: str) -> list[dict]:
    """The templated file of each case, with the sqlfluff Python (the "dump"
    command): the file that "sqlfluff parse" parses for CASE_SQL in the
    folder of the case. Offsets are code points."""
    from sqlfluff.core import FluffConfig, Linter

    out = []
    for case in json.loads(Path(cases_file).read_text("utf8")):
        with tempfile.TemporaryDirectory(prefix="sqll-positions-") as tmp:
            write_files(Path(tmp), case["files"])
            os.chdir(tmp)
            try:
                config = FluffConfig.from_root()
                parsed = next(iter(Linter(config=config).parse_path(CASE_SQL)))
            finally:
                os.chdir("/")
        variant = parsed.root_variant()
        if variant is None or variant.tree is None:
            raise PositionsError(f"{case['node']}: sqlfluff gives no parse tree")
        tf = variant.templated_file
        out.append(
            {
                "dialect": config.get("dialect"),
                "templater": config.get("templater"),
                "source_str": tf.source_str,
                "templated_str": tf.templated_str,
                "sliced_file": [
                    [s.slice_type, s.source_slice.start, s.source_slice.stop]
                    + [s.templated_slice.start, s.templated_slice.stop]
                    for s in tf.sliced_file
                ],
                "raw_sliced": [
                    [r.slice_type, r.source_idx, r.block_idx, r.tag]
                    for r in tf.raw_sliced
                ],
            }
        )
    return out


def make_templated(jobs: int) -> dict:
    """The templated record: the templated file of sqlfluff and the output
    of "sqlfluff parse" for each case with -m."""
    from sqll_harness.adapters.sqlfluff import SqlfluffAdapter
    from sqll_harness.paths import SQLFLUFF_ROOT, sqlfluff_ref

    adapter = SqlfluffAdapter()
    cases = templated_cases()
    with tempfile.TemporaryDirectory(prefix="sqll-positions-") as tmp:
        cases_file = Path(tmp) / "cases.json"
        cases_file.write_text(json.dumps(cases), encoding="utf8")
        python = adapter.venv / "bin" / "python"
        argv = [str(python), "-I", "-B", str(Path(__file__).resolve())]
        proc = adapter._run([*argv, "dump", str(cases_file)], ROOT)
        if proc.returncode != 0:
            raise PositionsError(
                f"dump: exit code {proc.returncode}\n{proc.stderr[-4000:]}"
            )
        files = json.loads(proc.stdout)

        def runs(case: dict) -> dict:
            folder = Path(tmp) / str(cases.index(case))
            write_files(folder, case["files"])
            out = {}
            for run, options in RUNS.items():
                argv = [str(adapter.binary), "parse", "-f", "json", *options, CASE_SQL]
                proc = adapter._run(argv, folder)
                out[run] = {"exit_code": proc.returncode, "stdout": proc.stdout}
            return out

        with ThreadPoolExecutor(max_workers=jobs) as pool:
            outputs = list(pool.map(runs, cases))
    entries = []
    for case, file, output in zip(cases, files, outputs, strict=True):
        if file["source_str"] != case["files"][CASE_SQL]:
            raise PositionsError(f"{case['node']}: the source text is not the file")
        entries.append(
            {"node": case["node"], "case": case["case"], **file, "runs": output}
        )
    print(f"positions: the templated files of {len(entries)} cases", flush=True)
    return {
        "kind": TEMPLATED_KIND,
        "format": FORMAT,
        "task": "T9",
        "about": (
            'Each case of the S6 case files that runs "parse -f json -m", and '
            "each invented file of EXTRA_CASES of scripts/s6/positions.py (the "
            "jinja templater of sqlfluff: placeholder segments, a template loop, "
            "and text that is not ASCII): the "
            "templated file that the templater of the pinned sqlfluff gives for "
            "case.sql (source_str, templated_str, sliced_file: [slice type, "
            "source start, source stop, templated start, templated stop], "
            "raw_sliced: [slice type, source index, block index, tag]; offsets "
            'are code points), and the exit code and the stdout of "sqlfluff '
            'parse -f json -m case.sql" (meta) and of "sqlfluff parse -f json -c '
            '-m case.sql" (code_only_meta) in the folder of the case. The texts '
            "of the S6 cases are those of the sqlfluff tests (MIT; "
            "THIRD_PARTY.md). The Rust "
            f"unit test {TEMPLATED_TEST} of crates/sqll_cli/src/parse/output.rs "
            "parses each templated file with sqll and compares its output."
        ),
        "command": f"{COMMAND} record",
        "sqlfluff": {
            "version": adapter.version(),
            "commit": sqlfluff_ref(SQLFLUFF_ROOT),
        },
        "argv": {
            run: ["parse", "-f", "json", *options, CASE_SQL]
            for run, options in RUNS.items()
        },
        "cases": entries,
    }


# The parse inputs of the dialect benchmarks.


def leaves(record, out: list) -> list:
    """The leaves of a parse record with positions, in order: [type, text,
    the 6 position values]. A record has the 6 position keys and the key of
    one segment. The value of a leaf is its text. PositionsError for another
    record."""
    if not isinstance(record, dict):
        raise PositionsError(f"the parse tree has the item {record!r:.80}")
    keys = [key for key in record if key not in POSITION_KEYS]
    if tuple(record)[:6] != POSITION_KEYS or len(keys) != 1:
        raise PositionsError(f"not a record with positions: {list(record)}")
    value = record[keys[0]]
    if isinstance(value, str):
        out.append([keys[0], value, *(record[key] for key in POSITION_KEYS)])
    elif isinstance(value, list):
        for child in value:
            leaves(child, out)
    elif value is not None:
        leaves(value, out)
    return out


def leaves_of(stdout: str) -> list:
    """The leaves of the one file of a "parse -f json -m" output."""
    try:
        (file,) = json.loads(stdout)
        segments = file["segments"]
    except (ValueError, TypeError, KeyError) as exc:
        raise PositionsError("not the parse JSON output of 1 file") from exc
    return leaves(segments, [])


def bench_inputs(folder: Path) -> list[str]:
    """Build the inputs of the dialect benchmarks into folder (checked with
    the definitions). Return the name of each parse input
    ("<dialect>/<size>")."""
    from sqll_harness.bench import definitions
    from sqll_harness.bench import run as bench_run
    from sqll_harness.bench.inputs import SIZES
    from sqll_harness.paths import SQLFLUFF_ROOT

    defs = definitions.load()
    try:
        bench_run.build_inputs(SQLFLUFF_ROOT, defs, folder)
    except bench_run.RunError as exc:
        raise PositionsError(str(exc)) from None
    names = sorted(name for name in defs["inputs"] if name.split("/")[-1] in SIZES)
    if len(names) != BENCH_INPUTS:
        raise PositionsError(f"{len(names)} parse inputs, not {BENCH_INPUTS}")
    return names


def bench_argv(binary: Path, name: str) -> list[str]:
    """The argv of the parse of a benchmark input, with the raw templater."""
    argv = [str(binary), "parse", "-f", "json", *RUNS["meta"], "--templater", "raw"]
    argv += ["--dialect", name.split("/")[0], "--ignore-local-config"]
    return [*argv, f"{name}.sql"]


def compare_leaves(name: str, sqll, sqlfluff) -> tuple[int, list[str]]:
    """The number of leaves of the sqlfluff output of an input, and the
    errors of the sqll output against it: the position values of each leaf,
    then the stdout and the exit code. sqll and sqlfluff are the results of
    the 2 processes (returncode, stdout)."""
    try:
        want = leaves_of(sqlfluff.stdout)
    except PositionsError as exc:
        return 0, [f"{name}: sqlfluff: {exc}"]
    if not want:
        return 0, [f"{name}: the sqlfluff output has no leaf"]
    try:
        got = leaves_of(sqll.stdout)
    except PositionsError as exc:
        return len(want), [f"{name}: sqll: {exc}"]
    if len(got) != len(want):
        return len(want), [f"{name}: sqll gives {len(got)} leaves, not {len(want)}"]
    for i, (g, w) in enumerate(zip(got, want, strict=True)):
        if g != w:
            return len(want), [f"{name}: leaf {i}: sqll gives {g}, sqlfluff gives {w}"]
    errors = []
    if sqll.returncode != sqlfluff.returncode:
        errors.append(
            f"{name}: sqll has the exit code {sqll.returncode}, sqlfluff has "
            f"{sqlfluff.returncode}"
        )
    if sqll.stdout != sqlfluff.stdout:
        errors.append(f"{name}: the stdout of sqll is not that of sqlfluff")
    return len(want), errors


def check_bench_inputs(sqll, sqlfluff, jobs: int) -> tuple[dict, list[str]]:
    """Run the 2 tools on each parse input of the dialect benchmarks with -m.
    Return the counts (the inputs, the inputs where each leaf of sqll has
    the position values of sqlfluff, and the leaves) and the errors."""
    with tempfile.TemporaryDirectory(prefix="sqll-positions-") as tmp:
        folder = Path(tmp) / "inputs"
        names = bench_inputs(folder)

        def one(name: str) -> tuple[int, list[str]]:
            procs = [
                tool._run(bench_argv(tool.binary, name), folder)
                for tool in (sqll, sqlfluff)
            ]
            return compare_leaves(name, *procs)

        with ThreadPoolExecutor(max_workers=jobs) as pool:
            results = list(pool.map(one, names))
    errors = [error for _, found in results for error in found]
    counts = {
        "inputs": len(names),
        "equal": sum(not found for _, found in results),
        "leaves": sum(count for count, _ in results),
    }
    return counts, errors


# The probe cases of the case runner.


def probe_nodes() -> list:
    """The probe nodes: for each node of the S6 case files whose templater
    changes no text (the check "templated" of its case "templated" is its
    SQL text), its case "slices" with the raw templater in place of the
    templater of the node; then the invented case PROBE_EXTRA. A node with
    an empty SQL text is not a probe: for an empty file, sqlfluff gives a
    placeholder segment with the raw templater (one slice with no text) and
    none with the python templater (no slice)."""
    from sqll_harness.s6 import scope
    from sqll_harness.s7_tests.caseformat import Case, Node

    def probe(node_id: str, sql: str, exit_code: int, slices: list) -> Node:
        case = Case(
            name="slices",
            run="cli",
            argv=["parse", "-f", "json", "-m", CASE_SQL],
            cwd="tmp",
            files={".sqlfluff": PROBE_CONFIG, CASE_SQL: sql},
            checks={"exit_code": exit_code, "source_slices": slices},
        )
        return Node(node_id, "probe", "scripts/s6/positions.py", [case])

    out = []
    for node in scope.load_cases().nodes:
        cases = {case.name: case for case in node.cases}
        templated, slices = cases.get("templated"), cases.get("slices")
        if templated is None or slices is None:
            continue
        sql = templated.files[CASE_SQL]
        if not sql or templated.checks.get("templated") != sql:
            continue
        if slices.files[CASE_SQL] != sql or "source_slices" not in slices.checks:
            raise PositionsError(f"{node.id}: not a case with source slices")
        checks = slices.checks
        out.append(probe(node.id, sql, checks["exit_code"], checks["source_slices"]))
    if len(out) != PROBE_NODES:
        raise PositionsError(f"{len(out)} probe nodes, not {PROBE_NODES}")
    name = "scripts/s6/positions.py::PROBE_EXTRA"
    out.append(probe(name, PROBE_EXTRA["sql"], 0, PROBE_EXTRA["source_slices"]))
    return out


def changed_probe(node):
    """The probe node with another end position in its last leaf, and the
    start of the failure text of a tool that gives the right positions."""
    changed = copy.deepcopy(node)
    slices = changed.cases[0].checks["source_slices"]
    slices[-1][2] += 1
    changed.id += " (changed)"
    return changed, f"source_slices[{len(slices) - 1}]: the leaf is "


def check_probes(adapters: dict, jobs: int) -> tuple[dict, list[str]]:
    """Run each probe node through the case runner for each tool of the
    adapters (tools of PROBE_TOOLS). Return the number of nodes that pass
    for each tool, and the errors: a probe node that does not pass, and a
    changed probe node that does not fail in its changed leaf."""
    from sqll_harness.s7_tests import runner

    nodes = probe_nodes()
    changed = [changed_probe(node) for node in nodes]
    results = runner.run_nodes(
        [*nodes, *(node for node, _ in changed)],
        list(adapters),
        jobs,
        adapters,
        known_tools=PROBE_TOOLS,
    )
    errors, passed = [], {}
    for tool in adapters:
        real, false = results[tool][: len(nodes)], results[tool][len(nodes) :]
        passed[tool] = sum(outcome.status == runner.PASS for outcome in real)
        for outcome in real:
            if outcome.status != runner.PASS:
                reason = "; ".join(case.reason for case in outcome.cases)
                errors.append(f"probe: {tool}: {outcome.id}: {reason}")
        for outcome, (_, want) in zip(false, changed, strict=True):
            reason = outcome.cases[0].reason
            if outcome.status != runner.FAIL or not reason.startswith(want):
                errors.append(
                    f"probe: {tool}: {outcome.id}: the result is {outcome.status} "
                    f"({reason!r}), not a failure of the changed leaf"
                )
    return {"nodes": len(nodes), "passed": passed}, errors


# The commands.


def sqll_adapter(binary: Path | None):
    """The sqll adapter of a fresh build of the worktree."""
    from sqll_harness import tools
    from sqll_harness.adapters import sqll

    path = (binary or sqll.binary_path()).resolve()
    info = tools.check_sqll(ROOT, ROOT, binary=path)
    if info.errors:
        raise PositionsError("; ".join(info.errors))
    return sqll.SqllAdapter(path)


def write_templated(templated: dict) -> None:
    TEMPLATED_FILE.write_text(dumps(templated), encoding="utf8")
    print(f"wrote {TEMPLATED_FILE.relative_to(ROOT)}: {len(templated['cases'])} cases")


def command_record(args) -> int:
    from sqll_harness.adapters.sqlfluff import SqlfluffAdapter

    if args.templated_only:
        write_templated(make_templated(args.jobs))
        return 0
    sqll = sqll_adapter(args.binary)
    cases = fixtures()
    templated = make_templated(args.jobs)
    sqlfluff = run_fixtures(SqlfluffAdapter(), cases, args.jobs, "sqlfluff")
    record = make_record(sqlfluff, run_fixtures(sqll, cases, args.jobs, "sqll"), cases)
    write_templated(templated)
    RECORD_FILE.write_text(dumps(record), encoding="utf8")
    print(f"wrote {RECORD_FILE.relative_to(ROOT)}: {json.dumps(record['summary'])}")
    return 0


def command_check(args) -> int:
    from sqll_harness.adapters.sqlfluff import SqlfluffAdapter

    sqll = sqll_adapter(args.binary)
    cases = fixtures()
    record = json.loads(RECORD_FILE.read_text("utf8"))
    errors = check_record(record, cases)
    if not errors:
        results = run_fixtures(sqll, cases, args.jobs, "sqll")
        errors += compare(record, results, read_reasons())
        again = sample(cases, args.sqlfluff)
        if again:
            new = run_fixtures(SqlfluffAdapter(), again, args.jobs, "sqlfluff")
            errors += compare_sqlfluff(record, new)
    if dumps(make_templated(args.jobs)) != TEMPLATED_FILE.read_text("utf8"):
        errors.append(
            f"{TEMPLATED_FILE.relative_to(ROOT)} is not the templated record of "
            "this run"
        )
    sqlfluff = SqlfluffAdapter()
    bench, found = check_bench_inputs(sqll, sqlfluff, args.jobs)
    errors += found
    probes, found = check_probes({"sqlfluff": sqlfluff, "sqll": sqll}, args.jobs)
    errors += found
    if errors:
        print(f"positions: {len(errors)} errors", file=sys.stderr)
        for error in errors:
            print(f"  {error}", file=sys.stderr)
        return 1
    s = record["summary"]
    equal = ", ".join(
        f"{s['sqll_equal'][run]} with {' '.join(RUNS[run])}" for run in RUNS
    )
    print(
        f"positions: {s['fixtures']} dialect fixtures, {s['runs']} runs: sqll gives "
        f"the stdout and the exit code of sqlfluff for {equal}; "
        f"{len(s['sqll_different'])} differences, each with a reason; sqlfluff ran "
        f"again on {len(sample(cases, args.sqlfluff))} fixtures; the templated "
        f"record of {TEMPLATED_CASES} S6 cases and {len(EXTRA_CASES)} invented "
        "files is that of sqlfluff"
    )
    print(
        f"positions: the parse inputs of the dialect benchmarks, raw templater: "
        f"{bench['equal']} of {bench['inputs']} inputs have the position keys of "
        f"sqlfluff in each leaf ({bench['leaves']} leaves)"
    )
    passed = ", ".join(
        f"{tool} {probes['passed'][tool]} of {probes['nodes']}" for tool in PROBE_TOOLS
    )
    print(
        "positions: the probe cases of the case runner, raw templater: the check "
        f"source_slices passes for {passed}; each changed case fails"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="positions.py")
    sub = p.add_subparsers(dest="command", required=True)
    r = sub.add_parser("record", help="Run sqlfluff and sqll, and write the records.")
    r.add_argument(
        "--templated-only",
        action="store_true",
        help="Write only the record of the templated files (no sqll run).",
    )
    c = sub.add_parser("check", help="Compare sqll with the records.")
    c.add_argument("--sqlfluff", choices=SQLFLUFF_MODES, default="sample")
    for command in (r, c):
        command.add_argument("--binary", type=Path, default=None)
        command.add_argument(
            "--jobs",
            type=int,
            default=min(4, len(os.sched_getaffinity(0))),
            help="The number of parallel runs (default: the CPUs, 4 at most).",
        )
    d = sub.add_parser("dump", help="Internal: the templated files (sqlfluff Python).")
    d.add_argument("cases")
    args = p.parse_args(argv)
    try:
        if args.command == "dump":
            json.dump(dump_templated(args.cases), sys.stdout)
            return 0
        sys.path.insert(0, str(ROOT / "harness"))
        return command_record(args) if args.command == "record" else command_check(args)
    except PositionsError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
