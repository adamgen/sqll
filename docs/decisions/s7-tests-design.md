# S7 decision: the test conversion design

Status: decided (2026-11-11). The orchestrator decided the 4 open items for
the human owner (standing delegation, CONSTITUTION.md section 5); see
"Decisions". Written in T1 (design record, scope inventory, and status files).
Scope: STONES.md S7 (CLI and config parity: the sqlfluff CLI, config, and
Python rule tests as black-box cases; sqll passes 100% of the converted cases;
cases that need the Jinja templater move to the Jinja templater stone), the
test conversion part (track S7-tests). The sqll part is track S7-sqll. Goals:
CONSTITUTION.md G1.4 and G1.5 (lint parity with sqlfluff: a percentage of test
cases, run through a binary), G3 (speed), G4 (verification first). Plan and
tasks:
[status/S7-tests.md](../../status/S7-tests.md).

## Decisions

The orchestrator decided these 4 items on 2026-11-11 for the human owner
(standing delegation, CONSTITUTION.md section 5). The status file has the
same decisions.

1. Scope rule: ACCEPT. Do not make `config_fixtures` wider. Data:
   `scope.json` gives `cli` 295, `rules` 208, `config` 137,
   `config_fixtures` 3, total 643. The source rule finds 2 nodes. The run
   rule finds 1 node in both runs: sqlfluff 8268 passed, 3 failed, 2529
   skipped; `sqlfluff[rs]` 10792 passed, 3 failed, 5 skipped. The 3 failed
   `test/core/plugin_test.py` nodes do not read `test/fixtures/config`.
2. The 4 exclusion classes: ACCEPT, with these conditions. A
   machine-readable list gives each excluded node with its node id and its
   class, apart from parity. Each `needs-python-runtime` and `environment`
   node has a reason of one line. The report gives the in-scope total, the
   converted count, and the excluded count.
3. Rust dispatch: Option A. The 87 `fix_parity` nodes (cp01 32, cp03 35,
   cp04 20) are `engine-comparison`. Their source assert compares
   `use_rust_rules` True and False and has no expected value. The S1 data
   cases cover the same rules: `CP01.yml` 29 cases (16 with `fix_str`),
   `CP03.yml` 17 (8), `CP04.yml` 5 (4). S1 compares sqlfluff and
   `sqlfluff[rs]` on 4937 cases. The same rule applies to the other
   compare-only nodes, for example the 3 `ignore_words_parity` nodes. A
   mock or spy node is `python-internal`. A node with an expected value
   that the CLI shows is converted. T8 (Rust dispatch tests:
   classification and conversion) applies this rule.
4. Pointer section in `harness/not-reproduced.md`: ACCEPT. It comes in the
   cross-track T4 or T5 pull request. That pull request merges before an S7
   case uses a not-reproduced record.

## Scope

The conversion unit is one pytest node of the pinned sqlfluff 4.4.0 tests.
`scripts/s7-tests/inventory` makes the list from the pinned test code with
`pytest --collect-only` (no test runs, no bytecode, no cache) and writes
[results/S7-tests/scope.json](../../results/S7-tests/scope.json). A node is
in scope if it is in one of these groups:

| Group | Nodes |
|---|---|
| `cli` | 295 |
| `rules` | 208 |
| `config` | 137 |
| `config_fixtures` | 3 |
| `total` | 643 |

- `cli`: all nodes of `test/cli/`. pytest collects only `*_test.py`
  (`python_files`), so the inventory gives
  `test/cli/test_parse_with_positions.py` (10 nodes) by path.
- `rules`: all nodes of `test/rules/`, but not `test__rule_test_case` (2527
  nodes) and `test__std_fix_auto` (61 nodes). The suites `rules` and
  `autofix` of S1 (binary test harness: run the sqlfluff test fixtures
  through a binary) convert them.
- `config`: all nodes of `test/core/config/`.
- `config_fixtures`: each other node that names a path in
  `test/fixtures/config` in its test function (2 nodes, "by source"), or
  that opens or lists such a path when it runs (1 node, "by run").
  `scripts/s7-tests/config-readers` runs the other sqlfluff tests on a copy
  of the submodule, 2 times: with sqlfluff
  ([config-readers.json](../../results/S7-tests/config-readers.json)) and
  with `sqlfluff[rs]`
  ([config-readers-rs.json](../../results/S7-tests/config-readers-rs.json)).
  Without `sqlfluff[rs]`, 2529 nodes are skipped (most need the Rust
  parser). With it, 5 are skipped. Both runs found only
  `test/core/linter/discovery_test.py::test__linter__path_from_paths__dot`:
  it walks the checkout from `.` and reads the config files.
- Fail-closed checks of the source rule: the inventory stops if a name is
  outside a collected test function, if a name in a decorator is in no
  parameter value, or if a file that pytest cannot import has a name.
  `test/dialects/bigquery_test.py` cannot import (no `hypothesis` in the
  oracle tools) and has no name.
- Checks of the run: the trace sees the reads of the test process, of its
  forked processes, and of each new Python process. The script stops on a
  read in the collection that is not a folder list, on a read outside a
  test, and on a node that starts more programs than the trace sees (for
  example a program that is not Python). 3 nodes fail in each run: the
  example plugin (`plugins/sqlfluff-plugin-example`) is not installed in
  the oracle tools. Their file `test/core/plugin_test.py` does not name the
  folder. The oracle `bin` folder is on `PATH`, so the 5
  `test/diff_quality_plugin_test.py` nodes find `sqlfluff` and pass.

The Rust dispatch tests (`cp01`, `cp03`, `cp04_rust_dispatch_test.py`) are
102 nodes of `rules`. 87 of them are `fix_parity` nodes. They compare the
Python and the Rust engines and have no expected output in data.

`harness/tests/test_s7_tests_scope.py` fails if `scope.json` is not the
inventory output, or if this table or the table in the status file is not
the counts of `scope.json`. A change of the pinned sqlfluff version needs a
new `config-readers` run with each oracle (about 13 minutes each) and a
new inventory.

## Cases

- One node has one or more black-box cases. A node passes only if all its
  cases pass.
- A case runs a tool binary (G1.5): the CLI, or the simple API through the
  adapter of the tool. The case has inputs (argv, stdin, files, config) and
  checks on the outputs (exit code, stdout, stderr, changed files).
- A case file has a header with the source (sqlfluff 4.4.0, file, and node)
  and the license (MIT). Inline SQL, argv, and expected values from the
  Python tests are a derived work of sqlfluff. THIRD_PARTY.md gets an entry
  in T4 (harness hooks for the S7 suites, cross-track). The cases read
  fixture files in place. They do not copy or change them (G4.5). Only a
  case with a temporary folder (`cwd: tmp`, or `tmp_folder`) that maps a
  traced call has the files of the temporary folder of that call (see "Trace
  oracle"), also if the source test copied them from a fixture.
- T2 (case format, case runner, and pilot cases) set the format, the
  runner, and the report below.

## Case format

One YAML file holds the cases of one sqlfluff test file:
`harness/sqll_harness/s7_tests/cases/<path>.yml`. `<path>` is the path of
the test file without `test/` (`test/cli/commands_test.py` gives
`cli/commands_test.yml`). The pilot files are examples.

```yaml
source:                     # required: the source of the cases
  project: sqlfluff
  version: 4.4.0
  commit: 0348222a3bcdb0226563f7349c5a39beb0641955
  file: test/cli/commands_test.py
license: MIT                # required: the license of sqlfluff
nodes:
  - node: test/cli/commands_test.py::test__cli__command_dialect  # pytest node id
    asserts:                # required: the checks that cite each assert
      L114:ret_code: ["unknown_dialect:exit_code"]
    cases:                  # one or more; the node passes if all pass
      - name: unknown_dialect
        run: cli            # cli or api
        needs_jinja: false  # true: the node needs Jinja and moves to S11
        argv: [lint, -n, --dialect, faslkjh, test/fixtures/linter/indentation_error_simple.sql]
        cwd: sqlfluff       # sqlfluff (default) or tmp
        tmp_folder: false   # true: a cwd sqlfluff case with the folder {tmp}
        stdin: "SELECT 1"
        files: {}           # only with a temporary folder: {path: content}
        sqruff: [lint, --dialect, faslkjh, test/fixtures/linter/indentation_error_simple.sql]
        checks:
          exit_code: 2      # required for each cli case
          stdout: {contains: [Unknown dialect]}
```

- Inputs of a `cli` case: `argv` (without the program name), `stdin`,
  `cwd`, `tmp_folder`, and `files`. `cwd: sqlfluff` runs in the submodule
  root, as the sqlfluff tests do, and reads the fixtures in place. `cwd: tmp`
  runs in a new temporary folder with `files`. In `argv`, `{tmp}` is the
  temporary folder and `{sqlfluff}` the submodule root. Config files are
  `files` (for example `.sqlfluff`). `sqruff` is the sqruff translation of
  `argv`.
- A case in the submodule root with a temporary folder (T21):
  `cwd: sqlfluff` with `tmp_folder: true`. The case runs in the submodule
  root, and `{tmp}` in its `argv` is a new temporary folder with `files`,
  for example the folder of an output file (`--write-output
  {tmp}/outfile.json`) or of a SQL file with its config file. The `files`
  check reads that folder. The `argv` must have `{tmp}`.
- A file content (`files`, and a content in the `files` check) is a text
  (the UTF-8 text of the file), or `{base64: <text>}` for the bytes of a file
  that is not UTF-8 text (T21), for example a UTF-32 file. Each content has
  one form: bytes that are UTF-8 text must be a text, and the base64 text
  must be the standard one. Thus 2 contents are the same only if their
  values are equal.
- Inputs of an `api` case: `function` (`lint` or `fix`), `sql`, `dialect`
  (default `ansi`), `rules` (default all rules), `exclude_rules`, and
  `config` (the sqlfluff config structure). These are the arguments of the
  simple API (`sqlfluff.lint`, `sqlfluff.fix`).
- `asserts` (T3): each assert of the source test (see "Trace oracle") and
  one or more checks that cite it, as `<case name>:<path>`, for example
  `directed:stdout.contains[0]` or `raised:violations[0].records[1]`.
  `[n]` is an index of a list; `.key` and `[key]` are keys. The map is
  empty only if a row of the not-reproduced record has each assert of the
  source test (T9: `test__api__immutable_config`; a harness test checks
  it).
- Checks: `exit_code`; `stdout` and `stderr` with `equals`, `startswith`,
  `contains`, `not_contains`, or `json`; `files` (cli, with a temporary
  folder): each changed or new file of the folder, with its content, or
  (T21) with a text matcher on its content (the matchers of `stdout`), for
  example for an output file that has a time or a description that the
  source test does not read; `violations` (cli `lint -f json` output, or api
  `lint`); `fixed` (api `fix`). A file with no `files` check must not change,
  and a text matcher fails on a file that is not UTF-8 text.
- Structural matchers (T21; added for the review finding B1): a text
  matcher can also have `parsed` and `lines`, for an assert that counts the
  records, the values, or the lines of an output. `lines: N` is
  `len(text.split("\n")) == N`. For a stream, the text is the stdout or
  stderr as it is (a source test reads `result.stdout` of CliRunner with
  no change). For a file, the text is as Python `open()` in text mode reads
  it: universal newlines, so `\r\n` and `\r` are `\n` (review finding N1
  of T21, round 2). Each other matcher of a file reads the text as it is.
  `parsed` has `format` (`json`: `json.loads`, or `yaml`:
  `yaml.safe_load`), `length` (an integer >= 0), and optional `path` and
  `distinct`. The `path` selects values in the
  parsed value: `.key` and `[key]` are a key of a mapping, `[n]` an index,
  and `[*]` each item. With no `[*]`, the check is `len(value) == length`
  for the value at the path; with `[*]`, `length` is the number of the
  selected values, or, with `distinct: true`, the number of the different
  values (a Python set). Each step is the Python operation, so the check
  fails where the Python statements of the source test raise: a key that is
  not there (`KeyError`), an item that is not a mapping (`TypeError`), an
  index that is not there, a value with no length, an unhashable value in a
  distinct set, and a text that is not JSON or YAML. Example (assert L2257
  of `test__cli__command_lint_serialize_multiple_files`,
  `len({r["file"] for r in json.loads(payload)}) == 2`): `parsed: {format:
  json, path: "[*].file", distinct: true, length: 2}`.
- Parse tree checks (cli; added by T2 of S6, templater parity, see "Scope
  files"): `templated` is the text of the leaves of `parse -f json` output
  in order (the templated text); `source_slices` is `[raw, start_file_pos,
  end_file_pos]` of each leaf of `parse -f json -m` output (the meta
  segments too). The loader refuses `templated` with `-m` (the text of a
  placeholder meta segment is its source) and `source_slices` without
  `-m` (no positions). Output with no parse tree (`segments` null) fails
  the check.
- A `violations` check: `select` (key: value, or key: `{contains: text}`),
  then `count`, `min_count`, or `records` (one partial violation for each
  selected violation, in order). `exact: true` makes each record give all
  keys. `file` selects a file of the cli output.
- The loader fails closed (exit code 2) on: no `source` or `license`, a
  source that is not sqlfluff 4.4.0 at the pinned commit, a case file at a
  path that is not that of its source file, a node id that is not in
  `scope.json` or not of the source file, a node with no `asserts`, an
  assert id that is not `L<line>` or `L<line>:<name>`, a reference to a
  case or a check that does not exist, a node in 2 places (also in the
  exclusion list), an unknown key, a repeated YAML key, a case with no
  checks, a cli case with no `exit_code`, and `files`, a `files` check, or
  `{tmp}` (in `argv` or `sqruff`) without a temporary folder (`cwd: tmp` or
  `tmp_folder: true`). T21: also `tmp_folder` that is not a bool, with
  `cwd: tmp`, or with no `{tmp}` in `argv`; a file content that is not a
  text or `{base64: <text>}`; a `base64` value that is not base64 text, that
  is UTF-8 text, or that is not the standard text of its bytes; a text
  matcher of a file with no matcher or with an unknown key; a `parsed`
  matcher with an unknown key, a `format` that is not `json` or `yaml`, no
  `length` or a `length` that is not an integer >= 0, a `path` that is not
  a path, or `distinct` that is not a bool or that has no `[*]` in the
  path; and `lines` that is not an integer >= 1.

## Scope files

`sqll_harness/s7_tests/scopes.py`. A scope file gives the nodes, the case
files, the suites, the tools, and the not-reproduced record of a run of
`sqll-harness s7 run --scope NAME` and of `scripts/s7-tests/oracle --scope
NAME`. The default `s7` is this design. `s6` is the scope of S6 (templater
parity: sqll passes 100% of the placeholder and Python format-string
templater fixtures that do not need a Python runtime),
`sqll_harness/s6/scope.py`: the black-box nodes of `results/S6/scope.json`,
the cases of `sqll_harness/s6/cases/`, the suites `s6_placeholder` and
`s6_python`, the tools sqlfluff, sqruff, and sqll, the oracle tool
sqlfluff, no exclusion list, and no not-reproduced record. The scope data
of another stone gives its suites and tools in the keys `suites` and
`tools`; the loader, the runner, and the report read them there. There is
one runner and one oracle (S6 design item 4). `s7 merge`, `s7 summarize`,
and the CI jobs use only the S7 scope.

## Exclusion list

`harness/sqll_harness/s7_tests/exclusions.yml` gives each excluded node:
`node` (the pytest node id), `class` (one of the 4 classes), and `reason`.
Each `needs-python-runtime` and `environment` node needs a reason of one
line. The loader fails closed on an unknown class, a missing or empty
reason, a reason of more lines, and a node that is not in `scope.json`.

## Case runner

The harness core runs the 3 S7 suites (T4: harness hooks for the S7 suites:
the harness core runs the 3 S7 suites; S7: CLI and config parity, the sqlfluff
CLI, config, and Python rule tests as black-box cases; sqll passes 100% of the
converted cases; cases that need the Jinja templater move to the Jinja
templater stone):

```sh
uv run --frozen --project harness sqll-harness s7 run [--suite S] [--tool T]
    [--jobs N] [--out FILE] [--require-pass T] [--check FILE]
```

It loads the case files and the exclusion list, and checks that each assert
of each converted source test has a citing check or a row of the
not-reproduced record (check 4 of the oracle, with no trace; see "Trace
oracle"). An error gives exit code 2 before a tool runs. Then it checks the
tools (`sqll-harness tools`), runs each case of each node of the suites
(default: all) for each tool (default: all), writes the report of the
suites (default `out/s7-tests/report.json`), and runs
`scripts/check-submodule`. The code is `sqll_harness/s7_tests/command.py`;
`sqll_harness/cli.py` only adds the command. The command of S1 (binary test
harness: run the sqlfluff test fixtures through a binary, not through
function calls; sqlfluff passes 100% of the cases through the harness, and
the results of the other tools are recorded), `sqll-harness run`, does not
run the S7 suites.

- `cli`: the CLI of the tool, with the environment of its adapter (an
  empty home). In a case with a temporary folder (`cwd: tmp`, or
  `tmp_folder`), the checks of stdout and stderr see the temporary folder as
  `{tmp}`, as the trace oracle does. The runner writes the bytes of each
  file of the case, and reads the files of the folder after the run in the
  form of the case format (T21: before, it read each file as text and
  replaced the bytes that are not UTF-8). A `tmp_folder` case
  runs in the sqlfluff root with paths in its folder, so sqlfluff reads the
  config files of each folder from the root of the file system to a path
  that it lints (`load_config_up_to_path` and the ignore files of
  `paths_from_path`: the common folder of the path and the working
  folder is `/`). Thus the runner fails closed (status error,
  `OuterConfig`) if a folder above its temporary folder has a config or
  ignore file (`.sqlfluff`, `setup.cfg`, `tox.ini`, `pep8.ini`,
  `pyproject.toml`, `.sqlfluffignore`) (T21, review finding N1). The check
  is for each `tmp_folder` case: a case with no `files` can also give its
  folder as a path to lint (data of 2026-12-19: `lint --dialect ansi
  <empty folder>` in the sqlfluff root gives exit code 0, and exit code 2
  with a `pyproject.toml` that is not TOML in the folder above). A case
  with only an output file in its folder does not read these folders, but
  the check does not read the argv, so it is also for that case. sqlfluff
  reads the parents of a path as given, not of the resolved path, so the
  runner examines the parents of the 2 paths (a link in the path of the
  temporary folder). A `cwd: tmp` case does not read these folders:
  sqlfluff reads the config files of the folders from the working folder
  to the path, and of the folders between the path and the common folder of
  the path and the home, without these 2 ends. The home of the runner (an
  empty folder) and the folder of the case are in the same temp folder, so
  no folder is between them.
  `sqlfluff-rs` gets the layer of its adapter
  (`harness/sqlfluff-rs.md`) as `--config <file>` after the command, for
  `lint`, `fix`, `format`, `parse`, and `render`. A case that gives
  `--config FILE` (T20: trace oracle and case runner, extension 5; goal: the
  trace oracle maps and proves the CLI calls of the CLI nodes that do not
  use `CliRunner.invoke`, and fails closed on each other call) gets the layer
  in a copy of FILE with the same name, in a new folder that is not a case
  folder (`runner.layered_config`): in `[tool.sqlfluff.core]` of a
  `pyproject.toml` file (TOML), else in `[sqlfluff]` (INI). FILE must exist
  and have no layer key. FILE must also have no key that ends with `_path`
  or `_dir` in a sqlfluff section: sqlfluff reads the value of such a key as
  a path from the folder of its config file
  (`sqlfluff.core.config.file`), so the copy in another folder gives
  another value (proof with the sqlfluff binary, status file, "Review of
  T20": `library_path = lib` in `d/x.cfg` gives `<folder>/d/lib`, and the
  copy in `e/` gives `lib`). The runner reads an INI copy again: it must be
  FILE with only the 2 layer keys added (the TOML copy is the data of FILE
  with the 2 keys). Thus the layer and the other folder change no setting of
  the case, as `force_rust` in the trace oracle. The output must not name
  the copy: sqlfluff names its config file in some messages (proof with the
  sqlfluff binary, status file, "Review of T20, round 2": `Config file
  '<path>' set an outdated config value`), and the output of the case names
  FILE, so a check of that path would fail for `sqlfluff-rs` only because of
  the copy. Another form of `--config`
  (`--config=`, 2 options, no file), a FILE that the runner cannot read (not
  INI, or a value at a table of `tool.sqlfluff.core`), a FILE with such a
  path key, a copy that is not FILE with only the layer, an output (stdout
  or stderr) that names the folder of the copy, and an input with a
  layer key are an `error`. One exception
  (T8: Rust dispatch tests cp01, cp03, cp04, classification and
  conversion): if the `.sqlfluff` file of a `cwd: tmp` case sets each key of
  the layer in its `[sqlfluff]` section, the run gets no layer. The trace
  oracle puts the layer under the settings of each test config
  (`force_rust`), so the layer then changes nothing. Each other input with a
  layer key is still an `error` (`runner.case_sets_the_layer`). The check of
  the layer keys also reads a file that is not UTF-8 text without its zero
  bytes (T21: UTF-16 and UTF-32 have a zero byte between the letters of a
  key). sqruff runs the
  `sqruff` argv; with no translation the case fails with `unsupported:
  sqlfluff CLI command '<command>'`.
- `api`: `lint()` or `fix()` of the adapter of the tool, which runs the
  CLI with `--ignore-local-config`, as the simple API. All rules are
  `--rules all`. sqruff fails such a case with `unsupported: rule all`, and
  a check of a field that sqruff does not give with `unsupported: output
  field <key>`.
- A case status is `pass`, `fail`, or `error` (the tool or the harness did
  not complete). A node is `pass` only if each case passes, `error` if a
  case has an error, else `fail`.
- Exit code 1 if the submodule changed (G4.5), if a `--require-pass` tool
  did not pass a node, or if the report is not the `--check` file for the
  suites and the tools of the run (`report.select_suites`,
  `report.select_tools`).

## Report

`results/S7-tests/report.json` is the recorded report of all suites and
tools (format 2).

- `suites`: the suites of the report. The scope of the report is the nodes
  of `scope.json` in the groups of these suites.
- `nodes`: each converted node with its group, case file, number of cases,
  `needs_jinja`, and for each tool its status and each case that did not
  pass, with its reason.
- `excluded`: each excluded node with its group, class, and reason, apart
  from parity.
- `counts`: `in_scope` (643 for all suites, from `scope.json`), `converted`, `excluded`,
  `not_yet_converted`, `needs_jinja`, the same counts for each group, and
  the count of each class.
- `parity` (for each tool, the converted nodes that S7 keeps) and
  `s11_jinja` (the nodes that need Jinja): `nodes`, `passed`, `failed`,
  `error`, `percent_of_converted`, and `percent_of_in_scope`. The second
  percentage counts each excluded node and each node that is not converted
  yet as not passed. Thus an exclusion cannot hide (G1.4).
- `report.check()` computes each count and status again and fails closed if
  one does not agree, if a class is unknown, if a `needs-python-runtime`
  or `environment` node has no reason, or if a node is not of the suites.

## Known failures

`results/S7-tests/known_failures/<tool>.txt` (T5: CI jobs, oracle step, and
local verify for the S7 suites; CI and `scripts/verify` run the S7 suites and
record the results; S7: CLI and config parity, the sqlfluff CLI, config, and
Python rule tests as black-box cases; sqll passes 100% of the converted cases;
cases that need the Jinja templater move to the Jinja templater stone). The
format is that of the lists of S1 (binary test harness: run the sqlfluff test
fixtures through a binary, not through function calls; sqlfluff passes 100% of
the cases through the harness, and the results of the other tools are
recorded): one pytest node id on each line, sorted, no duplicates, the reason
after `#`. The loader (`sqll_harness/s7_tests/known.py`) fails closed (exit
code 2) on a format error, an id that is not a node of `scope.json`, and an id
with no reason. A node fails for a tool if its status is not `pass`. With
`--known-failures DIR`, `s7 run` and `s7 merge` give exit code 1 on a new
failure (a node that fails and is not listed) and on an unexpected pass (a
listed node that passes, or a listed node of a suite of the report that is not
a converted node of it). A listed node of another suite is not checked. The
sqlfluff list has no node: sqlfluff must pass each converted node.

## Summary

`results/S7-tests/summary.json` (`sqll-harness s7 summarize`): the counts,
the parity, and the `s11_jinja` result of the report; for each suite its
counts and the parity of each tool; and for each tool the number of nodes
that do not pass (its known failures). Only a report of all suites and all
tools gives a summary.

## CI

- `ci/matrix.d/S7-tests.json`: one entry for each suite and tool, each with
  1 shard. `ci/matrix.py` keeps the entries of the S7 suites out of the
  `test` matrix; `ci/matrix.py --s7` gives them to the `s7` jobs.
- Each `s7` job: `sqll-harness s7 run --suite S --tool T --known-failures
  results/S7-tests/known_failures --check results/S7-tests/report.json`.
- The `s7-report` job: `sqll-harness s7 merge --expect ci/matrix.d
  --known-failures ...` (each S7 suite and tool of the matrix once, no other;
  the parts of a suite have the same nodes; one version for each tool), then
  `s7 summarize --check results/S7-tests/summary.json`, then the trace
  oracle on the merged report with `--check results/S7-tests/oracle.json`.
- The lint job runs `ruff check` and `ruff format --check` on
  `scripts/s7-tests` and on each S7 script with no `.py` extension.
- `scripts/verify` runs the same checks on one run of all suites and tools
  (`s7-run`, `s7-summary`, `s7-oracle`); `scripts/verify --s7` runs only
  these, the setup, the tools, and ruff. Each mode but `--quick` takes the
  machine lock (PROCESS.md, "Tracks", rule 7).

## Suites and tools

- 3 suites: `s7_rules` (group `rules`), `s7_config` (groups `config` and
  `config_fixtures`), and `s7_cli` (group `cli`).
- Tools: sqlfluff, `sqlfluff[rs]` (`sqlfluff-rs`), and sqruff. sqll joins in
  track S7-sqll: it adds sqll to the suite tools and to its CI matrix
  fragment.
- sqruff runs the lint and fix cases through its adapter, and a translated
  subset of the CLI cases. Each other case fails with
  `unsupported: <item>` and is a known failure.

## Exclusions

A node that the harness cannot run through a binary is excluded, with one
reason class:

- `python-internal`: the node calls no CLI command and no simple-API
  function. The trace oracle checks this class (no traced call). A mock or
  spy node is `python-internal` (decision 3): it can have a Linter or test
  helper call only if it patches with `unittest.mock` (T8: Rust dispatch
  tests cp01, cp03, cp04, classification and conversion). T9 (convert the
  config tests; goal: the 140 nodes of `config` and `config_fixtures` are
  black-box cases or excluded with a class) gives this class to the 129
  config nodes with no traced call: each reads a FluffConfig object or calls
  a loader, validate, or path function of sqlfluff in Python.
- `needs-python-runtime`: G1.3, for example a Python plugin.
- `engine-comparison`: the node compares 2 engines and has no expected
  value. This includes the 87 `fix_parity` nodes, as the S1 owner decision
  on `test/fixtures/parity/` does (status/S1.md). Each other Rust dispatch
  node with an expected value that the CLI shows is converted (decision
  3). The oracle does not check this class;
  `harness/tests/test_s7_tests_rust_dispatch.py` reads the source of each
  Rust dispatch test and checks the class of each node (T8).
- `environment`: the node needs a condition that the harness cannot make.

Parity counts the converted cases and nodes. The report gives the excluded
nodes apart, each with its reason class.

## Trace oracle (T3: each case agrees with a trace of its node)

`uv run --frozen --project harness scripts/s7-tests/oracle` proves the cases
with the original sqlfluff tests. T3 made it.

- Trace (`scripts/s7-tests/trace-nodes`): it runs with the Python of the
  pinned oracle tools, as the S1 oracles do: `sqlfluff-oracle`, and
  `sqlfluff-rs-oracle` with `--rust` (`force_rust` of
  `scripts/sqlfluff_oracle.py`). It runs the original pytest nodes in place
  in the submodule, with an empty home folder. It records each outermost
  call of the CLI (`CliRunner.invoke` of a sqlfluff command), of the simple
  API (`sqlfluff.lint`, `fix`, `parse`), of a Linter path method
  (`Linter.lint_path`, `lint_paths`), of a Linter string method
  (`Linter.lint_string`, `lint_string_wrapped`), and of a known test helper
  of `sqlfluff.utils.testing.rules` (T17), with its inputs and outputs. In a
  simple-API call with a config, it also records the inner Linter string
  call; in a test helper call, its inner Linter calls. It also records an
  error call (T17): a FluffConfig construction, a Linter construction, or a
  `RuleSet.get_rulepack` call outside each traced call that raises (for
  example in `pytest.raises`). It records the temporary folders of each node
  (`tempfile.mkdtemp`, which `TemporaryDirectory` uses, and the fixtures
  `tmp_path` and `tmpdir`). T8 (Rust dispatch tests cp01, cp03, cp04:
  classification and conversion) adds the target of each `unittest.mock`
  patch of a node (`mocks`), and the reason of a skip (`skip_reason`). These
  keys are in a node only if they have a value. T19 (trace oracle and case
  runner, extension 4; goal: the trace oracle maps and proves each config
  call of the config nodes that a CLI command shows, and fails closed on each
  other call) adds the CLI input of the error of each FluffConfig
  construction that the CLI can get (see "Maps"), records the errors of
  `FluffConfig.verify_dialect_specified` in the CLI run of a proof, and
  records the CLI run of a simple-API parse with a config (`cli`). T20
  (trace oracle and case runner, extension 5; goal: the trace oracle maps
  and proves the CLI calls of the CLI nodes that do not use
  `CliRunner.invoke`, and fails closed on each other call) records each
  sqlfluff command that a node runs without `CliRunner.invoke`
  (`Command.main`, kind `command`) and each `get_config` call of the CLI
  module (kind `config`) outside each traced call, with the CLI run of the
  proof of a `get_config` call (`cli`). It also restores the progress bar
  setting of sqlfluff after the CLI run of each proof (limit 5). T21
  records the content of a file that is not UTF-8 text as its bytes
  (`{base64: ...}`, as the case format), and each new Python process that
  starts in a CLI call (`CliRunner.invoke`) as a part of that call
  (`processes`: the kind of each one), with the size of each worker pool
  that the sqlfluff runner makes in the call (`pools`). With `--rust`, each
  worker process gets the Rust settings as the main process (see "Maps of
  T21").
- Maps (T16: trace oracle and case runner, extension 1; goal: the trace
  oracle maps and proves the calls that the remaining rule nodes use, and
  fails closed on each other call). `oracle.map_call` gives the cases of a
  traced call, in order. Before these maps, `call_inputs` gave the one
  case of a call. T2 (goal: the case runner and the trace oracle of the
  track S7-tests (the track that converts the S7 tests to black-box cases)
  run the cases of S6 with its scope file) of S6 (templater parity: sqll
  passes 100% of the placeholder and Python format-string templater
  fixtures that do not need a Python runtime) adds its map of a templater
  call to `map_call`. The case format, `sqll-harness s7 run`, and
  `scripts/s7-tests/oracle` keep their interface; the maps only add to
  them.
  - CLI call: a `cli` case with the argv and stdin. In the submodule root it
    is a `cwd: sqlfluff` case. If an argument is a path in a temporary
    folder of the node, or the working folder is that folder, it is a `cwd:
    tmp` case: the folder is `{tmp}` in argv and in stdout and stderr, the
    case `files` are the files of the folder before the call, and the files
    after the call are the outputs of the `files` check. The folders above
    the folder must have no sqlfluff config. For a call in the submodule
    root, the `cwd: tmp` case runs in the folder and the call did not. Thus
    the case is a `cwd: tmp` case only if that run is the call: no other
    argument is a path in the root, and, if the folder has a config or
    ignore file (`.sqlfluff`, `setup.cfg`, `tox.ini`, `pep8.ini`,
    `pyproject.toml`, `.sqlfluffignore`: the files that the config loader
    of the pinned sqlfluff reads in a folder, and the ignore file; review
    finding B3 of T21, round 2), the run of the call in the folder gives
    each output of the call. The CLI reads a config file in the working
    folder for each file (for example `output_line_length`). Thus the trace
    runs the call again in a copy of the folder, with the copy as the
    working folder, in process (`cwd_outputs`; T18), and the oracle compares each output: exit code, stdout,
    stderr, files, and exception. Each other call in the submodule root with a temporary folder is a case
    in the root with the folder (see "Maps of T21").
  - Templater call (scope `s6`, `trace-nodes --templaters`):
    `<Templater>(override_context=C).process(in_str=S, fname=N, config=F)`
    of the placeholder or the python templater. The cases are `cwd: tmp`
    cases with the files `case.sql` (S) and `.sqlfluff`: the values of F
    that are not the default (F `FluffConfig(overrides=...)` only; no F:
    `dialect = ansi`, because the CLI needs a dialect), `templater = <name>`,
    and C in `[sqlfluff:templater:placeholder]` or
    `[sqlfluff:templater:python:context]` (`s7config.templater_text`). The
    argv depends on the result of the call: a result gives 2 cases, `parse
    -f json case.sql` (the templated text) and `parse -f json -m case.sql`
    (the source slices); a `SQLTemplaterError` gives `lint -f json
    case.sql` (the `TMP` violation); a `SQLFluffSkipFile` and each other
    error give `parse -f json case.sql` (the stderr and the exit code). The
    trace runs these cases with `CliRunner` in a new folder and records
    their outputs; an uncaught exception adds the last line of its
    traceback to the stderr, as the binary prints it. The proof: the
    templater call of each CLI run must give the templated file of the call
    (source text, templated text, `sliced_file`, `raw_sliced`, and the
    violations), or the same error with the file name replaced; for a
    `SQLFluffSkipFile` the run has no templater call and its stderr has the
    text of the error. The map refuses another templater, a positional
    argument, a formatter, a context value that is not a literal, a config
    from another source, a config that the model does not map, a proof with
    a difference, and a folder above the case folder with a sqlfluff
    config. A `get_context` or `slice_file` call of a templater outside each
    traced call is an untraced call. For a call that returns, the `parse -f
    json` case must have a `templated` check and the `parse -f json -m`
    case must have a `source_slices` check (else the oracle fails closed),
    and the value of the `templated` check must be the templated text that
    the call returned (the trace output `templated`). In the parse tree, a
    segment with no children has the value null and gives no leaf
    (sqlfluff `BaseSegment.structural_simplify`); for example, `parse -f
    json` of an empty file gives `{"file": null}` and the templated text
    `""`.
  - Simple API with no config: an `api` case (T3).
  - Linter path call: `lint -f json P` (T3), or, for a config from
    overrides only, `lint -f json --dialect D --rules R --exclude-rules E
    P` (only the overrides that the config has). The CLI options are
    overrides, and a Linter path call gives each file the config of its
    path and the overrides of the Linter config
    (`FluffConfig.make_child_from_path`). The trace proves that the config
    is `FluffConfig(overrides=<its overrides>)`.
  - Linter string call (`Linter(config=C).lint_string(S)` or
    `lint_string_wrapped(S)`): a `cwd: tmp` case `lint -f json -` with
    stdin S and the file `.sqlfluff` of the config model (see "Config
    model"). With `fix=True` it gives 2 cases: that lint case, then `fix
    -`. The violations of a fix run must be the violations of a lint run
    (the trace runs the lint too), else it is an error, but for this map of
    T22 (convert the rule tests, part 3; goal: each other rule node, not
    Rust dispatch, is a black-box case or is excluded with a class): a
    `Linter.lint_string` call with `fix=True` whose violations are not those
    of a lint run gives only the `fix -` case. The lint command cannot show
    the violations of the fix run, so the node must not read them. Thus the
    trace watches the result of such a call (`watch_reads` of
    `trace-nodes`: the result gets a subclass of its class that records
    each attribute and each special method that the node reads after the
    call, `reads`), and the oracle maps the call only if the node reads only
    `fix_string` (the fixed SQL, the stdout of `fix -`). A read of another
    attribute (for example `violations` or `check_tuples`) or of a special
    method (for example `__iter__` or `__eq__`), a trace with no `reads`,
    and such a call of `lint_string_wrapped` are errors. Outputs (a model of
    `sqlfluff.cli.commands`, as the Linter path map): lint exit code 1 if
    the file has a violation, else 0; the lint records with the file name
    `stdin`; fix stdout the fixed SQL if a violation is fixable, else S;
    fix exit code 1 if a violation is not fixable, else 0. A fix with a
    templater or parse error is an error (the CLI does not apply its
    fixes). The SQL must have no carriage return (the CLI reads stdin as
    text).
  - Simple API with `config=C` (`sqlfluff.lint`, `fix`): sqlfluff then
    ignores `dialect`, `rules`, and `exclude_rules` and calls
    `Linter(config=C).lint_string_wrapped(sql, fix=...)`. The case is the
    lint case or the fix case of that inner call. The return value of the
    call must be the lint records or the fix stdout of the model.
  - Maps of T17 (trace oracle and case runner, extension 2; goal: the trace
    oracle maps and proves the calls of the remaining rule nodes that T16
    did not map, and fails closed on each other call):
  - Linter arguments (`Linter(dialect=D, rules=R, exclude_rules=E)`, no
    config): sqlfluff makes the config with `FluffConfig.from_kwargs`. The
    trace records the overrides of that config and proves that it is
    `FluffConfig(overrides=<them>)`; the oracle checks that the overrides
    are the arguments (`dialect` D, `rules` and `exclude_rules` joined with
    commas; an empty argument gives no override). Then each call of the
    Linter maps as a call of a Linter with that config: a Linter string
    call gives the `.sqlfluff` file of the config model, a Linter path call
    gives the lint options `--dialect`, `--rules`, and `--exclude-rules`.
  - Test helper `assert_rule_raises_violations_in_file(rule, fpath,
    violations, fluff_config)` of `sqlfluff.utils.testing.rules`: the case
    of its one inner call, `Linter(config=fluff_config).lint_path(fpath)`
    (a Linter path call). The oracle checks that the helper has exactly
    this inner call, with the path and the config of its arguments. The
    asserts finder gives its one check (see "Asserts").
  - Error call: an error of `RuleSet.get_rulepack(config)` or of a Linter
    construction, outside each traced call. The trace gives the config to
    the CLI: the `.sqlfluff` file of the config model (the model must map
    the config, and the CLI must load the file as the same config), or the
    lint options of Linter arguments. It then runs `lint [options] -` with
    an empty stdin in a new folder, in process, and records the outputs and
    each error of the same functions in that run. The oracle maps the call
    to that `cwd: tmp` CLI case only if the first error of the CLI run is
    the error of the test: the same function, the same exception type, and
    the same message. Thus the case proves that the CLI gives the same
    error (for example `User Error: Invalid option ...` and exit code 2).
    An error of a FluffConfig construction has no config for the CLI and is
    refused. A `python-internal` node must have no error call that maps.
  - Error of `FluffConfig.from_string(S)` with no overrides (T8: Rust
    dispatch tests cp01, cp03, cp04, classification and conversion): the
    CLI input is S as the `.sqlfluff` file. The CLI loads it with
    `FluffConfig.from_root`, so the first error of the CLI run must be an
    error of `FluffConfig.from_root` with the same exception type and
    message. With overrides, the trace has no CLI input and the oracle
    refuses the call (T19 changes this, see below). Each other FluffConfig
    construction is still refused.
  - Maps of T19 (trace oracle and case runner, extension 4; goal: the trace
    oracle maps and proves each config call of the config nodes that a CLI
    command shows, and fails closed on each other call):
  - Error of a FluffConfig construction: the CLI input of
    `FluffConfig(configs=C, overrides=O)` is a `.sqlfluff` file with each
    value of C, and each value of O in `[sqlfluff]` over them
    (`s7config.input_text`: scalar values only, no path key, names that an
    ini file can give; a key that the default config does not have is
    allowed, because the error can be about it). The CLI input of
    `FluffConfig.from_kwargs(dialect, rules, exclude_rules)` is the lint
    options `--dialect`, `--rules`, and `--exclude-rules` (as for Linter
    arguments, T17). The overrides of `FluffConfig.from_string(S,
    overrides=O)` are lint options too (a CLI option is an override), if
    each key is `dialect`, `rules`, or `exclude_rules` with a text. Each CLI
    command loads its config with `FluffConfig.from_root`
    (`require_dialect=False`) and checks the dialect later with
    `FluffConfig.verify_dialect_specified`. Thus the first error of the CLI
    run (`lint [options] -` with an empty stdin) must be an error of one of
    these 2 functions with the same type and message. One difference is
    allowed, only for `FluffConfig`: where the message of the test names
    the configs or the overrides (`'<provided configs>'`, `'<provided
    overrides>'`), the message of the CLI names the file of the case
    (`'{tmp}/.sqlfluff'`). The trace writes `{tmp}` for the folder of the
    run in each error. Proof nodes:
    `test__config__validate_configs_indirect` (`FluffConfig(configs=...)`
    with a removed value: exit code 2 and `Error loading config: Config
    file '{tmp}/.sqlfluff' set an outdated config value ...` on stdout) and
    `test__config_missing_dialect` (`FluffConfig.from_kwargs()`: exit code 2
    and `User Error: No dialect was specified. ...` on stderr).
  - Simple-API parse with a config (`sqlfluff.parse(sql, config=C)`):
    sqlfluff then uses only C and calls `Linter(config=C).parse_string`. The
    case is `parse -f json -` with stdin `sql` in a `cwd: tmp` case with
    the `.sqlfluff` file of the config model of C (with its proof, as for a
    Linter string call). The trace runs that case in process (`cli`), and
    the oracle maps the call only if the call returned and the parse tree
    of the CLI run is the tree that the call returned (`[{"filepath":
    "stdin", "segments": <the tree>}]`). The outputs of the case are those
    of that run. T9 (convert the config tests; goal: the 140 nodes of
    `config` and `config_fixtures` are black-box cases or excluded with a
    class) converts the one config node with the call
    (`test__api__immutable_config`): its case checks the parse tree, and its
    2 asserts, which read the config object before and after the call, are
    rows of the not-reproduced record (a CLI command does not show a config
    object).
  - Maps of T20 (trace oracle and case runner, extension 5; goal: the trace
    oracle maps and proves the CLI calls of the CLI nodes that do not use
    `CliRunner.invoke`, and fails closed on each other call):
  - Command call (`Command.main` of a sqlfluff command or of the group
    `cli`, for example `fix([...])` in `pytest.raises(SystemExit)`): the
    `cli` case of its argv (the command name first, as for a CLI call), with
    the rules of a CLI call for the sqlfluff root and a temporary folder
    (`cwd: tmp`: the files of the folder before the call are the case files,
    and the files after the call are the outputs of the `files` check). The
    outputs are the exit code of the `SystemExit` of the command (None is 0,
    a text is 1), the files of the folder, and an exception other than
    `SystemExit`. The command writes to the streams of the node, which the
    trace does not read: the case has no stdout and no stderr, and a check
    of them is an error. The trace marks each input that the case cannot
    give: no `args` (the command then reads `sys.argv`), `args` that are not
    a list or a tuple (for example a text: click makes a list of its
    characters), `prog_name`, `complete_var`, `standalone_mode` or
    `windows_expand_args`
    that is not the default, another argument of `Command.main`, the
    argument `-` (the stdin of the node), the environment variable
    `NO_COLOR` (the CLI reads it; the case runner does not give it), and a
    `unittest.mock` patch of the node before the call (the case runs with
    no patch). A command that returns with no `SystemExit` is an error.
    Proof node: `formatters_test.py::test__cli__fix_no_corrupt_file_contents`
    (`fix --force --dialect postgres --disable-progress-bar --nocolor` in the
    temporary folder: exit code 1, and `testing.sql` does not change).
  - `get_config` call (`get_config(extra_config_path, ignore_local_config,
    **kwargs)` of `sqlfluff.cli.commands`, which returns a config): the case
    `lint [options] -` with an empty stdin in the sqlfluff root. Each
    command loads its config with `get_config` and the options of the
    command, so the options are a model of the arguments
    (`oracle.get_config_argv`): `--config P` for `extra_config_path` P (a
    path in the sqlfluff root), `--ignore-local-config`, `--nocolor` or
    `--color` for `nocolor` True or False (only a bool: 1 is not True), `-v`
    for each level of `verbose`,
    and `--dialect`, `--templater`, `--rules`, and `--exclude-rules` for a
    text; an argument of None gives no option. `require_dialect` must be
    False (each command gives False). The proof: the trace runs that case in
    process (`cli`) and records the config of each `get_config` call of the
    run (the lint command has 2); the oracle maps the call only if the run
    has a `get_config` call, gives no exception, and each config of the run
    is the config of the call: each value (`_configs`), the overrides,
    `extra_config_path`, and `ignore_local_config`. The compare is exact
    (the JSON text of the 2 configs with their keys in order): True is not
    1, and 1 is not 1.0, which are equal in Python. The outputs of the case
    are those of that run. Proof node:
    `commands_test.py::test_cli_get_default_config` (`lint --config
    test/fixtures/config/toml/pyproject.toml --ignore-local-config -`:
    verbose 2 from the config file, thus the command prints the config, with
    `nocolor: True` and `verbose: 2`; exit code 2, no dialect).
  - Maps of T21:
  - Call in the submodule root with a temporary folder (a CLI call or a
    command call; `oracle._in_root`): if the `cwd: tmp` case is not the call
    (another argument is a path in the root; or the folder has a config or
    ignore file, and the run of the call in the folder gives other outputs,
    gives an error, or is not in the trace, as for a command call), the
    case is the call as it ran: `cwd: sqlfluff` with `tmp_folder: true`,
    the folder as `{tmp}` in argv and in stdout and stderr, the files of the
    folder before the call as `files`, and the files after the call as the
    outputs of the `files` check. This map needs no model: the case has the
    working folder, the argv, and the files of the call. A `cwd: tmp` case of
    such a call is an error with the reason, as before T21. A call with a
    worker pool of the sqlfluff runner and a config or ignore file in the
    folder is always a case in the root: the order of the files in its
    output can change between 2 runs, so the run in the folder is no proof
    (data, 2026-12-02: in 3 of 12 traces of such a call with sqlfluff, the
    call and its run in the folder gave the 2 files in another order).
    Examples: `lint
    A.sql B.sql --format F --write-output {tmp}/outfile.json` (2 paths in
    the root and an output file in the folder), and `lint --dialect ansi
    {tmp}/query.sql` with a `pyproject.toml` in the folder that sqlfluff
    cannot read (in the root: `User Error: ...` on stderr; in the folder:
    `Error loading config: ...` on stdout). Proof node:
    `commands_test.py::test__cli__command_lint_serialize_multiple_files[outfile-github-annotation]`
    (exit code 1, and the output file is JSON whose records name 2
    different SQL files: the `parsed` matcher).
  - File that is not UTF-8 text: the trace and the case give its bytes
    (`{base64: ...}`), in the files before the call and after it. Before
    T21, such a file was an error of the trace. Example:
    `test_encoding[utf-32-utf-32]` (3 calls on a UTF-32 file; the fix writes
    UTF-32 again).
  - Worker processes of a CLI call: with more than 1 process (for example
    `lint --processes 2` or `-p 2`), the sqlfluff runner makes a pool of
    worker processes (`MultiProcessRunner`, multiprocessing with the start
    method `spawn`: new Python processes). They are a part of the command,
    as in a run of the binary, so the case is the CLI case of the call. The
    proof: the trace records the size of each such pool of the call
    (`pools`), and each new Python process that starts in the call with its
    kind (`processes`; `trace/s7trace.py` reads the command line of the
    process: `worker`, a process of a multiprocessing pool; `tracker`, the
    resource tracker of multiprocessing, which the first pool of a Python
    process starts; else `other`). The oracle maps the call only if each
    process is a worker or the tracker, the call has no more workers than
    its pools have, and at most 1 tracker (`oracle._pool_processes`). A
    worker that the pool stops before it starts Python has no record, so the
    call can have less workers than its pools have. With `--rust`, the
    trace gives each worker the Rust settings before the worker runs
    (`force_rust`, as the main process), and the worker writes each parse
    run with its parser to the process log; these runs count in the parse
    runs of the trace. The oracle checks that each worker of a `--rust`
    trace has the Rust settings and that no worker of a sqlfluff trace has
    them. Data (2026-12-02) for `lint --quiet --disable-progress-bar
    --processes 2 test/fixtures/linter/indentation_error_simple.sql
    test/fixtures/cli/fail_many.sql`: the `sqlfluff-rs` binary with its
    config layer prints the CP01 description `Keywords must be consistent.`
    (Rust rules), the `--rust` trace before T21 printed `Keywords must be
    consistently upper case.` (its workers did not have the Rust settings),
    and the `--rust` trace of T21 prints `Keywords must be consistent.`.
    Proof node: `commands_test.py::test__cli__command_lint_parse[command20]`
    (`lint -n --ignore linting -p 2` with 2 files: exit code 0).
- Nodes: each converted node and each `python-internal` node of the runner
  report (`results/S7-tests/report.json`).
- Checks for each tool (`sqll_harness/s7_tests/oracle.py`):
  1. The cases of a node have the inputs of the cases of its traced calls,
     in order (see "Maps").
  2. The checks of the cases on the traced outputs give the pytest outcome
     of the node: pass if it passed, fail if it failed. A failed node can
     stop before its last calls; then a traced case must fail.
  3. The pytest outcome is the status of the node for the tool in the
     report.
  4. A check cites each assert of the source test (`asserts`), or a row of
     [s7-tests-not-reproduced.md](s7-tests-not-reproduced.md) has it. A
     citation must name an assert of the test.
  - A `python-internal` node passes and has no traced CLI or simple-API
    call (T20: and no command or `get_config` call). A Linter or test helper call is an error if the node patches
    nothing with `unittest.mock` (T8). With the tool sqlfluff (no
    sqlfluffrs), the node can skip with the reason `Skipped: Rust parser not
    available` and no traced call; with `sqlfluff-rs` it must pass. Thus the
    9 mock and spy nodes of the Rust dispatch tests are checked with
    `sqlfluff-rs`.
- Fail-closed checks (each is an error and exit code 1): a program start, a
  fork, or a new Python process in a node or outside the nodes (T21: but
  the worker processes of the sqlfluff runner in a CLI call, see "Maps of
  T21"); a sqlfluff
  CLI command (`Command.main`, `get_config`) that runs in another traced call
  than a CLI or command call (T20: outside each traced call it is a command
  or `get_config` call), or a simple-API config (`get_simple_config`) that
  runs outside a traced call of its kind (an untraced call); a Linter render or parse (`Linter.render_string`,
  `parse_rendered`) outside each traced call in a converted node or outside
  the nodes, for example `Linter.parse_string` (a `python-internal` node
  can have it); a traced call outside the nodes; a node of the report
  that the trace does not have; a node that the oracle did not ask for; a
  report that is not of the case files; a collection error; a pytest
  outcome that is not passed or failed (a failed setup or teardown is the
  outcome error, also after a call that passed); a call input that the
  oracle cannot map; a check that has no traced output; a sqlfluff config in the
  submodule root; with `--rust`, a run of the Python parser or no run of
  the Rust parser; a row of the not-reproduced record before the pointer
  section in `harness/not-reproduced.md` (decision 4).
- The maps also give these errors: a config that the config model does
  not map (see "Config model") or that the CLI does not load again as the
  same config; a config change after the Linter was made; a Linter string
  method or
  option that the map does not know (only `fname`, `config`, `encoding`,
  and `stdin_filename` with their defaults, and any `fix`); a Linter
  argument other than `config`, `dialect`, `rules`, and `exclude_rules`;
  Linter arguments with a config, or with no proof of their config, or
  with overrides that are not the arguments (T17); an error of
  `FluffConfig.from_path` or `from_root` (config files, T19), of
  `FluffConfig` with `extra_config_path`, `ignore_local_config`, or
  `plugin_manager`, of `FluffConfig.from_string` with another override, and
  of a construction whose inputs the config model cannot give (T19); a
  simple-API parse with a config that raised, with `config_path`, with a
  config that the model does not map, or whose CLI run gives another tree
  (T19); a test helper that the
  map does not know, or with no inner call, more than one, or another
  call than its arguments give (T17); an error call of another function,
  with no CLI input, or whose CLI run does not give the same error first
  (T17); an override other than `dialect`,
  `rules`, and `exclude_rules` in a Linter path call; a command call with an
  input that the trace marks, with a stdin, with no `SystemExit`, or with a
  stdout or stderr check (T20); a `get_config` call that raised (for example
  `SystemExit` of an unknown dialect), in another folder than the sqlfluff
  root, with `extra_config_path` in a temporary folder or not a text, with
  `ignore_local_config` that is not a bool, with an argument that no option
  of the map gives, with `require_dialect` True, with a config that the
  trace could not read, with no CLI run, or whose CLI run did not run, runs
  another argv or stdin, raises, has no `get_config` call, or gives another
  config (T20); a simple-API call
  with a config and with `config_path` or `fix_even_unparsable`, or with
  no inner Linter string call or more than one; 2 temporary folders in one
  CLI call; a temporary folder in the middle of an argument; a `cwd: tmp`
  case of a call in the submodule root that such a case cannot give, and a
  case in the root with no `tmp_folder` for a call with a temporary folder
  (T21); a CLI call with a new Python process that is not a worker of a pool
  of the sqlfluff runner (also a pool of the node), with more workers than
  its pools have, with pool sizes that are not counts, or with 2 resource
  trackers; a new Python process of a command call (`Command.main`) or
  outside each CLI call; a program start or a fork in a CLI call; a worker
  process whose Rust settings are not those of the tool of the trace (T21).

- Asserts (`sqll_harness/s7_tests/asserts.py`): the finder reads the test
  source with `ast`. An `assert` statement has the id `L<line>`. A known
  helper gives one id for each check that it makes: `invoke_assert_code`
  gives `L<line>:ret_code`, and `L<line>:assert_stdout_contains` and
  `L<line>:assert_stderr_contains` if the call gives them.
  `assert_rule_raises_violations_in_file` (T17) gives `L<line>:violations`
  (its one assert: the set of the violations of the file is the
  `violations` argument), only if the module imports it from
  `sqlfluff.utils.testing.rules`. `pytest.raises`,
  `pytest.warns`, and `pytest.fail` give `L<line>:raises`, `:warns`, and
  `:fail`. The finder also reads each function of the same module that the
  test calls. It fails closed on an unknown function with "assert" in its
  name, and on a function that the module imports from
  `sqlfluff.utils.testing` or from the test package and that it does not
  know.
- Results: `results/S7-tests/oracle.json` (the result of the checks) and the
  traces `oracle-trace-sqlfluff.json` and `oracle-trace-sqlfluff-rs.json`.
  `harness/tests/test_s7_tests_oracle.py` runs the oracle again and compares
  the result (CI unit tests), and has the mutation tests. It also runs the
  oracle script on the recorded traces: exit code 0, and exit code 1 for
  each of the 4 checks (a changed case input, a failed check, a changed
  report status, an assert with no citation). For the maps, exit code 1 for
  a changed config value, a changed stdin, a changed file content, a missing
  file check, a config key that the map does not know, and an untraced
  Linter call. A test runs trace-nodes on a small test tree with each new
  map and each refused call. For the maps of T17, a test runs trace-nodes on
  a second test tree, and the oracle script on its trace: exit code 0, and
  exit code 1 for a changed input of each map. For T18 (convert the rule
  tests, part 3, the Jinja rule nodes; goal: each rule node that needs the
  Jinja templater is a black-box case marked for the Jinja templater stone),
  the config model test has each extra key and each refused key, a test runs
  trace-nodes on a third test tree (the extra keys, a config file in a
  temporary folder of a call in the root, and 3 refused calls: other outputs
  of the run in the folder, a Python function in the Jinja context, and
  another Jinja key), and the oracle script gives exit code 1 for a changed
  Jinja context, layout key, or folder config file, and for a missing run in
  the folder, an error of it, or other outputs of it. For T8 (Rust dispatch
  tests cp01, cp03, cp04: classification and conversion), a test runs
  trace-nodes on a fourth test tree (an error of `FluffConfig.from_string`
  that maps, one with overrides that is refused, a spy node, a node with a
  Linter string call and no mock, and a skip with the Rust reason and with
  another reason), and the mutation tests refuse a changed function or file
  of the CLI run of that error, a mock node with no `mocks`, and a skip with
  another reason, with a traced call, or with `sqlfluff-rs`. For T22
  (convert the rule tests, part 3; goal: each other rule node, not Rust
  dispatch, is a black-box case or is excluded with a class), the config
  model test has the key `capitalisation_policy` of the functions and 2
  refused keys, a test runs trace-nodes on a fifth test tree (a fix run with
  other violations than a lint run that reads only `fix_string`, a fix run
  with the same violations, the error of the functions key, and 6 refused
  calls: a read of `violations`, of `check_tuples`, and of `__iter__`, a
  `lint_string_wrapped` fix run, the key in another section, and another key
  of the functions), and the oracle script gives exit code 0 on that trace,
  and exit code 1 for a changed input of each map and for each refused call.
  On the recorded traces, the oracle script gives exit code 1 for a changed
  input of each new case, a lint case of the fix-only call, a read of
  `violations` or `__iter__`, no `reads`, a `lint_string_wrapped` call, and
  the key in another section. For T19 (trace oracle and case runner,
  extension 4), the config model test has `input_text` and its refusals, a
  test runs trace-nodes on a sixth test tree with each tool (sqlfluff and
  `sqlfluff[rs]`): 5 nodes that map (the error of
  `FluffConfig(configs=...)`, of `FluffConfig(overrides=...)`, of
  `FluffConfig.from_kwargs(rules=...)`, and of `FluffConfig.from_string`
  with a `dialect` override, and a simple-API parse with a config) and 11
  refused calls (an error of `from_path`, of `from_root`, of `FluffConfig`
  with `extra_config_path`, of a config with a list value, of `from_string`
  with another override, an error that the CLI gives in another way, an
  error of `verify_dialect_specified` outside a construction, a parse that
  raised, a parse with `config_path`, a parse with a key that the model does
  not know, and a config that returned, which has no traced call). The
  oracle script gives exit code 0 on that trace, and exit code 1 for a
  changed input of each map, for another parse tree, and for each refused
  call. On the recorded traces of the 2 proof nodes, the oracle script gives
  exit code 1 for a changed config file, a changed lint option, a CLI error
  that names another file, from another function, or not first, the names
  of the configs in an error of `from_kwargs`, and no CLI input. For T20
  (trace oracle and case runner, extension 5), a test runs trace-nodes on a
  seventh test tree with each tool: 5 nodes that map (a command in its
  temporary folder, in the sqlfluff root, and through the group `cli`, and 2
  `get_config` calls, one with each option of the map) and 23 refused calls
  (a command call with `prog_name`, `standalone_mode=False`, no `args`,
  `args` that are a text, `complete_var`, `windows_expand_args=False`,
  another argument of `Command.main`, the argument `-`, `NO_COLOR`, a
  `unittest.mock` patch, 2 temporary folders, a path in the sqlfluff root
  with a temporary folder, and a config file in a temporary folder with the
  sqlfluff root as the working folder (a command call has no run in the
  folder); a `get_config` call that exits, with `require_dialect` True,
  with another argument, with a config file in a temporary folder, in
  another folder, with `ignore_local_config` None, with a path object as
  `extra_config_path`, with `nocolor=1`, with `verbose=0`, and with a list
  of rules), and a stdout check of a command call. The oracle script gives
  exit code 0 on that trace, and exit code 1
  for a changed input of each map, another config in the CLI run, and each
  refused call. The tree node of T3 with untraced calls now runs a command
  in a Linter string call (a command call of a node is a traced call now).
  On the recorded traces of the 2 proof nodes, the oracle script gives exit
  code 1 for a changed argv, file, or folder of the command case, a changed
  option or stdin of the `get_config` case, `NO_COLOR`, a stdin, or no
  `SystemExit` of the command call, another config, argv, stdin, or
  exception of the CLI run, a CLI run that did not run, no `get_config` call
  in it, no CLI run, a `get_config` call that raised, has another argument,
  has a flag value that is not a bool, or has a config that the trace could
  not read, a config of the CLI run with a value of another type (1, not
  True) or with another structure of the keys, and a `python-internal` node
  with a command or `get_config` call.
  `test_s7_tests_runner.py` tests the layer in a copy of the `--config` file
  of a case (the copy is not in the folder of the case), each refused form,
  each refused file (6 files with a path key, a file that is not INI, a
  `[sqlfluff]` line that is the text of a value, and a value at a table of
  `tool.sqlfluff.core`), an output that names the copy (stdout and stderr),
  and 2 files with a path key of another tool, which get the layer. For T21,
  a test runs trace-nodes on an
  eighth test tree with each tool: 7 nodes that map (2 paths in the root and
  an output file in the folder, with a text matcher on the file; the format
  `none`, which writes no file; a `pyproject.toml` in the folder that
  sqlfluff cannot read, with other outputs of the run in the folder; a
  command call with a path in the root and a file in the folder; a UTF-32
  file before and after a fix; `lint --processes 2`, whose workers have
  the Rust settings with `sqlfluff[rs]` and print the CP01 description of
  the tool; and `lint --processes 2` with a `.sqlfluff` file in the folder,
  whose record has the pool and the workers of the run in the copy of the
  folder, and whose case is in the root with the folder) and 3 refused calls (a Python process in a CLI call that is not
  a pool worker, a pool of the node in a CLI call, and the worker processes
  of a command call). A `cwd: tmp` case of each call that ran in the root is
  an error with the reason, and a text matcher on the UTF-32 file fails. With
  each oracle tool, the
  oracle script gives exit code 0 on that trace, and exit code 1 for a
  changed input of each map (13 changes), for each changed process record of
  the call with the pool (10 changes: more workers than the pool has, no
  pool, a pool size that is not a count, pools that are not a list, a
  process of another kind, a process with no kind, a process record that is
  not a mapping, 2 resource trackers, and a worker with other Rust settings
  or with an error of them), and for each refused call. A test of
  `process_kind` (`trace/s7trace.py`) gives the kind of 16 command lines:
  only a child process of multiprocessing with the start method `spawn` (its
  code and the argument `--multiprocessing-fork`) is a worker, only the
  resource tracker of multiprocessing is a tracker, and each other command
  line is the kind `other`, which the oracle refuses. The tree
  nodes of T18 and T20 for a call in the root with a temporary folder
  (`test_tmp_config_root_other_outputs`, `test_command_root_and_tmp`, and
  `test_command_root_config`) keep their error for a `cwd: tmp` case, and
  now also map to a case in the root with the folder. On the recorded traces
  of the 2 proof nodes, the oracle script gives exit code 1 for a case in the
  root with no folder, a case in the folder, a changed output file, a file
  that the call did not have, a changed matcher, another content, or no
  check of the output file, a changed number of processes, more workers
  than the pool has, no pool, a process that is not a pool worker, a second
  resource tracker, a worker with the Rust settings in the sqlfluff trace
  (and with no Rust settings, or an error of them, in the `sqlfluff[rs]`
  trace), a Python process of the node outside the CLI call, a sqlfluff
  config above the folder, a call with no path in the root, an output file
  that is not UTF-8 text, and no output file. `test_s7_tests_cases.py` tests
  each new rule of the loader (14 refused case files; and a case in the root
  with a folder, bytes, and a text matcher, which loads, with 3 refused
  changes of it). `test_s7_tests_runner.py`
  tests a case in the root with a folder (the working folder, `{tmp}` in the
  output, a changed file, a new file with a matcher, and a new file with no
  check), the bytes of a file that is not UTF-8 text (the input, the changed
  file, and the read of the folder), a text matcher and bytes in the files
  check, and the layer keys in a UTF-16 file, in a UTF-32 file, and in the
  folder of a case in the root (each an `error`).

### Config model

`scripts/s7-tests/s7config.py`. A Linter string call uses the config
of its Linter and reads no config file. The case gives that config as a
`.sqlfluff` file in its temporary folder, and the CLI loads it with the
defaults (`FluffConfig.from_root` in the folder, with an empty home).

- The trace takes the values of the config of the Linter (`_configs`) when
  it calls the method. The text has each value that is not the value of
  the default config (`FluffConfig()` with no input; with `--rust` it has
  the Rust settings, which the runner gives as a layer). `core` keys go to
  `[sqlfluff]`, the other keys to `[sqlfluff:<section>:...]`. The
  derived keys (`color`, `rule_allowlist`, `rule_denylist`,
  `dialect_obj`, `templater_obj`) are not in the text: the CLI derives
  them again from the other keys.
- A value is `True`, `False`, `None`, an integer, a float, or one line of
  text. sqlfluff `coerce_value` must load the text as the same value of
  the same type. Thus `set_value(..., True)`, which stores `1`, gives `1`.
- Extra keys (T18 (convert the rule tests, part 3, the Jinja rule nodes;
  goal: each rule node that needs the Jinja templater is a black-box case
  marked for the Jinja templater stone)): the default config does not have
  them, but the map knows them (`EXTRA_KEYS`): each key of
  `[sqlfluff:templater:jinja:context]` (the Jinja context), the 6 Jinja
  delimiters of `[sqlfluff:templater:jinja]` (`variable_start_string` to
  `comment_end_string`), and the 9 keys of a layout type
  (`[sqlfluff:layout:type:<type>]`, the keys of
  `ALLOWABLE_LAYOUT_CONFIG_KEYS` of sqlfluff, for example `align_scope`).
  sqlfluff reads them with `get_section`. The proof checks each value as for
  the other keys. T22 (convert the rule tests, part 3; goal: each other rule
  node, not Rust dispatch, is a black-box case or is excluded with a class)
  adds 1 extra key: `capitalisation_policy` of
  `[sqlfluff:rules:capitalisation.functions]`. The rule
  `capitalisation.functions` (CP03) reads `extended_capitalisation_policy`,
  so the default config does not have it. `RuleSet.get_rulepack` reads the
  section of each rule with `get_section`, checks the value, and gives each
  key of the section to the rule. `capitalisation_policy` in another section
  that the default config does not give it (for example
  `capitalisation.types`) is still an error.
- It fails closed on: a key that the default config does not have and that
  is not an extra key, a missing default key, a value that is not a
  scalar (for example a list or a Python object), a key that ends with
  `_path` or `_dir` (sqlfluff resolves it relative to the file), and a name
  that an ini file cannot give.
- Proof: the trace writes the text to a new folder, loads it as the CLI
  does, and records each key whose value is not the value of the Linter
  config (`config_proof`). The oracle maps the call only if there is none.
  Thus a `set_value` of a key that FluffConfig derives other keys from
  (for example `["core", "rules"]`) is an error.
- The trace also takes the values when the Linter is made. If they changed
  before the call, it is an error: the Linter keeps the dialect and the
  templater of its config.
- That the CLI options of a case (`-f json`, `-`) do not change the lint
  result is a model of sqlfluff, as for the Linter path map.
- Linter arguments (T17): the config of `Linter(dialect=..., rules=...,
  exclude_rules=...)` is the config of the model, after the trace proves
  that it is `FluffConfig(overrides=<the arguments>)`.
- Error call (T17): the CLI input is the `.sqlfluff` file of the model of
  the config of `get_rulepack`, with the same proof. The proof of the map
  is the error of the CLI run, not a model.

### Limits of the oracle

1. Inputs. The oracle maps only these calls (T3: trace oracle with
   fail-closed checks; goal: each case agrees with a trace of its original
   pytest node; and T16: trace oracle and case runner, extension 1; goal:
   the trace oracle maps and proves the calls that the remaining rule nodes
   use, and fails closed on each other call). Each other call is an error:
   - CLI: a sqlfluff command with string arguments and an optional stdin; no
     `env` and no other argument of `invoke`. It runs in the submodule root,
     or with one temporary folder of the node (a `cwd: tmp` case, or a case
     in the root with the folder, see "Trace oracle"). A `cwd: tmp` case of
     a call in the root with a config or ignore file in the folder
     needs the run in the folder (T18 (convert the rule tests, part 3, the
     Jinja rule nodes; goal: each rule node that needs the Jinja templater
     is a black-box case marked for the Jinja templater stone)); the proof
     is that run in process, not a run of the binary in the folder. A
     temporary folder that pytest or the test makes in another way (for
     example `tmp_path_factory`) is not `{tmp}`, so the case inputs do not
     agree.
   - Call in the submodule root with a temporary folder (T21): the case has the working folder, the
     argv, and the files of the call, but the folder is a new folder with
     another name: the trace and the runner write `{tmp}` for it in the
     outputs. The map does not check the folders above the folder of the
     runner (the trace checks those of the node); the runner checks them
     for each `tmp_folder` case and fails closed on a config or
     ignore file there (see "Case runner"). The trace reads the
     folder before and after the call, not the submodule: a call that
     writes a file in the submodule root (for example `--write-output
     out.json`) is seen only by `scripts/check-submodule`. The oracle
     chooses the form of the case from the trace (a `cwd: tmp` case if that
     run is the call, else a case in the root); the author cannot choose
     it.
   - File contents (T21): the trace and the runner compare the bytes of
     each file of the folder. A text matcher of a new or changed file reads
     only its text, so it can be weaker than the content (limit 3): for
     example `startswith` and `contains` do not prove the number of records
     of a JSON file; the structural matcher `parsed` does (see "Case
     format"). `parsed` and `lines` only count: an assert on a value (for
     example the `version` of a SARIF file) needs `json`, `equals`, or a
     weaker text matcher, and an assert that changes the text before it
     counts (for example `outfile-github-annotation-native`, which deletes
     only an empty last line) is not one `lines` check. The task that
     converts such a node records each difference (limit 3). The file mode
     and the file times are not in the case.
   - State of the node that the trace does not see: the trace marks a
     `unittest.mock` patch and `NO_COLOR` only for a command call (T20). A
     `monkeypatch` of the node, or a mock patch in a node with a CLI call,
     is not an error of the oracle. Example:
     `test__cli__command_invalid_pyproject_toml_user_error` replaces
     `load_config_at_path` with `monkeypatch`, so that the home folder gives
     no config. The trace and the runner run with an empty home folder, so
     that patch changes nothing there; the task that converts the node
     records this (limit 3: the reviewer checks it).
   - Simple API: `lint` and `fix` with `sql`, `dialect`, `rules`, and
     `exclude_rules`, in the submodule root, and no `config_path` or
     `fix_even_unparsable`. A `dialect` of None is `ansi`, as in the simple
     API. This is true only because the submodule root has no sqlfluff
     config and the home folder is empty; the oracle checks the root. With
     `config`, the call is its inner Linter string call.
   - Linter path: `Linter(config=FluffConfig.from_path(D))`, then
     `lint_path(P)` or `lint_paths([P])` with no option, where D is the
     folder of P. The oracle maps it to the CLI case `lint -f json P`. The
     exit code is 1 if the result has a violation, else 0, as the lint
     command computes it. That the CLI loads the same config for P as
     `from_path(D)` is a model of sqlfluff, not a trace. A config from
     overrides only (`dialect`, `rules`, `exclude_rules`) gives these
     options as lint options; the trace proves that the config is
     `FluffConfig(overrides=<them>)`.
   - Linter string: `lint_string` and `lint_string_wrapped` of a Linter
     with only a config, with the default options, in the submodule root.
     With `fix=True`, the violations of the fix run must be those of a lint
     run, or (T22) the call is `lint_string` and the node reads only
     `fix_string` of the result. The trace sees only the reads through the
     result object (each attribute and each special method of the list in
     `trace-nodes`). A read inside a method of the result that the node
     calls is a part of that call: the map allows only `fix_string`, whose
     text is the stdout of the fix case.
     The map from the config to the `.sqlfluff` file is the recorded config
     model, and the trace proves it for each call. The exit codes and the
     fix stdout are a model of the lint and fix commands, as for the Linter
     path map.
   - Linter arguments (T17): `dialect` (a text), `rules`, and
     `exclude_rules` (lists of texts), with no config and no other argument.
   - Test helper (T17): only `assert_rule_raises_violations_in_file`, with
     one Linter path call. Each other helper of
     `sqlfluff.utils.testing.rules` is not traced; the asserts finder fails
     closed on it.
   - Error call (T17): only an error of `RuleSet.get_rulepack` and of a
     Linter construction, outside each traced call, whose config the trace
     can give to the CLI, and only if the CLI run gives the same error
     first. The case is `lint -` with an empty stdin; the map does not
     prove that other commands give the error. An error of another
     function is not traced: the node has no call for it, and the assert
     citations (limit 3) are the check.
   - Error of a FluffConfig construction (T8 and T19: trace oracle and case
     runner, extension 4): only `FluffConfig` (configs and overrides),
     `from_kwargs`, and `from_string` (with no override, or with the
     overrides `dialect`, `rules`, and `exclude_rules`). The `.sqlfluff`
     file of `FluffConfig` is a model of its inputs, not a proof of a
     config: the construction gives no config. The proof is the error of
     the CLI run: the same type and message (the first line), from
     `FluffConfig.from_root` or `FluffConfig.verify_dialect_specified`. The
     map allows one difference of the message: the name of the configs or
     the overrides of `FluffConfig` in the test, and the name of the file
     of the case in the CLI. An error of `from_path` or `from_root` (config
     files of a folder tree) is recorded and refused: the trace gives no
     folder tree to the CLI.
   - Simple-API parse with a config (T19): `sqlfluff.parse` with `sql` and
     `config` (the simple API ignores `dialect`), no `config_path`, in the
     submodule root. The proof is the CLI run in process (limit 6): its
     parse tree must be the tree that the call returned. A call that raised
     (`APIParsingError`) is refused: the parse command gives a tree with
     unparsable parts and no such error.
   - A FluffConfig loader call that returns (for example
     `FluffConfig.from_string`, `from_path`, `from_kwargs`, or
     `FluffConfig(...)`) is not a traced call (T19). The test reads the
     config object in Python (`get`, `get_section`, and the templater
     object). The CLI shows such a config only by its effect on a command
     (the Linter maps of T3, T16, and T17) or in the verbose output (`-vv`,
     "Raw Config"), which prints each key of the internal config of sqlfluff
     (for example `rust_parser_max_iterations`) and is not a behavior of the
     config files. Thus a case of such a node has no traced call, and the
     oracle fails closed on it (limit 2). The other functions of the config
     tests (the loader functions of `sqlfluff.core.config.loader`,
     `validate_config_dict`, `iter_intermediate_paths`, `paths_from_path`)
     are not traced either.
   - Command call (T20): `Command.main` of a sqlfluff command with a list of
     texts and no other argument, in the submodule root or with one
     temporary folder, as a CLI call. The trace does not read the streams of
     the command (they are the streams of the node, for example `capsys`),
     so the map gives no stdout or stderr: the trace sees only the exit code
     and the files. The command runs with the process state of the node: the
     trace marks the environment variable `NO_COLOR` and a `unittest.mock`
     patch, but not other state (for example another environment variable,
     a global of sqlfluff, or a `monkeypatch` of the node). A node that sets
     `os.environ` and does not restore it (`test__cli__command_lint_nocolor`
     sets `NO_COLOR`) changes the later nodes of the same trace run: a
     command call of a later node is then refused.
   - `get_config` call (T20): only a call that returns, in the submodule
     root, with the arguments of the option table. The case is `lint
     [options] -`; the map does not prove that other commands load the same
     config. The proof compares the config objects of the call and of the
     CLI run (limit 6: the run is in process); the checks of the case read
     only what the lint command prints (for example the "Raw Config" of
     `-vv`). A config value that no output of the case shows is an assert
     with no citing check (limit 3 and the not-reproduced record).
   - Each other call that raises, or a CLI command that ends with an
     exception other than `SystemExit`, is a failed check. Thus a node
     that expects such an exception is an error now.
   - Each other Linter method (for example `parse_string`) is an untraced
     Linter call. Other Python calls of the test are not traced; the
     assert citations (limit 3) are the check for them.
2. Order. The cases of call i follow the cases of call i - 1: a Linter
   string call with `fix=True` gives 2 cases (only the fix case if its
   violations are not those of a lint run, T22), each other call 1. A node
   with more cases from its calls than cases is an error.
3. Meaning. The oracle checks that each assert has a citation to a check
   that exists. It does not check that the check means the same as the
   assert; the reviewer checks this. Checks 2 and 3 find a check that is
   weaker or stronger than its assert only if the node outcome changes.
   The checks of a test helper case (T17) are a model of the assert of the
   helper, which the finder does not read.
4. Asserts. The finder does not read fixtures (for example the autouse
   fixture `fail_on_parse_error_after_fix` of `test/conftest.py`), functions
   of other modules that are not test helper modules, or code in strings.
   It lists each assert of the function, also an assert in a branch that
   does not run for one parameter.
5. Processes. The trace does not record calls in another process. A node
   that starts a process is an error, so the oracle cannot prove it, but
   for this map of T21: the
   worker processes of the sqlfluff runner in a CLI call (`CliRunner.invoke`)
   are a part of the call. The trace knows a worker by the command line of
   the process (a multiprocessing child with the start method `spawn`), and
   the pool by the call of `MultiProcessRunner._create_pool` in the main
   process; it does not prove that a worker is of that pool, only that the
   call has no more workers than its pools have. A pool of the node in the
   same call is an error only if it makes more workers than that. The
   process log has a line for a process only after its Python starts: a
   worker that the pool stops before that has no line (it ran no task), so
   the number of the recorded workers can change between 2 runs of the
   trace. The resource tracker is a process of the pytest process, not of
   one call: only the first call with a pool in a trace run has its record.
   The run of a call in a copy of its temporary folder (`cwd_outputs`) is
   in the record of that call: its pool and its workers count with those of
   the call. The sqlfluff runner gives the result of each file when its
   worker ends (`imap_unordered`), so the order of the files in the output
   of a call with a pool can change between 2 runs: a check of such an
   output must not need the order, and the run in the folder is no proof
   for such a call (see "Maps of T21"). With `--rust`, a worker writes its line after it gets the Rust
   settings; a worker with an error of them is an error of the trace. The
   map does not know the worker processes of a command call
   (`Command.main`), a fork, or a program.
   With `fix=True`, the trace runs one more lint of the Linter in the node
   (to compare the violations), for each CLI call in the root with a config
   or ignore file in its temporary folder it runs the call again in a copy
   of the folder (T18 (convert the rule tests, part 3, the Jinja rule nodes;
   goal: each rule node that needs the Jinja templater is a black-box case
   marked for the Jinja templater stone); with the same save and restore of
   the CLI state), and it loads the `.sqlfluff` file of each Linter string
   call and makes `FluffConfig(overrides=...)` for each Linter path call
   with overrides and each Linter with Linter arguments. For each error
   call, it runs `lint -` in process in a new folder (T17). That CLI run
   changes process state outside its result: the `sqlfluff` loggers
   (`propagate=False`, a log handler, levels) and the globals of colorama
   (`colorama.init`). The trace saves this state before the run and restores
   it after (a node of the T17 test tree checks it). T19 (trace oracle and
   case runner, extension 4) adds the same CLI run (`lint [options] -`) for
   an error of a FluffConfig construction, and a run of `parse -f json -` in
   a new folder for each simple-API parse with a config, with the same save
   and restore. T20 (trace oracle and case runner, extension 5) adds the run
   of `lint [options] -` in the sqlfluff root for each `get_config` call,
   and restores one more global after each CLI run of a proof: the progress
   bar setting of sqlfluff (`progress_bar_configuration`), which each
   command sets. The CLI runs of the
   templater map (limit 10, scope `s6`) save and restore the same state
   (the teardown of each node of the test tree of the templater map,
   `harness/tests/fixtures/s6/tree/`, checks it). These calls read no
   file of the submodule, and the test does not see their results.
6. In process. The trace runs the CLI in the pytest process
   (`CliRunner`), not as a binary. Check 3 compares the binary run of the
   runner with it only by the node status.
7. Tools and classes. The oracle checks sqlfluff and `sqlfluff[rs]` (the
   scope `s6`: only sqlfluff). It
   does not check sqruff, the `sqruff` translations, or the classes
   `needs-python-runtime`, `engine-comparison`, and `environment`. The
   review of the exclusion list checks them. For the Rust dispatch nodes, a
   harness test also checks the class `engine-comparison` from the test
   source (T8). The 9 mock and spy nodes skip with sqlfluff (no
   sqlfluffrs); only the `sqlfluff-rs` trace runs them.
8. `--rust` gives the Rust settings to each FluffConfig, as the S1 oracles
   do. The runner gives them with `--config` (`harness/sqlfluff-rs.md`); for
   a case that gives `--config FILE`, in a copy of FILE (T20, "Case
   runner").
   `force_rust` puts them under the configs of the test, so a test setting
   wins; the runner gives no layer to a case that sets each layer key (T8,
   "Case runner"). `force_rust` is a change of the Python process: a worker
   process of the sqlfluff runner is a new Python process, so the trace
   gives it the same change when it starts (T21, limit 5). In a run of the
   binary, a worker makes the config of each SQL file with the path of the
   `--config` file of its command (`FluffConfig.make_child_from_path`), so
   it has the layer (data: "Maps of T21").
9. Files in the submodule. `trace-nodes` runs the nodes in place, in the
   submodule. Some `cli` nodes that are not converted write files there
   that git ignores. Data (2026-11-17, review round 2 of PR #101): a trace
   of the 295 `cli` nodes of `scope.json` with the sqlfluff oracle wrote 4
   ignored files (`test.csv`,
   `test/fixtures/linter/multiple_sql_errors_fix.sql`,
   `test/fixtures/linter/sqlfluffignore/path_b/query_c_fix.sql`, and
   `test/fixtures/linter/whitespace_errors_fix.sql`), and then
   `scripts/check-submodule` gave exit code 1. The oracle traces only the
   converted nodes and the `python-internal` nodes, so CI and the recorded
   results do not change. After a local trace of other nodes, remove the
   files that `scripts/check-submodule` lists before the next oracle run. A
   later task can add a check that does this.
10. Templater map (scope `s6`). The proof compares the templater call of
    the CLI run with the call of the test; the parse and the lint of the
    CLI run are not a part of the test. The CLI runs in the pytest process
    (limit 6); the stderr of an uncaught exception is a model (its last
    traceback line). The `dialect = ansi` of a call with no config is a
    model that the proof checks only for the templater output. A
    `process()` call does not lint. A `lint` case (the map of a
    `SQLTemplaterError`) runs the default rules of its config; its checks
    are the exit code and the violations that `select` gives with the code
    `TMP`.

## Data of T21

This data was in the status file before the review of PR #128 (finding
B1, PROCESS.md rule 5). The maps and their limits are in "Trace oracle"
and "Limits of the oracle".

### The 12 nodes of T21

Data before T21 (status/S7-tests.md, "Plan data (T20)"): 12 refused `cli`
nodes that are not `test__cli__command_lint_nocolor` nodes, with 4 call
types: (a) paths in the sqlfluff root and an output file in a temporary
folder in one CLI call, (b) new Python processes, (c) a config file in a
temporary folder whose run in the folder gives other outputs, and (d) an
input file that is not UTF-8 text. A fresh trace with each tool
(2026-12-02): each of the 12 nodes maps with sqlfluff and with
`sqlfluff[rs]` ("Maps, maps": the column "each call maps" for the 2 tools).
No node gets an exclusion class.

| Node (`commands_test.py`) | Call type | Case of the map | Trace | Next |
|---|---|---|---|---|
| `test__cli__command_lint_serialize_multiple_files[outfile-github-annotation]` | (a) | In the root with the folder | Maps, maps | Converted (proof node) |
| `...serialize_multiple_files[outfile-human]` | (a) | In the root with the folder | Maps, maps | T11 |
| `...serialize_multiple_files[outfile-yaml]` | (a) | In the root with the folder | Maps, maps | T11 |
| `...serialize_multiple_files[outfile-json]` | (a) | In the root with the folder | Maps, maps | T11 |
| `...serialize_multiple_files[outfile-sarif]` | (a) | In the root with the folder | Maps, maps | T11 |
| `...serialize_multiple_files[outfile-github-annotation-native]` | (a) | In the root with the folder | Maps, maps | T11 |
| `...serialize_multiple_files[outfile-gitlab]` | (a) | In the root with the folder | Maps, maps | T11 |
| `...serialize_multiple_files[outfile-none]` | (a) | In the root with the folder (the format writes no file) | Maps, maps | T11 |
| `test__cli__command_lint_parse[command20]` | (b) | In the root; 1 pool of 2 workers | Maps, maps | Converted (proof node) |
| `test__cli__lint_quiet_preserves_rule_diagnostics[extra_args2-1-paths2-expected_codes2]` | (b) | In the root; 1 pool of 2 workers | Maps, maps | T14 |
| `test__cli__command_invalid_pyproject_toml_user_error` | (c) | In the root with the folder | Maps, maps | T10 |
| `test_encoding[utf-32-utf-32]` | (d) | 3 cases in the folder, with the bytes of the file | Maps, maps | T13 |

- With sqlfluff, each of the 12 nodes passes in the trace. With
  `sqlfluff[rs]`, 11 pass and `outfile-human` fails: the CP01 description
  of `use_rust_rules` is shorter, so the output file has 24 lines, not 25
  (a known failure of sqlfluff-rs in T11, with a check that gives that
  outcome).
- The input `fail_many.sql` of the node of T14 has Jinja tags: T14 decides
  `needs_jinja`. The output of that node has the 2 files in the order in
  which the workers end: its checks must not need the order.
- The resource tracker is in the record of the first call with a pool of a
  trace run only (it is a process of the pytest process).
- The 12 maps through the binaries (2026-12-02, not recorded cases): the
  inputs of each map of the sqlfluff trace as cases, with a check of the
  exit code, of the 2 SQL paths in each new text file (a text matcher), of
  the bytes of the UTF-32 file after the fix, and of the stderr and stdout
  texts that the asserts of the nodes of (b) and (c) read: sqlfluff 12 of
  12, `sqlfluff-rs` 12 of 12, sqruff 0 of 12 (`unsupported: sqlfluff CLI
  command '<command>'`). These checks do not read the number of lines of
  the `human` file.
- A call with a worker pool and a config or ignore file in the folder is
  always a case in the root. Data (2026-12-02): `lint --processes 2
  {tmp}/a.sql {tmp}/b.sql` with a `.sqlfluff` file in the folder, 12 traces
  with sqlfluff: in 3 of them, the call and its run in the folder gave the
  2 files in a different order. No node of the 12 has this pattern.

### Fail-closed checks of T21

Each check gives exit code 1 with a message.

- The loader: `tmp_folder` that is not a bool, with `cwd: tmp`, or with no
  `{tmp}` in argv; `files`, a `files` check, or `{tmp}` with no temporary
  folder; a file content that is not a text or `{base64: <text>}`; a
  `base64` value that is not base64 text, that is UTF-8 text, or that is
  not the standard text of its bytes; a text matcher of a file with no
  matcher or with an unknown key.
- The oracle: a `cwd: tmp` case of a call in the root that such a case
  cannot give (the message gives the reason: paths in the root, other
  outputs of the run in the folder, or a worker pool with a config file in
  the folder); a case in the root with no `tmp_folder` for a call with a
  temporary folder; a CLI call with a Python process that is not a pool
  worker or the resource tracker, with more workers than its pools have
  (also a pool of the node in the call), with pool sizes that are not
  counts, or with 2 resource trackers; a new Python process of a command
  call or outside each CLI call, a program, and a fork (as before T21); a
  worker whose Rust settings are not those of the tool of the trace, or
  that had an error of them; a text matcher on a file that is not UTF-8
  text (a failed check).
- The runner: for `sqlfluff-rs`, a layer key in a file that is not UTF-8
  text (UTF-16 and UTF-32 have a zero byte between the letters of a key;
  the check also reads such a file without its zero bytes) and in the
  folder of a case in the root are an `error`. The runner compares the
  bytes of each file of the folder; before T21, it read each file as text
  and replaced the bytes that are not UTF-8.

### Plan data (T21)

The plan data of T10 to T14. A fresh trace with the oracle of T21
(`trace-nodes`, then `oracle.map_call` on each traced call), on 2026-12-02,
of the 281 `cli` nodes that are not converted after T21, with sqlfluff and
with `sqlfluff[rs]`, in one run for each tool (with no `NO_COLOR` in the
environment). The columns are those of status/S7-tests.md, "Plan data
(T17)". The 2 traces give the same column and the same details for each
node. With sqlfluff, each of the 281 nodes passed; with `sqlfluff[rs]`, 275
passed and 6 failed. Each of the 6 is now in the column "each call maps"
("Plan data (T20)": 5 and 1 refused node), and each has the CP01
description of `use_rust_rules` in an output that its test reads: 2
`test__cli__command_lint_serialize_from_stdin` nodes (`yaml` and `json`),
`test__cli__command_lint_serialize_multiple_files[outfile-human]`,
`test__cli__command_lint_serialize_github_annotation`, 1
`test__cli__command_lint_serialize_github_annotation_native` node, and
`test__cli__command_lint_serialize_gitlab`. They will be known failures of
sqlfluff-rs. 2 new traces of the same 281 nodes on 2026-12-08 (at `5aa100e`
and at `f1d6fc7`) give the same result: the same counts with each tool, the
same column and the same details for each node with the 2 tools, and the
13 refused nodes are the 13 `test__cli__command_lint_nocolor` nodes.

The columns "No traced call" and "Untraced" overlap: the 53 nodes of "No
traced call" include the 3 nodes of "Untraced". Thus "Each call maps", "No
traced call", and "Refused" give each node 1 time: 215 + 53 + 13 = 281.

| Group | Tool | Nodes | Each call maps | No traced call | Untraced | Refused |
|---|---|---|---|---|---|---|
| `cli` | sqlfluff | 281 | 215 | 53 | 3 | 13 |
| `cli` | sqlfluff-rs | 281 | 215 | 53 | 3 | 13 |

- Each call maps (215): the 205 nodes of "Plan data (T20)" and the 10 nodes
  of T21 that are not converted (the 2 proof nodes are not in this set):
  for T10 to T14.
- No traced call (53): 50 nodes with no call, and the 3 nodes with an
  untraced Linter render and parse (the column "untraced";
  `python-internal` candidates).
- Refused (13): the 13 `test__cli__command_lint_nocolor` nodes: command
  calls in a node that patches `sys.stdout.isatty` and
  `click.utils.should_strip_ansi` with `unittest.mock` (8 of them also set
  `NO_COLOR`). The checks of the node need a terminal; candidates for the
  class `environment`. T14 decides their class; T21 does not change them.
  No other node is refused.
- The trace wrote the 4 ignored files of limit 9 in the submodule (with
  each tool); they were removed before the next run, and
  `scripts/check-submodule` gave exit code 0 (also in the 2 traces of
  2026-12-08).

## Results and ownership

- Track paths: the suites, `results/S7-tests/known_failures/<tool>.txt`,
  `results/S7-tests/summary.json`, `ci/matrix.d/S7-tests.json`, and
  `docs/decisions/s7-tests-not-reproduced.md`. T5 (CI jobs, oracle step,
  and local verify for the S7 suites; CI and `scripts/verify` run the S7
  suites and record the results) added the known-failure lists, the
  summary, and the matrix fragment, and the Core changes of "CI" above
  (`.github/workflows/ci.yml`, `ci/matrix.py`, `ci/changes.py`,
  `sqll_harness/merge.py`, `sqll_harness/verify.py`, `sqll_harness/cli.py`,
  `scripts/verify`, `harness/README.md`).
- Cross-track pull requests that the Core track reviews, T4 (harness hooks
  for the S7 suites) and T5 (CI jobs and first results of the S7 suites):
  the harness core hooks, the CI workflow, `scripts/verify`,
  THIRD_PARTY.md, and a pointer section in `harness/not-reproduced.md`. T4
  (harness hooks for the S7 suites: the harness core runs the 3 S7 suites)
  added the hook (`sqll-harness s7 run`), the THIRD_PARTY.md entry, and the
  pointer section "S7 test conversion". It makes
  `s7-tests-not-reproduced.md` part of the not-reproduced record of
  PROCESS.md rule 7 (decision 4).
- STATUS.md is an orchestrator file. Only T1 and T15 change the S7 test
  conversion row, with the `cross-track` label, because the orchestrator
  task asks for it. At T15 (the exit task: proof and "awaiting human
  approval") the row says "S7 test conversion (track S7-tests): awaiting
  human approval". The S7 exit (sqll passes 100%)
  belongs to track S7-sqll.

## G3 and G4 for each task

- G3: this track changes no tool code, so no benchmark changes. Each pull
  request gives the added CI time of the S7 jobs and the `bench compare`
  result. T10 (CLI tests, part 1: commands, arguments, and exit codes)
  opens a Core issue for each command that S7 cases use and that has no
  benchmark of S2 (benchmarks: start, parse, lint, and fix for each tool
  and dialect).
- G4: the scope comes from the pinned test code, not from a hand list. Each
  task proves its claims with harness output. `scripts/check-submodule`
  shows no change after each run.
