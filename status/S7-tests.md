# S7-tests status

The S7-tests track writes this file (PROCESS.md, "Tracks").

- Track S7-tests (the track that converts the S7 tests to black-box cases:
  the test conversion of S7): the test conversion part of S7 (CLI and
  config parity: the sqlfluff CLI, config, and Python rule tests as
  black-box cases; sqll passes 100% of the converted cases; cases that need
  the Jinja templater move to S11 (Jinja templater: the last stone;
  decision of the human owner (2026-11-07): do not write a Jinja engine in
  sqll; decide with data how sqll supports Jinja; sqll passes 100% of the
  Jinja cases that the decision keeps, and S8 (code generation: types of
  query parameters and result columns as JSON Schema; the JSON Schema
  output is valid and correct for each parameter style, code made from the
  schema by one existing tool compiles, and the harness shows one parse
  for each file when one command lints and generates code) supports Jinja
  if kept; each other Jinja case is in a known-failure list with its
  reason)).
- State: in work. 16 of the 22 tasks of S7 (CLI and config parity: the sqlfluff
  CLI, config, and Python rule tests as black-box cases; sqll passes 100% of
  the converted cases; cases that need the Jinja templater move to the Jinja
  templater stone) are done. This file gives the state on main: the last of
  these 16 tasks is done with the merge of PR #128 (the 15 tasks before it
  are merged, the last on 2026-12-01, PR #124):
  - T1 (design record, scope inventory, and status files; goal: the scope
    (643 nodes), the design, and the 4 decisions are recorded and tested).
  - T2 (case format, case runner, and pilot cases; goal: one case format
    and one runner run pilot cases through a tool binary).
  - T3 (trace oracle with fail-closed checks; goal: each case agrees with
    a trace of its original pytest node).
  - T4 (harness hooks for the S7 suites; goal: the harness core runs the 3
    S7 suites).
  - T5 (CI jobs, oracle step, and local verify for the S7 suites; goal: CI
    and `scripts/verify` run the S7 suites and record the results).
  - T6 (convert the rule tests, part 1, the simple-API nodes; goal: the
    rule nodes that call only `sqlfluff.lint` and `sqlfluff.fix` are
    black-box cases), PR #96.
  - T16 (trace oracle and case runner, extension 1; goal: the trace oracle
    maps and proves the calls that the remaining rule nodes use, and fails
    closed on each other call), PR #99.
  - T17 (trace oracle and case runner, extension 2; goal: the trace oracle
    maps and proves the calls of the remaining rule nodes that T16 did not
    map, and fails closed on each other call), PR #101.
  - T7 (convert the rule tests, part 2; goal: the other rule nodes, not Rust
    dispatch and not Jinja, are black-box cases), PR #105.
  - T18 (convert the rule tests, part 3, the Jinja rule nodes; goal: each rule
    node that needs the Jinja templater is a black-box case marked for the
    Jinja templater stone), PR #109.
  - T8 (Rust dispatch tests cp01, cp03, cp04: classification and conversion;
    goal: each Rust dispatch node is converted or excluded by decision 3), PR
    #110.
  - T22 (convert the rule tests, part 3; goal: each other rule node, not Rust
    dispatch, is a black-box case or is excluded with a class), PR #112.
  - T19 (trace oracle and case runner, extension 4; goal: the trace oracle
    maps and proves each config call of the config nodes that a CLI command
    shows, and fails closed on each other call), PR #115.
  - T9 (convert the config tests; goal: the 140 nodes of `config` and
    `config_fixtures` are black-box cases or excluded with a class), PR #120.
  - T20 (trace oracle and case runner, extension 5; goal: the trace oracle
    maps and proves the CLI calls of the CLI nodes that do not use
    `CliRunner.invoke`, and fails closed on each other call), PR #124.
  - T21 (trace oracle and case runner, extension 6; goal: the trace oracle
    maps and proves the other calls of the CLI nodes, and fails closed on
    each other call), PR #128.
  - T21, PR #128: done. The 4 refused call types map. 2 proof nodes.

  The other 6 tasks are not started. The table "S7-tests tasks"
  gives each task with its goal, in the order of the plan.
- The S7 test conversion needs only S1 (binary test harness: run the
  sqlfluff test fixtures through a binary, not through function calls;
  sqlfluff passes 100% of the cases through the harness, and the results
  of the other tools are recorded), and S1 is approved.
- The sqll part of S7 is track S7-sqll (the track that makes sqll pass the
  converted S7 cases: the sqll part of S7). It needs S3b (core: the shared
  syntax tree, source map, frozen interfaces, and the sqll binary skeleton
  (CLI, config, output) with the sqll adapters of the test harness and the
  benchmarks; the test harness and the benchmarks run sqll through its
  adapters, the interfaces are documented, and after S3b, each change to
  the core goes through the Core track). S3b is approved (2026-11-11). The
  track S7-sqll is not started (STATUS.md).
- Design record:
  [docs/decisions/s7-tests-design.md](../docs/decisions/s7-tests-design.md).

## S7-tests tasks

Each task is a part of S7 (CLI and config parity: the sqlfluff CLI, config,
and Python rule tests as black-box cases; sqll passes 100% of the converted
cases; cases that need the Jinja templater move to the Jinja templater stone).
Plan of 2026-11-11: to recover one lost day, T9 (convert the config tests;
goal: the 140 nodes of `config` and `config_fixtures` are black-box cases or
excluded with a class) converts all config tests (before: 2 tasks). The
orchestrator added T16 (trace oracle and case runner, extension 1; goal: the
trace oracle maps and proves the calls that the remaining rule nodes use, and
fails closed on each other call) on 2026-11-15, before T7 (convert the rule
tests, part 2; goal: the other rule nodes, not Rust dispatch and not Jinja,
are black-box cases): the rule nodes of T7 use calls that the trace oracle did
not map. The orchestrator added T17 (trace oracle and case runner, extension
2; goal: the trace oracle maps and proves the calls of the remaining rule
nodes that T16 did not map, and fails closed on each other call) on 2026-11-17
for the calls that T16 refuses. T17 added 4 tasks to the plan (2026-11-17),
each before the conversion task that needs it, from the data of "Plan data
(T17)":

- T18 (trace oracle and case runner, extension 3; goal: the trace oracle
  maps and proves the calls of the rule nodes that T17 did not map, and
  fails closed on each other call).
- T19 (trace oracle and case runner, extension 4; goal: the trace oracle
  maps and proves each config call of the config nodes that a CLI command
  shows, and fails closed on each other call).
- T20 (trace oracle and case runner, extension 5; goal: the trace oracle
  maps and proves the CLI calls of the CLI nodes that do not use
  `CliRunner.invoke`, and fails closed on each other call).
- T21 (trace oracle and case runner, extension 6; goal: the trace oracle
  maps and proves the other calls of the CLI nodes, and fails closed on
  each other call).

The orchestrator gave T7 (convert the rule tests, part 2; goal: the other rule
nodes, not Rust dispatch and not Jinja, are black-box cases) its scope on
2026-11-17: the rule nodes of 14 source files, with the maps of T16 and T17,
and not the Jinja rule nodes. Thus T7 comes before T18 now. T7 added 1 task to
the plan (2026-11-17), from the data of "Rule tests, part 2 (T7)":

- T22 (convert the rule tests, part 3; goal: each other rule node, not Rust
  dispatch, is a black-box case or is excluded with a class): the 7 nodes that
  T7 did not convert, and the 15 Jinja rule nodes. It needs the maps of T18.

The orchestrator gave T18 a new scope on 2026-11-17: T18 (convert the rule
tests, part 3, the Jinja rule nodes; goal: each rule node that needs the Jinja
templater is a black-box case marked for the Jinja templater stone) converts
the 15 Jinja rule nodes and the 2 `test__cli__command__fix_templated` nodes,
with the maps of the trace oracle that these nodes need (the Jinja context
and delimiters, the keys of a layout type, and a config file in a temporary
folder of a CLI call in the sqlfluff root). Thus T22 (convert the rule tests,
part 3; goal: each other rule node, not Rust dispatch, is a black-box case or
is excluded with a class) has the other 5 rule nodes, with the 2 maps that
they need (the `capitalisation_policy` of functions, and a fix run whose
violations are not those of a lint run); see "Rule tests, part 3, the Jinja
rule nodes (T18)".

The rows of the table are in the order of the plan.

| Task | Description | Goal | State |
|---|---|---|---|
| T1 | Design record, scope inventory, and status files | The scope (643 nodes), the design, and the 4 decisions are recorded and tested | Done (PR #60) |
| T2 | Case format, case runner, and pilot cases | One case format and one runner run pilot cases through a tool binary | Done (PR #78) |
| T3 | Trace oracle with fail-closed checks | Each case agrees with a trace of its original pytest node | Done (PR #80) |
| T4 | Cross-track (Core): harness hooks for the S7 suites | The harness core runs the 3 S7 suites | Done (PR #82; the Core track approved it) |
| T5 | Cross-track (Core): CI jobs, oracle step, and local verify for the S7 suites; the ruff lint of `scripts/s7-tests/` in CI; first recorded results | CI and `scripts/verify` run the S7 suites and record the results | Done (PR #83; the Core track approved it) |
| T6 | Convert the rule tests, part 1: the simple-API nodes (`sqlfluff.lint` and `sqlfluff.fix` with `sql`, `dialect`, `rules`, and `exclude_rules`; no config) | The rule nodes that call only `sqlfluff.lint` and `sqlfluff.fix` are black-box cases | Done (PR #96) |
| T16 | Trace oracle and case runner, extension 1: Linter string calls with a config, the simple-API config, Linter path calls with a config from overrides, and temporary folders with file checks; at most 2 proof nodes | The trace oracle maps and proves the calls that the remaining rule nodes use, and fails closed on each other call | Done (PR #99) |
| T17 | Trace oracle and case runner, extension 2: Linter arguments `dialect`, `rules`, and `exclude_rules`; the test helper `assert_rule_raises_violations_in_file`; an error of `RuleSet.get_rulepack` or of a Linter construction that the CLI gives; at most 2 proof nodes | The trace oracle maps and proves the calls of the remaining rule nodes that T16 did not map, and fails closed on each other call | Done (PR #101) |
| T7 | Convert the rule tests, part 2: the rule nodes of 14 source files that are not simple-API nodes, not Rust dispatch, and not Jinja nodes (for example the nodes that give a config, or that call `Linter`); it uses the maps of T16 and T17 | The other rule nodes, not Rust dispatch and not Jinja, are black-box cases | Done (PR #105) |
| T18 | Convert the rule tests, part 3, the Jinja rule nodes: `std_JJ01_test.py` (5), `std_LT01_jinja_alignment_test.py` (8), the 2 `templated_*` nodes of `std_ST12_test.py`, and the 2 `test__cli__command__fix_templated` nodes of `std_roundtrip_test.py`; with the maps that they need: the extra keys of the config model (the Jinja context and delimiters, the keys of a layout type) and a config file in a temporary folder of a CLI call in the sqlfluff root | Each rule node that needs the Jinja templater is a black-box case marked for the Jinja templater stone | Done (PR #109) |
| T22 | Convert the rule tests, part 3: the 5 other rule nodes that the oracle refuses (`test_improper_configs_are_rejected[rule_config_dict7]` and 4 `test__rules__std_AL09_CP02_RF06` nodes), with the 2 maps that they need: the `capitalisation_policy` of functions (a key that the default config does not have), and a fix run whose violations are not those of a lint run | Each other rule node, not Rust dispatch, is a black-box case or is excluded with a class | Done (PR #112) |
| T8 | Rust dispatch tests (cp01, cp03, cp04): classification and conversion; with the maps that the nodes need: an error of `FluffConfig.from_string` that the CLI shows, a mock or spy node as `python-internal`, and a case that sets each key of the `sqlfluff-rs` layer | Each Rust dispatch node is converted or excluded by decision 3 | Done (PR #110) |
| T19 | Trace oracle and case runner, extension 4: the config calls of the `config` and `config_fixtures` nodes (FluffConfig loaders and errors) that a CLI command shows | The trace oracle maps and proves each config call of the config nodes that a CLI command shows, and fails closed on each other call | Done (PR #115) |
| T9 | Convert the config tests: the config fixture tests (users of `test/fixtures/config`) and the other config tests (`test/core/config`); it needs the maps of T19 | The 140 nodes of `config` and `config_fixtures` are black-box cases or excluded with a class | Done (PR #120) |
| T20 | Trace oracle and case runner, extension 5: the sqlfluff CLI commands that a `cli` node runs without `CliRunner.invoke` (`Command.main`, `get_config`) | The trace oracle maps and proves the CLI calls of the CLI nodes that do not use `CliRunner.invoke`, and fails closed on each other call | Done (PR #124) |
| T21 | Trace oracle and case runner, extension 6: the other calls of the `cli` nodes that the oracle refused: paths in the sqlfluff root and a temporary folder in one call, a config file in a temporary folder whose run in the folder gives other outputs, an input file that is not UTF-8 text, and the worker processes of a CLI call (new Python processes); at most 2 proof nodes | The trace oracle maps and proves the other calls of the CLI nodes, and fails closed on each other call | Done (PR #128) |
| T10 | Convert the CLI tests, part 1: commands, arguments, and exit codes | The CLI nodes of commands, arguments, and exit codes are black-box cases | Not started |
| T11 | Convert the CLI tests, part 2: output formats and serialization | The CLI nodes of output formats are black-box cases | Not started |
| T12 | Convert the CLI tests, part 3: stdin, render, noqa, and inline config | The CLI nodes of stdin, render, noqa, and inline config are black-box cases | Not started |
| T13 | Convert the CLI tests, part 4: fix and format | The CLI nodes of fix and format are black-box cases | Not started |
| T14 | Convert the CLI tests, part 5: verbosity, quiet, progress bars, and the other `test/cli` files | Each of the 295 `cli` nodes is a black-box case or is excluded with a class | Not started |
| T15 | S7 test conversion exit: proof and "awaiting human approval" | The report shows each in-scope node as converted or excluded, with proof | Not started |

## Decisions

The orchestrator decided these 4 items on 2026-11-11 for the human owner
(standing delegation, CONSTITUTION.md section 5). The design record has
the same decisions.

1. Scope rule: ACCEPT. Do not make `config_fixtures` wider. Data:
   `scope.json` gives `cli` 295, `rules` 208, `config` 137,
   `config_fixtures` 3, total 643. The source rule finds 2 nodes. The run
   rule finds 1 node in both runs: sqlfluff 8268 passed, 3 failed, 2529
   skipped; `sqlfluff[rs]` 10792 passed, 3 failed, 5 skipped. The 3 failed
   `test/core/plugin_test.py` nodes do not read `test/fixtures/config`.
2. The 4 exclusion classes: ACCEPT, with these conditions:
   - A machine-readable list gives each excluded node with its node id
     and its class, apart from parity.
   - Each `needs-python-runtime` and `environment` node has a reason of
     one line.
   - The report gives the in-scope total, the converted count, and the
     excluded count.
3. Rust dispatch: Option A. The 87 `fix_parity` nodes (cp01 32, cp03 35,
   cp04 20) are `engine-comparison`. Their source assert compares
   `use_rust_rules` True and False and has no expected value. The S1 data
   cases cover the same rules: `CP01.yml` 29 cases (16 with `fix_str`),
   `CP03.yml` 17 (8), `CP04.yml` 5 (4). S1 compares sqlfluff and
   `sqlfluff[rs]` on 4937 cases. The same rule applies to the other
   compare-only nodes, for example the 3 `ignore_words_parity` nodes. A
   mock or spy node is `python-internal`. A node with an expected value
   that the CLI shows is converted.
4. Pointer section in `harness/not-reproduced.md`: ACCEPT. It comes in the
   cross-track T4 or T5 pull request. That pull request merges before an S7
   case uses a not-reproduced record.

## Scope

From [results/S7-tests/scope.json](../results/S7-tests/scope.json), the
output of `scripts/s7-tests/inventory` on sqlfluff 4.4.0 (pytest nodes):

| Group | Nodes |
|---|---|
| `cli` | 295 |
| `rules` | 208 |
| `config` | 137 |
| `config_fixtures` | 3 |
| `total` | 643 |

- `cli`: 285 nodes that pytest collects, and 10 nodes of
  `test/cli/test_parse_with_positions.py`, which it collects only by path.
- `rules`: the S1 suites already have 2588 nodes (`test__rule_test_case`
  2527, `test__std_fix_auto` 61). The Rust dispatch tests are 102 nodes;
  87 of them are `fix_parity` nodes (engine comparison).
- `config_fixtures`: 2 nodes of
  `test/core/helpers/file_test.py::test__config__iter_config_paths` name
  the folder in their source. The run checks
  (`scripts/s7-tests/config-readers`: with sqlfluff 12.4 minutes, with
  `sqlfluff[rs]` 13.5 minutes) found 1 more node that reads it:
  `test/core/linter/discovery_test.py::test__linter__path_from_paths__dot`.

## Pilot (T2)

T2 (case format, case runner, and pilot cases; S7: CLI and config parity, the
sqlfluff CLI, config, and Python rule tests as black-box cases; sqll passes
100% of the converted cases; cases that need the Jinja templater move to the
Jinja templater stone) gives the case format, the case runner
(`scripts/s7-tests/run-cases`; T4 (harness hooks for the S7 suites: the
harness core runs the 3 S7 suites; S7: CLI and config parity, the sqlfluff
CLI, config, and Python rule tests as black-box cases; sqll passes 100% of the
converted cases; cases that need the Jinja templater move to the Jinja
templater stone) moved it to `sqll-harness s7 run`), and pilot cases of each
group. T2 (case format, case runner, and pilot cases; goal: one case format
and one runner run pilot cases through a tool binary) of S7 (CLI and config
parity: the sqlfluff CLI, config, and Python rule tests as black-box cases;
sqll passes 100% of the converted cases; cases that need the Jinja templater
move to the Jinja templater stone) converted 15 pilot nodes (`cli` 8, `rules`
5, `config` 2) and excluded 3 nodes. The current counts and the parity of each
tool are in "Recorded results".

T5 (CI jobs, oracle step, and local verify for the S7 suites: CI and
`scripts/verify` run the S7 suites and record the results; S7: CLI and config
parity, the sqlfluff CLI, config, and Python rule tests as black-box cases;
sqll passes 100% of the converted cases; cases that need the Jinja templater
move to the Jinja templater stone) added the S7 CI jobs and the known-failure
lists; see "CI and recorded results (T5)".

## Trace oracle (T3)

T3 (trace oracle with fail-closed checks: each case agrees with a trace of its
original pytest node; S7: CLI and config parity, the sqlfluff CLI, config, and
Python rule tests as black-box cases; sqll passes 100% of the converted cases;
cases that need the Jinja templater move to the Jinja templater stone) gives
`scripts/s7-tests/oracle`. The design and its limits are in the design record,
"Trace oracle". The recorded result is
[results/S7-tests/oracle.json](../results/S7-tests/oracle.json), with the
traces `oracle-trace-sqlfluff.json` and `oracle-trace-sqlfluff-rs.json`.
The current result is in "Recorded results".

- In T3 (trace oracle with fail-closed checks; goal: each case agrees with a
  trace of its original pytest node) of S7 (CLI and config parity: the
  sqlfluff CLI, config, and Python rule tests as black-box cases; sqll passes
  100% of the converted cases; cases that need the Jinja templater move to the
  Jinja templater stone), each of the 15 pilot nodes that T2 (case format,
  case runner, and pilot cases; goal: one case format and one runner run pilot
  cases through a tool binary) converted agreed with its trace, and each of
  the 49 asserts of the pilot source tests had a check that cites it.
- T4 (harness hooks for the S7 suites: the harness core runs the 3 S7 suites;
  S7: CLI and config parity, the sqlfluff CLI, config, and Python rule tests
  as black-box cases; sqll passes 100% of the converted cases; cases that need
  the Jinja templater move to the Jinja templater stone) added the pointer
  section in `harness/not-reproduced.md` (decision 4); the recorded result now
  has `"pointer": true`.
- A `python-internal` node has no traced CLI or simple-API call.
- The case files now have an `asserts` map for each node.
- The oracle exits with code 1 if a case input is not the traced input, a
  check fails on the traced output, the report status is not the pytest
  outcome, or an assert has no citation and no record. A harness test
  proves each of these 4 failure paths.

## Harness hooks (T4)

T4 (cross-track task: harness hooks for the S7 suites; the harness core runs
the 3 S7 suites `s7_rules`, `s7_config`, `s7_cli`) is merged (PR #82,
2026-11-11). Its stone is S7 (CLI and config parity: the sqlfluff CLI, config,
and Python rule tests as black-box cases; sqll passes 100% of the converted
cases; cases that need the Jinja templater move to S11 (Jinja templater: the
last stone; decision of the human owner (2026-11-07): do not write a Jinja
engine in sqll; decide with data how sqll supports Jinja; sqll passes 100% of
the Jinja cases that the decision keeps, and S8 (code generation: types of
query parameters and result columns as JSON Schema; the JSON Schema output is
valid and correct for each parameter style, code made from the schema by one
existing tool compiles, and the harness shows one parse for each file when one
command lints and generates code) supports Jinja if kept; each other Jinja
case is in a known-failure list with its reason)). The Core track (the track
that does S3b and owns the shared core; S3b (core: the shared syntax tree,
source map, frozen interfaces, and the sqll binary skeleton (CLI, config,
output) with the sqll adapters of the test harness and the benchmarks; the
test harness and the benchmarks run sqll through its adapters, the interfaces
are documented, and after S3b, each change to the core goes through the Core
track)) approved it. It added `sqll-harness s7 run [--suite S] [--tool T]`.
This command replaces `scripts/s7-tests/run-cases`. The design is in the
design record, "Case runner" and "Report".

- The report has the key `suites` (format 2). The scope of a report is the
  nodes of its suites: `s7_rules` 208, `s7_config` 140, `s7_cli` 295.
- Before a tool runs, the command fails closed (exit code 2) if an assert
  of a converted source test has no citing check and no row of the
  not-reproduced record.
- `harness/not-reproduced.md` has the pointer section "S7 test conversion"
  (decision 4). THIRD_PARTY.md has the entry of S7 (CLI and config parity: the
  sqlfluff CLI, config, and Python rule tests as black-box cases; sqll passes
  100% of the converted cases; cases that need the Jinja templater move to the
  Jinja templater stone).
- The command of S1 (binary test harness: run the sqlfluff test fixtures
  through a binary, not through function calls; sqlfluff passes 100% of the
  cases through the harness, and the results of the other tools are
  recorded), `sqll-harness run`, and its suites do not change.

The results of each suite with each tool are in "Recorded results".

## CI and recorded results (T5)

T5 (cross-track task: CI jobs, oracle step, and local verify for the S7
suites; CI and `scripts/verify` run the S7 suites and record the results) is
merged (PR #83, 2026-11-12). Its stone is S7 (CLI and config parity: the
sqlfluff CLI, config, and Python rule tests as black-box cases; sqll passes
100% of the converted cases; cases that need the Jinja templater move to S11
(Jinja templater: the last stone; decision of the human owner (2026-11-07): do
not write a Jinja engine in sqll; decide with data how sqll supports Jinja;
sqll passes 100% of the Jinja cases that the decision keeps, and S8 (code
generation: types of query parameters and result columns as JSON Schema; the
JSON Schema output is valid and correct for each parameter style, code made
from the schema by one existing tool compiles, and the harness shows one parse
for each file when one command lints and generates code) supports Jinja if
kept; each other Jinja case is in a known-failure list with its reason)). The
Core track (the track that does S3b and owns the shared core; S3b (core: the
shared syntax tree, source map, frozen interfaces, and the sqll binary
skeleton (CLI, config, output) with the sqll adapters of the test harness and
the benchmarks; the test harness and the benchmarks run sqll through its
adapters, the interfaces are documented, and after S3b, each change to the
core goes through the Core track)) approved it in review round W1 (PR comment
6829565360). The design is in the design record, "Known failures", "Summary",
and "CI".

- CI: 9 `s7` jobs (`ci/matrix.d/S7-tests.json`: `s7_rules`, `s7_config`,
  and `s7_cli`, each with sqlfluff, sqlfluff-rs, and sqruff), and the
  `s7-report` job: the merge of the 9 reports, the known-failure check, the
  check of the recorded summary, and the trace oracle on the merged report.
- A new failure that is not in a known-failure list, and a listed node that
  passes, give exit code 1 in its `s7` job and in `s7-report`.
- The lint job runs ruff on `scripts/s7-tests/` and on each S7 script with
  no extension.
- `scripts/verify` runs the same checks on one run of all suites and tools;
  `scripts/verify --s7` runs only the S7 checks. Each mode but `--quick`
  takes the machine lock (PROCESS.md, "Tracks", rule 7).
- Recorded results: [summary.json](../results/S7-tests/summary.json) and
  the known-failure lists in
  [known_failures/](../results/S7-tests/known_failures/).

The known failures of each tool are in "Recorded results".

## Rule tests, part 1 (T6)

T6 (convert the rule tests, part 1, the simple-API nodes; goal: the rule
nodes that call only `sqlfluff.lint` and `sqlfluff.fix` are black-box
cases) of S7 (CLI and config parity: the sqlfluff CLI, config, and Python rule
tests as black-box cases; sqll passes 100% of the converted cases;
cases that need the Jinja templater move to S11
(Jinja templater: the last stone; decision of the human owner (2026-11-07):
do not write a Jinja engine in sqll; decide with data how sqll supports
Jinja; sqll passes 100% of the Jinja cases that the decision keeps, and S8
(code generation: types of query parameters and result columns as JSON
Schema; the JSON Schema output is valid and correct for each parameter
style, code made from the schema by one existing tool compiles, and the
harness shows one parse for each file when one command lints and generates
code) supports Jinja if kept; each other Jinja case is in a known-failure
list with its reason)) converted 23 rule nodes and excluded 1 node (PR
#96).

| Source file | Converted in T6 | Excluded in T6 | Not converted yet | Goal of T6 |
|---|---|---|---|---|
| `std_AL04_test.py` | 2 (the pilot has the third node) | 0 | 0 | The rule nodes that call only `sqlfluff.lint` and `sqlfluff.fix` are black-box cases |
| `std_AM06_test.py` | 3 | 0 | 0 | The rule nodes that call only `sqlfluff.lint` and `sqlfluff.fix` are black-box cases |
| `std_AM09_test.py` | 4 | 1 `python-internal` | 0 | The rule nodes that call only `sqlfluff.lint` and `sqlfluff.fix` are black-box cases |
| `std_LT01_LT04_test.py` | 1 | 0 | 0 | The rule nodes that call only `sqlfluff.lint` and `sqlfluff.fix` are black-box cases |
| `std_RF02_test.py` | 1 | 0 | 0 | The rule nodes that call only `sqlfluff.lint` and `sqlfluff.fix` are black-box cases |
| `std_LT02_LT11_combo_test.py` | 2 | 0 | 0 | The rule nodes that call only `sqlfluff.lint` and `sqlfluff.fix` are black-box cases |
| `std_LT01_LT02_LT09_combo_test.py` | 1 | 0 | 0 | The rule nodes that call only `sqlfluff.lint` and `sqlfluff.fix` are black-box cases |
| `std_LT05_LT09_combo_test.py` | 2 (the pilot has the third node) | 0 | 0 | The rule nodes that call only `sqlfluff.lint` and `sqlfluff.fix` are black-box cases |
| `std_ST12_test.py` | 6 | 0 | 2 | The rule nodes that call only `sqlfluff.lint` and `sqlfluff.fix` are black-box cases |
| `std_LT03_test.py` | 1 | 0 | 2 | The rule nodes that call only `sqlfluff.lint` and `sqlfluff.fix` are black-box cases |

- Each case is an `api` case: `lint` or `fix` with the `sql`, `rules`, and
  `exclude_rules` of the source call. The trace oracle maps each call.
- A loop or a chain of calls in the source gives one case for each call:
  `test__rules__std_ST12_basic_patterns` has 6 cases, and
  `test__rules__std_ST12_fix_functionality` has 2 (fix, then lint the
  fixed SQL).
- 2 checks are stronger than their asserts. The case file gives the
  reason. `test__rules__std_ST12_complex_multistatement`: the records give
  the 7 positions of sqlfluff 4.4.0; the source checks only that the 7
  positions are different. `test__rules__std_ST12_fix_functionality`: the
  check gives the exact fixed SQL of sqlfluff 4.4.0; the source checks
  that the SQL changed and has fewer semicolons, and the second call lints
  this fixed SQL.
- The excluded node,
  `test__rules__std_AM09_eval_short_circuit_on_non_select_segment`, calls
  `Rule_AM09._eval` on a fake segment. The oracle shows that it has no
  traced CLI or simple-API call.
- Not converted in T6 (4 nodes of these files): the 2 `templated_*` nodes of
  `std_ST12_test.py` give a Jinja config to `sqlfluff.lint`, and
  `test__rules__std_LT03_leading` and `test__rules__std_LT03_trailing` call
  `Linter.lint_string_wrapped` with a config. The trace oracle of T6 did not
  map these calls. T16 (trace oracle and case runner, extension 1; goal: the
  trace oracle maps and proves the calls that the remaining rule nodes use,
  and fails closed on each other call; see "Trace oracle, extension 1 (T16)")
  maps them and converts `test__rules__std_LT03_trailing` as a proof node. T7
  (convert the rule tests, part 2; goal: the other rule nodes, not Rust
  dispatch and not Jinja, are black-box cases) of S7 (CLI and config parity:
  the sqlfluff CLI, config, and Python rule tests as black-box cases; sqll
  passes 100% of the converted cases; cases that need the Jinja templater move
  to the Jinja templater stone) converts `test__rules__std_LT03_leading`. T22
  (convert the rule tests, part 3; goal: each other rule node, not Rust
  dispatch, is a black-box case or is excluded with a class) has the 2 Jinja
  nodes of `std_ST12_test.py`.

## Trace oracle, extension 1 (T16)

T16 (trace oracle and case runner, extension 1; goal: the trace oracle
maps and proves the calls that the remaining rule nodes use, and fails
closed on each other call) of S7 (CLI and config parity: the sqlfluff CLI,
config, and Python rule tests as black-box cases; sqll passes 100% of the
converted cases; cases that need the Jinja templater move to the Jinja
templater stone). The design record gives each map and the new limits
("Trace oracle", "Config model", "Limits of the oracle").

- New maps, each to a `cli` case:
  - A Linter string call (`Linter(config=...).lint_string`,
    `lint_string_wrapped`): `lint -f json -` on stdin, and also `fix -`
    if the call fixes, in a `cwd: tmp` case with the config as a
    `.sqlfluff` file. The trace loads that file as the CLI does and proves
    that the config is the config of the Linter.
  - A simple-API call with `config=`: the same map, through its inner
    Linter string call.
  - A Linter path call with a config from overrides: `lint -f json` with
    `--dialect`, `--rules`, and `--exclude-rules`.
  - A CLI call with a path in a temporary folder of the node, or in that
    folder: a `cwd: tmp` case. The files of the folder before the call are
    the case files; the files after the call are the `files` check.
- Fail-closed checks (exit code 1 with a message): a config key that the
  default config does not have, a value that is not a scalar, a path key,
  a config that the file does not give again (for example
  `set_value(["core", "rules"], ...)`), a config change after the Linter
  was made, a Linter render or parse outside each traced call (for example
  `Linter.parse_string`), a Linter method or option that the map does not
  know, a config or ignore file in a temporary folder of a call in the
  sqlfluff root, and 2 temporary folders in one call.
- Proof nodes (2): `test__rules__std_LT03_trailing` (a Linter string call
  with a config) and
  `test__cli__command__fix[LT01-test/fixtures/linter/whitespace_errors.sql]`
  of `std_roundtrip_test.py` (3 CLI calls in a temporary folder). sqlfluff
  and `sqlfluff[rs]` pass both. sqruff fails both with `unsupported`: the
  cases have no sqruff translation.
- The recorded results change only by the 2 proof nodes: the other nodes
  of `report.json` and `oracle.json` do not change. The trace of the
  `python-internal` node
  `test__get_filtered_parse_violations_caches_rulepack_per_config` gets
  `untraced_linter` (it calls `Linter.parse_string`); a `python-internal`
  node can have it, so its oracle result does not change.
- Speed: the oracle run (`scripts/s7-tests/oracle`, 2 tools) took 7.0 s
  before and 6.8 s after (the 2 proof nodes add 4 traced calls). No tool
  code changes, so no benchmark changes.

## Trace oracle, extension 2 (T17)

T17 (trace oracle and case runner, extension 2; goal: the trace oracle maps
and proves the calls of the remaining rule nodes that T16 did not map, and
fails closed on each other call) of S7 (CLI and config parity: the sqlfluff
CLI, config, and Python rule tests as black-box cases; sqll passes 100% of
the converted cases; cases that need the Jinja templater move to the Jinja
templater stone). The design record gives each map and its limits ("Trace
oracle", "Config model", "Limits of the oracle").

- New maps:
  - Linter arguments (`Linter(dialect=..., rules=..., exclude_rules=...)`,
    for example `std_AL09_CP02_RF06_combo_test.py`): the trace proves that
    the config is `FluffConfig(overrides=<the arguments>)`. Then a Linter
    string call gives the `.sqlfluff` file of the config model, and a
    Linter path call gives the lint options, as in T16 (trace oracle and
    case runner, extension 1; goal: the trace oracle maps and proves the
    calls that the remaining rule nodes use, and fails closed on each
    other call).
  - The test helper `assert_rule_raises_violations_in_file` of
    `sqlfluff.utils.testing.rules` (`std_test.py::test__rules__std_file`):
    the trace records the helper call and its one Linter path call; the
    case is that call. The asserts finder gives the helper one id,
    `L<line>:violations`, and still fails closed on each other helper.
  - An error call: an error of `RuleSet.get_rulepack` or of a Linter
    construction outside each traced call (for example in `pytest.raises`,
    `std_test.py::test_improper_configs_are_rejected`). The trace gives the
    config to the CLI and runs `lint -` in process. The oracle maps the
    error to a `cwd: tmp` CLI case (exit code and message) only if that run
    gives the same error first: the same function, exception type, and
    message.
- Fail-closed checks (exit code 1 with a message): a Linter argument other
  than these 3, Linter arguments with a config or with no proof of the
  config, overrides that are not the arguments; a test helper that the map
  does not know, or with another inner call; an error of another function
  (for example of a FluffConfig construction), an error whose config the
  trace cannot give to the CLI, and an error that the CLI run does not give
  first.
- Proof nodes (2): `test__rules__std_AL09_CP02_RF06[rules0-...]` (Linter
  arguments; 3 cases: lint, fix, lint of the fixed SQL) and
  `test_improper_configs_are_rejected[rule_config_dict3]` (an error call;
  exit code 2 and `User Error: Invalid option 'blah' for
  capitalisation_policy configuration.`). sqlfluff and `sqlfluff[rs]` pass
  both, and each agrees with its trace. sqruff fails both with
  `unsupported`: the cases have no sqruff translation.
- The recorded results change only by the 2 proof nodes: the other nodes of
  `report.json` and `oracle.json`, and their traces, do not change.
- Speed: the oracle run (`scripts/s7-tests/oracle`, 2 tools) took 6.8 s
  before and 6.2 s after. A full local `sqll-harness s7 run` (3 suites, 3
  tools) took 12.0 s and 10.8 s before, and 11.2 s and 11.3 s after: the 4
  new cases for each tool are in the noise. No tool code changes, so no
  benchmark changes.

### Plan data (T17)

A trace with the oracle of T17 (trace oracle and case runner, extension 2;
goal: the trace oracle maps and proves the calls of the remaining rule nodes
that T16 did not map, and fails closed on each other call) for sqlfluff
(`trace-nodes`, then `oracle.map_call` on each traced call), on 2026-11-17,
of the 496 nodes that are not converted after T17, not excluded, and not
Rust dispatch nodes. The 2 proof nodes of T17 are not in this set (498
before T17; the `rules` row was then 75 nodes: each call maps 53, no
traced call 3, refused 19; the other rows were the same). Each of the 496
nodes passed in the trace. A node is in 1 column: "each call maps" (each
traced call maps, and the trace has no other error), "no traced call" (the
trace has no traced call), or "refused" (the trace has a traced call, and
the oracle refuses a traced call or the trace has an untraced call or a
process). The column "untraced" is the part of "no traced call" that has an
untraced call.

| Group | Nodes | Each call maps | No traced call | Untraced | Refused |
|---|---|---|---|---|---|
| `rules` | 73 | 51 | 3 | 2 | 19 |
| `config`, `config_fixtures` | 138 | 4 | 129 | 0 | 5 |
| `cli` | 285 | 195 | 55 | 5 | 35 |

- `rules`: the 19 refused nodes need T18 (trace oracle and case runner,
  extension 3; goal: the trace oracle maps and proves the calls of the rule
  nodes that T17 did not map, and fails closed on each other call): a
  config key that the default config does not have (13 nodes: 8
  `align_scope`, 4 Jinja context and delimiters, and 1 error call with the
  `capitalisation_policy` of functions), a fix run with other violations
  than a lint run (4), and a config file in a temporary folder (2). Of the
  3 nodes with no traced call, 2 have an untraced Linter render and parse
  (`python-internal` candidates for T7 (convert the rule tests, part 2;
  goal: the other rule nodes, not Rust dispatch and not Jinja, are black-box
  cases)), and
  1 has no call.
- `config`: 129 nodes have no traced call: they test FluffConfig in
  Python. The 5 refused nodes: 4 errors of a FluffConfig construction and
  1 simple-API `parse` with a config. T19 (trace oracle and case runner,
  extension 4; goal: the trace oracle maps and proves each config call of
  the config nodes that a CLI command shows, and fails closed on each other
  call) maps the config calls that a CLI command shows; T9 (convert the
  config tests; goal: the 140 nodes of `config` and `config_fixtures` are
  black-box cases or excluded with a class) excludes the others with a
  class.
- `cli`: the 35 refused nodes and the 5 untraced nodes: 21 nodes with an
  untraced CLI command (`Command.main`, `get_config`; 13 of them also with
  Linter path options, 8 with `CliRunner.invoke` arguments that the trace
  cannot read) and 2 untraced nodes with only an untraced `get_config` are
  for T20 (trace oracle and case runner, extension 5; goal: the trace
  oracle maps and proves the CLI calls of the CLI nodes that do not use
  `CliRunner.invoke`, and fails closed on each other call). The other 14
  refused nodes (8 paths in the sqlfluff root and a temporary folder in one
  call, 3 config files in a temporary folder, 2 programs, 1 input file
  that is not UTF-8) are for T21 (trace oracle and case runner, extension
  6; goal: the trace oracle maps and proves the other calls of the CLI
  nodes, and fails closed on each other call). The 3 untraced nodes with an
  untraced Linter render are `python-internal` candidates.
- The same run with the `trace-nodes` of the first review head (before the
  saved CLI state of the error calls) gave the same column for each of the
  498 nodes.

## Rule tests, part 2 (T7)

T7 (convert the rule tests, part 2; goal: the other rule nodes, not Rust
dispatch and not Jinja, are black-box cases) of S7 (CLI and config parity: the
sqlfluff CLI, config, and Python rule tests as black-box cases; sqll passes
100% of the converted cases; cases that need the Jinja templater move to the
Jinja templater stone) converts 49 rule nodes, excludes 2 nodes, and does not
convert 7 nodes of its 14 source files (58 nodes that were not converted or
excluded before T7).

| Source file | Converted in T7 | Excluded in T7 | Not converted | Goal of T7 |
|---|---|---|---|---|
| `std_test.py` | 23 (T17 (trace oracle and case runner, extension 2; goal: the trace oracle maps and proves the calls of the remaining rule nodes that T16 did not map, and fails closed on each other call) converted 1 more) | 0 | 1 | The other rule nodes, not Rust dispatch and not Jinja, are black-box cases |
| `std_AL09_CP02_RF06_combo_test.py` | 5 (T17 (trace oracle and case runner, extension 2; goal: the trace oracle maps and proves the calls of the remaining rule nodes that T16 did not map, and fails closed on each other call) converted 1 more) | 0 | 4 | The other rule nodes, not Rust dispatch and not Jinja, are black-box cases |
| `std_LT04_ST06_test.py` | 6 | 1 `python-internal` | 0 | The other rule nodes, not Rust dispatch and not Jinja, are black-box cases |
| `std_roundtrip_test.py` | 5 (T16 (trace oracle and case runner, extension 1; goal: the trace oracle maps and proves the calls that the remaining rule nodes use, and fails closed on each other call) converted 1 more) | 0 | 2 | The other rule nodes, not Rust dispatch and not Jinja, are black-box cases |
| `std_LT03_test.py` | 1 (T6 (convert the rule tests, part 1: the simple-API nodes; goal: the rule nodes that call only `sqlfluff.lint` and `sqlfluff.fix` are black-box cases) and T16 (trace oracle and case runner, extension 1; goal: the trace oracle maps and proves the calls that the remaining rule nodes use, and fails closed on each other call) converted 2 more) | 0 | 0 | The other rule nodes, not Rust dispatch and not Jinja, are black-box cases |
| `std_CV09_test.py` | 1 | 0 | 0 | The other rule nodes, not Rust dispatch and not Jinja, are black-box cases |
| `std_LT01_ST02_test.py` | 1 | 0 | 0 | The other rule nodes, not Rust dispatch and not Jinja, are black-box cases |
| `std_LT02_LT04_test.py` | 1 | 0 | 0 | The other rule nodes, not Rust dispatch and not Jinja, are black-box cases |
| `std_LT02_oscillation_test.py` | 1 | 0 | 0 | The other rule nodes, not Rust dispatch and not Jinja, are black-box cases |
| `std_LT12_CV06_test.py` | 1 | 0 | 0 | The other rule nodes, not Rust dispatch and not Jinja, are black-box cases |
| `std_RF01_LT09_test.py` | 1 | 0 | 0 | The other rule nodes, not Rust dispatch and not Jinja, are black-box cases |
| `std_ST05_LT08_test.py` | 1 | 0 | 0 | The other rule nodes, not Rust dispatch and not Jinja, are black-box cases |
| `std_ST05_LT09_test.py` | 2 | 0 | 0 | The other rule nodes, not Rust dispatch and not Jinja, are black-box cases |
| `yaml_test_cases_test.py` (`test__rule_test_global_config`; S1 (binary test harness: run the sqlfluff test fixtures through a binary, not through function calls; sqlfluff passes 100% of the cases through the harness, and the results of the other tools are recorded) has the other nodes) | 0 | 1 `python-internal` | 0 | The other rule nodes, not Rust dispatch and not Jinja, are black-box cases |
| Total | 49 | 2 | 7 | The other rule nodes, not Rust dispatch and not Jinja, are black-box cases |

- Data: a trace (`trace-nodes`, then `oracle.map_call` on each traced call)
  of the 58 nodes with sqlfluff and with `sqlfluff[rs]`, on 2026-11-17. Each
  node passed in both traces, and each node has the same column in both.
- The cases use the maps of T16 (trace oracle and case runner, extension 1;
  goal: the trace oracle maps and proves the calls that the remaining rule
  nodes use, and fails closed on each other call) and T17 (trace oracle and
  case runner, extension 2; goal: the trace oracle maps and proves the calls
  of the remaining rule nodes that T16 did not map, and fails closed on each
  other call): the test helper (`test__rules__std_file`, 17 nodes: `lint -f
  json --dialect ansi --rules <rule> <fixture>` in the sqlfluff root; the
  fixtures are read in place), error calls (6 nodes), Linter string calls
  with a config or with Linter arguments (20 nodes), and CLI calls in a
  temporary folder (5 nodes). Each case file has the source header (sqlfluff
  4.4.0, file, node, MIT).
- 2 converted nodes need Jinja (their SQL has Jinja tags) and move to S11
  (Jinja templater: the last stone; decision of the human owner (2026-11-07):
  do not write a Jinja engine in sqll; decide with data how sqll supports
  Jinja; sqll passes 100% of the Jinja cases that the decision keeps, and S8
  (code generation: types of query parameters and result columns as JSON
  Schema; the JSON Schema output is valid and correct for each parameter
  style, code made from the schema by one existing tool compiles, and the
  harness shows one parse for each file when one command lints and generates
  code) supports Jinja if kept; each other Jinja case is in a known-failure
  list with its reason):
  `std_test.py::test__rules__std_file[JJ01-heavy_templating.sql-violations16]`
  and `std_LT02_oscillation_test.py::test_rules_std_LT02_loop_comma_no_oscillation`.
- Checks that are stronger than their asserts (the case file gives the
  reason): the codes of the violations in the order of the lint output, where
  the source checks a set of codes; the records of the test helper cases in
  the order of the lint output, where the helper checks a set.
- Excluded (`python-internal`, `exclusions.yml`):
  `test_rule_st06_simple_expression_helpers_reject_non_simple_segments`
  (it calls `Linter.parse_string` and 2 helper methods of `Rule_ST06`; the
  trace has no traced call, only an untraced Linter render and parse) and
  `test__rule_test_global_config` (it calls the test helper
  `load_test_cases` on a YAML file; the trace has no call).
- Not converted (7 nodes). The oracle refuses a call of each. T22 (convert
  the rule tests, part 3; goal: each other rule node, not Rust dispatch, is a
  black-box case or is excluded with a class) converts them after T18 (trace
  oracle and case runner, extension 3; goal: the trace oracle maps and proves
  the calls of the rule nodes that T17 did not map, and fails closed on each
  other call) maps the calls:
  - `std_test.py::test_improper_configs_are_rejected[rule_config_dict7]`:
    the error call of `RuleSet.get_rulepack(config)`. The config model does
    not have the key `rules:capitalisation.functions:capitalisation_policy`.
  - `std_AL09_CP02_RF06_combo_test.py::test__rules__std_AL09_CP02_RF06`,
    nodes `rules3`, `rules6`, `rules7`, and `rules8`: the call
    `Linter(dialect=..., rules=...).lint_string(sql, fix=True)`. The
    violations of the fix run are not the violations of a lint run.
  - `std_roundtrip_test.py::test__cli__command__fix_templated[CP01]` and
    `[LT01]`: 3 calls of `CliRunner.invoke` (lint, fix, lint) with a path in
    a temporary folder that has a `.sqlfluff` file, in the sqlfluff root.
    The SQL has Jinja tags.
- Not in the scope of T7 (the Jinja rule nodes, 15 nodes). T18 (convert the
  rule tests, part 3, the Jinja rule nodes; goal: each rule node that needs
  the Jinja templater is a black-box case marked for the Jinja templater
  stone) has them and the 2 `test__cli__command__fix_templated` nodes; T22
  has the other 5 nodes above.
  With the oracle of T17: `std_LT01_jinja_alignment_test.py` 8 nodes (refused:
  the config key `align_scope`), `std_JJ01_test.py` 5 nodes (4 refused: the
  Jinja context and delimiters; `test_lint_jj01_pickled_config` has no traced
  call, only an untraced Linter render and parse), and the 2 `templated_*`
  nodes of `std_ST12_test.py` (each call maps).
- Asserts: each of the 87 asserts of the 49 converted nodes has a check that
  cites it. No case uses a row of
  [s7-tests-not-reproduced.md](../docs/decisions/s7-tests-not-reproduced.md).
- Speed: a full local `sqll-harness s7 run` (3 suites, 3 tools) took 11.2 s
  and 11.3 s before T7 (T17 data), and 35.0 s after: the 49 nodes add 87
  cases for each tool, and most are CLI runs. The oracle run (2 tools) took
  6.2 s before (T17 data) and 16.2 s after. No tool code changes, so no
  benchmark changes.

## Rule tests, part 3, the Jinja rule nodes (T18)

T18 (convert the rule tests, part 3, the Jinja rule nodes; goal: each rule
node that needs the Jinja templater is a black-box case marked for the Jinja
templater stone) of S7 (CLI and config parity: the sqlfluff CLI, config, and
Python rule tests as black-box cases; sqll passes 100% of the converted cases;
cases that need the Jinja templater move to the Jinja templater stone)
converts 15 nodes and excludes 2 nodes of its 17 nodes. 13 converted nodes
need Jinja and move to S11 (Jinja templater: the last stone; decision of the human owner
(2026-11-07): do not write a Jinja engine in sqll; decide with data how sqll
supports Jinja; sqll passes 100% of the Jinja cases that the decision keeps,
and S8 (code generation: types of query parameters and result columns as JSON
Schema; the JSON Schema output is valid and correct for each parameter style,
code made from the schema by one existing tool compiles, and the harness shows
one parse for each file when one command lints and generates code) supports
Jinja if kept; each other Jinja case is in a known-failure list with its
reason).

| Source file | Converted in T18 | Needs Jinja | Excluded in T18 | Goal of T18 |
|---|---|---|---|---|
| `std_JJ01_test.py` | 4 | 4 | 1 `python-internal` | Each rule node that needs the Jinja templater is a black-box case marked for the Jinja templater stone |
| `std_LT01_jinja_alignment_test.py` | 7 | 5 | 1 `needs-python-runtime` | Each rule node that needs the Jinja templater is a black-box case marked for the Jinja templater stone |
| `std_ST12_test.py` (`templated_*`) | 2 | 2 | 0 | Each rule node that needs the Jinja templater is a black-box case marked for the Jinja templater stone |
| `std_roundtrip_test.py` (`test__cli__command__fix_templated`) | 2 | 2 | 0 | Each rule node that needs the Jinja templater is a black-box case marked for the Jinja templater stone |
| Total | 15 | 13 | 2 | Each rule node that needs the Jinja templater is a black-box case marked for the Jinja templater stone |

- Data: a trace (`trace-nodes`, then `oracle.map_call` on each traced call)
  of the 17 nodes with sqlfluff and with `sqlfluff[rs]`, on 2026-11-17. Each
  node passed in both traces. Each mapped case has the same inputs in both
  traces. With the oracle of T17 (trace oracle and case runner, extension 2;
  goal: the trace oracle maps and proves the calls of the remaining rule nodes
  that T16 did not map, and fails closed on each other call), the oracle
  refused 14 nodes: the Jinja context and delimiters (4), the key
  `align_scope` (8), and the `.sqlfluff` file in the temporary folder of a
  CLI call in the sqlfluff root (2).
- New maps (the design record, "Trace oracle", "Config model", and "Limits
  of the oracle"):
  - Extra keys of the config model (`EXTRA_KEYS` of
    `scripts/s7-tests/s7config.py`): each key of the Jinja context
    (`[sqlfluff:templater:jinja:context]`), the 6 Jinja delimiters, and the 9
    keys of a layout type (`ALLOWABLE_LAYOUT_CONFIG_KEYS` of sqlfluff). The
    proof (the CLI loads the `.sqlfluff` file as the same config) checks each
    value. Each other key that the default config does not have is still an
    error.
  - A CLI call in the sqlfluff root with a config or ignore file in its
    temporary folder: the trace runs the call again in a copy of the folder,
    with the copy as the working folder (`cwd_outputs`). The oracle maps the
    call to its `cwd: tmp` case only if that run gives each output of the
    call (exit code, stdout, stderr, files, exception). Thus a config key
    that the CLI reads only from the working folder fails closed: a test tree
    node with `output_line_length = 30` in the folder gives other stdout and
    is refused.
- Fail-closed tests: the config model test (each extra key maps; another
  Jinja key, the context of another templater, a nested context key, another
  layout key, a Python function in the context, and a text that loads as a
  number are errors), a third test tree for `trace-nodes` (3 maps and 3
  refusals), and the oracle script on the recorded traces (exit code 1 for a
  changed Jinja context, layout key, or folder config file, and for a missing
  run in the folder, an error of it, or other outputs of it). The T16 test
  tree node `test_tmp_config` now maps with a case.
- needs_jinja: the SQL of each Jinja node has Jinja tags, or its config gives
  Jinja delimiters. The 2 nodes
  `test_lt01_alias_alignment_edge_case_no_segments_on_line` and
  `test_lt01_alias_alignment_target_segment_not_found` have no Jinja tag and
  no Jinja key in the SQL or the config: they do not need Jinja, and S7
  keeps them (`needs_jinja: false`).
- Excluded (`exclusions.yml`):
  - `test_lint_jj01_pickled_config` (`python-internal`): it calls
    `Linter.parse_path` and `Rule.crawl` with a pickled config. The trace has
    no traced call, only an untraced Linter render and parse; the oracle
    checks the class.
  - `test_lt01_alias_alignment_with_jinja_uses_source_positions`
    (`needs-python-runtime`, G1.3): its Jinja context has 2 Python functions
    (`generate_surrogate_key` and `ref`). A config file cannot give a Python
    function; the config model refuses it (not a scalar). It is a Jinja node:
    S11 (Jinja templater: the last stone; decision of the human owner
(2026-11-07): do not write a Jinja engine in sqll; decide with data how sqll
supports Jinja; sqll passes 100% of the Jinja cases that the decision keeps,
and S8 (code generation: types of query parameters and result columns as JSON
Schema; the JSON Schema output is valid and correct for each parameter style,
code made from the schema by one existing tool compiles, and the harness shows
one parse for each file when one command lints and generates code) supports
Jinja if kept; each other Jinja case is in a known-failure list with its
reason) decides if sqll supports it.
- Checks that are stronger than their asserts (the case file gives the
  reason): the exact fixed SQL of each LT01 fix case (the source checks the
  lines of the fixed SQL), the exact fixed file of the
  `test__cli__command__fix_templated` fix case (the source checks the Jinja
  tags of the file), and the exit code of each lint case.
- Asserts: each of the 29 asserts of the 15 converted nodes has a check that
  cites it. No case uses a row of
  [s7-tests-not-reproduced.md](../docs/decisions/s7-tests-not-reproduced.md).

The 13 converted nodes that need Jinja and move to S11 (Jinja templater: the last stone; decision of the human owner
(2026-11-07): do not write a Jinja engine in sqll; decide with data how sqll
supports Jinja; sqll passes 100% of the Jinja cases that the decision keeps,
and S8 (code generation: types of query parameters and result columns as JSON
Schema; the JSON Schema output is valid and correct for each parameter style,
code made from the schema by one existing tool compiles, and the harness shows
one parse for each file when one command lints and generates code) supports
Jinja if kept; each other Jinja case is in a known-failure list with its
reason):

| Node | Goal of S11 |
|---|---|
| `std_JJ01_test.py::test_lint_jj01_custom_delimiters` | Jinja templater (the last stone): sqll passes 100% of the Jinja cases that the decision of the human owner keeps; each other Jinja case is in a known-failure list with its reason |
| `std_JJ01_test.py::test_lint_jj01_mixed_custom_and_default_delimiters` | Jinja templater (the last stone): sqll passes 100% of the Jinja cases that the decision of the human owner keeps; each other Jinja case is in a known-failure list with its reason |
| `std_JJ01_test.py::test_lint_jj01_custom_block_delimiters` | Jinja templater (the last stone): sqll passes 100% of the Jinja cases that the decision of the human owner keeps; each other Jinja case is in a known-failure list with its reason |
| `std_JJ01_test.py::test_lint_jj01_partial_delimiter_override` | Jinja templater (the last stone): sqll passes 100% of the Jinja cases that the decision of the human owner keeps; each other Jinja case is in a known-failure list with its reason |
| `std_LT01_jinja_alignment_test.py::test_lt01_alias_alignment_with_jinja_coordinate_space_config_key` | Jinja templater (the last stone): sqll passes 100% of the Jinja cases that the decision of the human owner keeps; each other Jinja case is in a known-failure list with its reason |
| `std_LT01_jinja_alignment_test.py::test_lt01_alias_alignment_non_rendered_longer_than_template` | Jinja templater (the last stone): sqll passes 100% of the Jinja cases that the decision of the human owner keeps; each other Jinja case is in a known-failure list with its reason |
| `std_LT01_jinja_alignment_test.py::test_lt01_alias_alignment_source_coordinate_space_explicit` | Jinja templater (the last stone): sqll passes 100% of the Jinja cases that the decision of the human owner keeps; each other Jinja case is in a known-failure list with its reason |
| `std_LT01_jinja_alignment_test.py::test_lt01_alias_alignment_templated_next_segment` | Jinja templater (the last stone): sqll passes 100% of the Jinja cases that the decision of the human owner keeps; each other Jinja case is in a known-failure list with its reason |
| `std_LT01_jinja_alignment_test.py::test_lt01_alias_alignment_templated_siblings` | Jinja templater (the last stone): sqll passes 100% of the Jinja cases that the decision of the human owner keeps; each other Jinja case is in a known-failure list with its reason |
| `std_ST12_test.py::test__rules__std_ST12_templated_loop_no_false_positive` | Jinja templater (the last stone): sqll passes 100% of the Jinja cases that the decision of the human owner keeps; each other Jinja case is in a known-failure list with its reason |
| `std_ST12_test.py::test__rules__std_ST12_templated_consecutive_semicolons_detected` | Jinja templater (the last stone): sqll passes 100% of the Jinja cases that the decision of the human owner keeps; each other Jinja case is in a known-failure list with its reason |
| `std_roundtrip_test.py::test__cli__command__fix_templated[CP01]` | Jinja templater (the last stone): sqll passes 100% of the Jinja cases that the decision of the human owner keeps; each other Jinja case is in a known-failure list with its reason |
| `std_roundtrip_test.py::test__cli__command__fix_templated[LT01]` | Jinja templater (the last stone): sqll passes 100% of the Jinja cases that the decision of the human owner keeps; each other Jinja case is in a known-failure list with its reason |

- Speed: `scripts/verify --s7` (machine lock) gives `s7-run` 31.3 s and
  `s7-oracle` 16.1 s; at T7 (PR #105) they were 27.5 s and 13.1 s. The 15
  nodes add 26 cases for each tool, and the trace runs 6 CLI calls again in
  their folder. No tool code changes, so no benchmark changes; the pull
  request gives the `bench compare` result.

## Rust dispatch tests (T8)

T8 (Rust dispatch tests cp01, cp03, cp04: classification and conversion;
goal: each Rust dispatch node is converted or excluded by decision 3) of S7
(CLI and config parity: the sqlfluff CLI, config, and Python rule tests as
black-box cases; sqll passes 100% of the converted cases; cases that need the
Jinja templater move to the Jinja templater stone) converts 1 node and
excludes 100 nodes of its 101 nodes. The pilot of T2 (case format, case
runner, and pilot cases; goal: one case format and one runner run pilot cases
through a tool binary) excluded the 102nd node
(`test__cp01_dispatch__ignore_words_parity`); T8 gives its reason the S1 data
too.

| Source file | Nodes | Converted | `engine-comparison` | `python-internal` | Goal of T8 |
|---|---|---|---|---|---|
| `cp01_rust_dispatch_test.py` | 39 | 1 | 35 (1 by T2) | 3 | Each Rust dispatch node is converted or excluded by decision 3 |
| `cp03_rust_dispatch_test.py` | 39 | 0 | 36 | 3 | Each Rust dispatch node is converted or excluded by decision 3 |
| `cp04_rust_dispatch_test.py` | 24 | 0 | 21 | 3 | Each Rust dispatch node is converted or excluded by decision 3 |
| Total | 102 | 1 | 92 | 9 | Each Rust dispatch node is converted or excluded by decision 3 |

The data of decision 3 for each excluded group (`exclusions.yml` gives each
node with its reason of one line; the S1 counts are of the pinned sqlfluff
4.4.0 fixtures in `test/fixtures/rules/std_rule_cases/`). S1 (binary test
harness: run the sqlfluff test fixtures through a binary, not through function
calls; sqlfluff passes 100% of the cases through the harness, and the results
of the other tools are recorded) runs these data cases with sqlfluff and with
`sqlfluff[rs]` (`use_rust_rules = true`), and each tool passes 2527 of the 2527
rule cases ([results/s1/summary.json](../results/s1/summary.json)).

| Group | Nodes | Class | What the source assert does | S1 data cases of the same rule |
|---|---|---|---|---|
| `test__cp01_dispatch__fix_parity` | 32 | `engine-comparison` | Compares the fixed SQL of `use_rust_rules` True and False (4 policies, 8 SQL); no expected value | `CP01.yml`: 29 cases, 16 with `fix_str` |
| `test__cp03_dispatch__fix_parity` | 35 | `engine-comparison` | The same (7 policies, 5 SQL) | `CP03.yml`: 17 cases, 8 with `fix_str` |
| `test__cp04_dispatch__fix_parity` | 20 | `engine-comparison` | The same (4 policies, 5 SQL) | `CP04.yml`: 5 cases, 4 with `fix_str` |
| `ignore_words_parity` (cp01, cp03, cp04) | 3 | `engine-comparison` | The same, with `ignore_words` | `CP01.yml`, `CP03.yml`, `CP04.yml` (as above) |
| `test__dispatch__rule_without_rust_path_falls_back` | 1 | `engine-comparison` | The same for LT01, a rule with no Rust path | The 9 `LT01-*.yml` files: 188 cases, 82 with `fix_str` |
| `test__dispatch__cp02_inherits_eval_rust_and_falls_back` | 1 | `engine-comparison` | The same for CP02, a rule with no Rust path of its own | `CP02.yml`: 48 cases, 25 with `fix_str` |
| `engages_rust_only_when_enabled` (cp01, cp03, cp04) | 3 | `python-internal` | A spy (`mock.patch` of `sqlfluffrs.cp0N_violations`) checks if the Rust detection runs | `CP01.yml`, `CP03.yml`, `CP04.yml` (as above); they cover the result of the rule, not which detection runs, and the CLI does not show it |
| `regex_ignore_falls_back_to_python` (cp01, cp03, cp04) | 3 | `python-internal` | A spy checks that `ignore_words_regex` does not call the Rust detection | `CP01.yml`, `CP03.yml`, `CP04.yml` (as above), for the result |
| `not_hijacked_by_cp01_rust_path` (cp03, cp04) | 2 | `python-internal` | 2 spies check which Rust detection runs | `CP03.yml`, `CP04.yml` (as above), for the result |
| `test__dispatch__rust_error_is_recoverable` | 1 | `python-internal` | A mock makes the Rust detection raise `RuntimeError` | `CP01.yml` (as above), for the result; the CLI cannot make this error |

- Converted (1 node, 1 case):
  `cp01_rust_dispatch_test.py::test__use_rust_rules_requires_rust_parser`. Its
  expected value is an error that the CLI shows: `FluffConfig.from_string` of a
  config with `use_rust_parser=False` and `use_rust_rules=True` raises
  `SQLFluffUserError` (match `use_rust_parser`). The case runs `lint -` in a
  temporary folder with that config as the `.sqlfluff` file: exit code 2 and
  `Error loading config: use_rust_rules is enabled but use_rust_parser is
  disabled. ...` on stdout. It has no `skipif`, so sqlfluff and `sqlfluff[rs]`
  run it.
- Data: a trace (`trace-nodes`, then `oracle.map_call` and
  `oracle.check_internal` on each node) of the 102 nodes with sqlfluff and
  with `sqlfluff[rs]`, on 2026-11-17. With sqlfluff (no sqlfluffrs), 101 nodes
  skip (`Skipped: Rust parser not available`) and the converted node passes.
  With `sqlfluff[rs]`, the 102 nodes pass. With the oracle of T18 (convert the
  rule tests, part 3, the Jinja rule nodes; goal: each rule node that needs the
  Jinja templater is a black-box case marked for the Jinja templater stone),
  the oracle refused the error of the converted node (an error of a
  FluffConfig construction), the 9 mock and spy nodes failed the
  `python-internal` check with sqlfluff (skipped), and the runner gave the
  converted case the status `error` with sqlfluff-rs (`RustConfigConflict`).
- New maps and rules (the design record, "Case runner", "Exclusions", "Trace
  oracle", and "Limits of the oracle"):
  - An error of `FluffConfig.from_string(S)` with no overrides: the trace
    gives S to the CLI as the `.sqlfluff` file and runs `lint -` in process.
    The oracle maps the error to its `cwd: tmp` case only if the first error
    of that run is an error of `FluffConfig.from_root` (the config loader of
    the CLI) with the same type and message. With overrides, the trace has no
    CLI input and the oracle refuses it.
  - A mock or spy node: the trace records the target of each `unittest.mock`
    patch (`mocks`). A `python-internal` node with a Linter or test helper
    call and no mock is an error. With sqlfluff, a `python-internal` node can
    skip only with the reason `Skipped: Rust parser not available` and no
    traced call (`skip_reason`); with `sqlfluff-rs` it must pass. Thus the 9
    mock and spy nodes are checked with `sqlfluff-rs`: each passes, and each
    has Linter string calls and `sqlfluffrs.cp0N_violations` patches.
  - The sqlfluff-rs layer: a `cwd: tmp` case whose `.sqlfluff` file sets each
    key of the layer (`use_rust_parser`, `use_rust_rules`) in `[sqlfluff]`
    runs with no layer. The trace oracle puts the layer under the settings of
    the test (`force_rust`), so the layer changes nothing. Each other input
    with a layer key is still an `error`.
  - `engine-comparison`: the oracle does not check this class.
    `harness/tests/test_s7_tests_rust_dispatch.py` reads the source of each
    Rust dispatch test and gives each node its class: `python-internal` if it
    calls `mock.patch`, `engine-comparison` if each assert compares 2 calls
    that are the same but for `"True"` and `"False"`, else converted. The
    exclusion list and the case files must agree, and each reason must give
    the S1 counts above.
- The trace of the spy node
  `commands_test.py::test__get_filtered_parse_violations_caches_rulepack_per_config`
  now has `mocks` (`Linter.get_rulepack`). The other nodes of the recorded
  result before T8, and their traces, do not change.
- Asserts: the 1 assert of the converted node (`L161:raises`) has 2 checks
  that cite it (exit code and stdout). No case uses a row of
  [s7-tests-not-reproduced.md](../docs/decisions/s7-tests-not-reproduced.md).
- The `rules` group after T8: 208 nodes, converted 97, excluded 106, not
  converted 5. The 5 nodes are of T22 (convert the rule tests, part 3; goal:
  each other rule node, not Rust dispatch, is a black-box case or is excluded
  with a class): `test_improper_configs_are_rejected[rule_config_dict7]` and
  the 4 `test__rules__std_AL09_CP02_RF06` nodes `rules3`, `rules6`, `rules7`,
  and `rules8`. Each of the 102 Rust dispatch nodes is converted or excluded.
- Speed: `scripts/verify --s7` (machine lock) gives `s7-run` 30.0 s and
  `s7-oracle` 15.6 s; at T18 (PR #109) they were 31.3 s and 16.1 s. The 1 new
  case for each tool and the 10 new traced nodes are in the noise. No tool
  code changes and no benchmark input changes (each changed path is a path
  of the S7-tests track: the S7 harness, its tests, its script, its results,
  and its documents), so no benchmark changes.
- Review round 1 (2026-11-18): the acceptance of T8 asks for the S1 data
  counts in each reason. The 9 `python-internal` reasons did not give them.
  Each now gives the counts of the rule of its file (for the result of the
  rule, not for the detection that the spy checks), and
  `test_each_rust_dispatch_exclusion_gives_its_reason` checks the counts for
  the 2 classes. Only these 9 reasons of `report.json` change.

## Rule tests, part 3 (T22)

T22 (convert the rule tests, part 3; goal: each other rule node, not Rust
dispatch, is a black-box case or is excluded with a class) of S7 (CLI and
config parity: the sqlfluff CLI, config, and Python rule tests as black-box
cases; sqll passes 100% of the converted cases; cases that need the Jinja
templater move to the Jinja templater stone) converts the last 5 rule nodes
that the oracle refused, with 2 new maps. No node needs Jinja and no node is
excluded.

| Source file | Converted in T22 | Excluded in T22 | Map | Goal of T22 |
|---|---|---|---|---|
| `std_test.py` (`test_improper_configs_are_rejected[rule_config_dict7]`) | 1 | 0 | The `capitalisation_policy` of the functions | Each other rule node, not Rust dispatch, is a black-box case or is excluded with a class |
| `std_AL09_CP02_RF06_combo_test.py` (`test__rules__std_AL09_CP02_RF06`: `rules3`, `rules6`, `rules7`, `rules8`) | 4 | 0 | A fix run whose violations are not those of a lint run | Each other rule node, not Rust dispatch, is a black-box case or is excluded with a class |
| Total | 5 | 0 | 2 maps | Each other rule node, not Rust dispatch, is a black-box case or is excluded with a class |

- Data: a trace (`trace-nodes`, then `oracle.map_call` on each traced call)
  of the 5 nodes with sqlfluff and with `sqlfluff[rs]`, on 2026-11-20. Each
  node passed in both traces. With the oracle of T8 (Rust dispatch tests
  cp01, cp03, cp04: classification and conversion; goal: each Rust dispatch
  node is converted or excluded by decision 3), the oracle refused a call of
  each node:
  - `rule_config_dict7`: the error call of `RuleSet.get_rulepack(config)`.
    The config model refused the key
    `rules:capitalisation.functions:capitalisation_policy` (the default config
    does not have it), so the trace had no CLI input.
  - `rules3`, `rules6`, `rules7`, `rules8`: the call
    `Linter(dialect=..., rules=...).lint_string(sql, fix=True)`. The lint run
    of the same SQL gives 1 more CP02 violation (line 11, position 10) than
    the fix run, in each of the 4 nodes (for example `rules3`: 9 violations
    in the fix run, 10 in the lint run). The lint command cannot show the
    violations of the fix run.
- New maps (the design record, "Trace oracle", "Config model", and "Limits
  of the oracle"):
  - The `capitalisation_policy` of the functions is an extra key of the
    config model (`EXTRA_KEYS` of `scripts/s7-tests/s7config.py`). The rule
    `capitalisation.functions` (CP03) reads `extended_capitalisation_policy`;
    `RuleSet.get_rulepack` reads the section with `get_section`, checks the
    value, and gives each key of the section to the rule. The proof is as for
    each key: the CLI loads the `.sqlfluff` file as the same config, and the
    CLI run of the error call gives the same error first
    (`RuleSet.get_rulepack`, `SQLFluffUserError: Invalid option 'blah' for
    capitalisation_policy configuration. ...`). The same key in another
    section that the default config does not give it (for example
    `capitalisation.types`) and each other key of the functions are still
    errors.
  - A fix run whose violations are not those of a lint run: a
    `Linter.lint_string` call with `fix=True` maps only to its `fix -` case
    if the node reads only `fix_string` of the result. The trace watches the
    result of such a call (`watch_reads`: a subclass of the class of the
    result records each attribute and each special method that the node reads
    after the call) and records `reads`. The 4 nodes read only `fix_string`
    (`["fix_string"]` in both traces). The oracle refuses each other read
    (for example `violations`, `check_tuples`, `__iter__`), a call with no
    `reads`, and such a call of `lint_string_wrapped`. A fix call with the
    same violations as a lint run gives the lint case and the fix case, as
    before, and the trace does not watch it.
- The case runner needs no change: the 5 nodes are `cli` cases in a
  temporary folder with a `.sqlfluff` file (the case form of T16 (trace oracle
  and case runner, extension 1; goal: the trace oracle maps and proves the
  calls that the remaining rule nodes use, and fails closed on each other
  call) and T17 (trace oracle and case runner, extension 2; goal: the trace
  oracle maps and proves the calls of the remaining rule nodes that T16 did
  not map, and fails closed on each other call)).
- Cases: `rule_config_dict7` has 1 case, `rejected` (`lint -`, exit code 2,
  and the `User Error` on stderr). Each `test__rules__std_AL09_CP02_RF06` node
  has 2 cases: `fix` (`fix -`: exit code 1, because 2 AL09 violations of the
  fix run have no fix, and the fixed SQL on stdout), and `lint_fixed` (`lint
  -f json -` of the fixed SQL: exit code 0 and no violation). These nodes have
  no lint case of the input SQL.
- Fail-closed tests (`harness/tests/test_s7_tests_oracle.py`): the config
  model test (the key of the functions maps; the same key of
  `capitalisation.types` and another key of the functions are errors); a
  fifth test tree for `trace-nodes` and the oracle script (3 nodes that map:
  a fix run with other violations that reads only `fix_string`, a fix run
  with the same violations, and the error of the functions key; 6 refused
  nodes: a read of `violations`, of `check_tuples`, and of `__iter__`, a
  `lint_string_wrapped` fix run, the key of `capitalisation.types`, and
  another key of the functions). The oracle script gives exit code 0 on the
  trace of the tree and on the recorded traces, and exit code 1 for a changed
  input of each map, for a lint case of the fix-only call, and for each
  unmapped call. The T17 test tree node `test_rulepack_error_unknown_key` now
  gives the key to `capitalisation.types`: the map knows the key of the
  functions, and the node still proves the refusal of an unknown key.
- Asserts: each of the 9 asserts of the 5 converted nodes has a check that
  cites it (`L106:raises`: the exit code and the stderr; `L246`: the stdout
  of `fix`; `L251`: the violations of `lint_fixed`). No case uses a row of
  [s7-tests-not-reproduced.md](../docs/decisions/s7-tests-not-reproduced.md).
- The `rules` group after T22: 208 nodes, converted 102, excluded 106, not
  converted 0. Each rule node is converted or excluded with a class of
  decision 2 (`exclusions.yml` gives each excluded node with its class and a
  reason of one line).
- The other nodes of the recorded result before T22, and their traces, do
  not change: the recorded traces add only the 5 nodes.
- Speed: `scripts/verify --s7` (machine lock) gives `s7-run` 42.7 s and
  `s7-oracle` 21.1 s. At T8 (PR #110), this file gives 30.0 s and 15.6 s, and
  the last local run of T8 (head `c7b3e9f`) gave 37.9 s and 24.5 s: the time
  of one run changes by more than the 5 new nodes add. The 5 nodes add 9
  cases for each tool (each a CLI run) and 5 traced nodes for each oracle
  tool. No tool code, adapter, or benchmark input changes (each changed path
  is a path of the S7-tests track), so no benchmark changes. `sqll-harness
  bench compare` of 2 full-profile reports (dialect ansi, sqlfluff and
  sqruff; BASE main `7ab4c39`, NEW `c5e2afd`; this machine, serial, machine
  lock): 20 compared, slower 0, faster 0, same 19, not valid in both 1
  (sqruff `fix/ansi/large`: warmup timeout in both).

## Trace oracle, extension 4 (T19)

T19 (trace oracle and case runner, extension 4; goal: the trace oracle maps
and proves each config call of the config nodes that a CLI command shows, and
fails closed on each other call) of S7 (CLI and config parity: the sqlfluff
CLI, config, and Python rule tests as black-box cases; sqll passes 100% of the
converted cases; cases that need the Jinja templater move to the Jinja
templater stone). The design record gives each map and its limits ("Trace
oracle", "Limits of the oracle").

- Data before T19: a trace of the 138 `config` and `config_fixtures` nodes
  that were not converted, with sqlfluff and with `sqlfluff[rs]`
  (2026-11-20), gave the plan data of T17 (trace oracle and case runner,
  extension 2; goal: the trace oracle maps and proves the calls of the
  remaining rule nodes that T16 did not map, and fails closed on each other
  call): each call maps 4, no traced call 129, refused 5. The 5 refused
  calls: 3 errors of `FluffConfig(...)` (2 `templater_selection` nodes and
  `validate_configs_indirect`), 1 error of `FluffConfig.from_kwargs()`
  (`test__config_missing_dialect`), and 1 simple-API parse with a config
  (`test__api__immutable_config`).
- New maps:
  - An error of a FluffConfig construction: the configs and overrides of
    `FluffConfig` as a `.sqlfluff` file (`s7config.input_text`), the
    arguments of `FluffConfig.from_kwargs` as lint options, and the
    overrides `dialect`, `rules`, and `exclude_rules` of
    `FluffConfig.from_string` as lint options. The CLI run (`lint [options]
    -`) must give the same error first, from `FluffConfig.from_root` (the
    config loader of each command) or from
    `FluffConfig.verify_dialect_specified` (the dialect check of each
    command). The CLI message can name the file of the case
    (`'{tmp}/.sqlfluff'`) where the message of `FluffConfig` names
    `'<provided configs>'` or `'<provided overrides>'`.
  - A simple-API parse with a config: `parse -f json -` with the SQL on
    stdin in a temporary folder with the `.sqlfluff` file of the config
    model. The trace runs the case in process, and the parse tree of the run
    must be the tree that the call returned.
- Fail-closed checks (exit code 1 with a message): an error of
  `FluffConfig.from_path` or `from_root` (config files of a folder tree), of
  `FluffConfig` with `extra_config_path`, `ignore_local_config`, or
  `plugin_manager`, of a construction with a value that is not a scalar, of
  `from_string` with another override, an error that the CLI gives in
  another way or not first, an error of `verify_dialect_specified` outside a
  construction; a parse that raised, a parse with `config_path`, with a
  config that the model does not map, or with another tree in the CLI run.
  A FluffConfig loader call that returns is not a traced call: a case of
  such a node has no traced call, and the oracle fails closed on it.
- Changed checks of the older maps: the T8 (Rust dispatch tests cp01, cp03,
  cp04: classification and conversion; goal: each Rust dispatch node is
  converted or excluded by decision 3) test tree node
  `test_string_error_overrides` (`from_string` with the override `dialect`)
  now maps to `lint --dialect ansi -`; the T17 test tree node
  `test_config_error` (`FluffConfig(configs=...)` with no dialect) is still
  refused, now because the CLI gives another error first (the templater
  error, not the dialect error).
- Proof nodes (2):
  `fluffconfig_test.py::test__config__validate_configs_indirect` (case
  `outdated`: `lint -` with the `.sqlfluff` file of the configs; exit code 2
  and `Error loading config: Config file '{tmp}/.sqlfluff' set an outdated
  config value rules:L003:lint_templated_tokens.` on stdout) and
  `fluffconfig_test.py::test__config_missing_dialect` (case `no_dialect`:
  `lint -` in an empty folder; exit code 2 and `User Error: No dialect was
  specified. ...` on stderr). sqlfluff and `sqlfluff[rs]` pass both, and
  each agrees with its trace. sqruff fails both with `unsupported`: the
  cases have no sqruff translation. Each of the 3 asserts has a check that
  cites it.
- The recorded results change only by the 2 proof nodes: the other nodes of
  `report.json` and `oracle.json`, and their traces, do not change.

### Plan data (T19)

The plan data of T9 (convert the config tests; goal: the 140 nodes of
`config` and `config_fixtures` are black-box cases or excluded with a class).
A trace with the oracle of T19 (`trace-nodes`, then `oracle.map_call` on each
traced call), on 2026-11-20, of the 136 `config` and `config_fixtures` nodes
that are not converted after T19 (the 2 proof nodes of T19 are not in this
set). Each of the 136 nodes passed in each trace, and the 2 traces give the
same column for each node. The columns are those of "Plan data (T17)".

| Group | Tool | Nodes | Each call maps | No traced call | Untraced | Refused |
|---|---|---|---|---|---|---|
| `config` | sqlfluff | 133 | 7 | 126 | 0 | 0 |
| `config` | sqlfluff-rs | 133 | 7 | 126 | 0 | 0 |
| `config_fixtures` | sqlfluff | 3 | 0 | 3 | 0 | 0 |
| `config_fixtures` | sqlfluff-rs | 3 | 0 | 3 | 0 | 0 |

- Each call maps (7, `fluffconfig_test.py`): the 2 errors of
  `test__config__templater_selection` (`afefhlsakufe` and the empty name),
  `test__api__immutable_config` (the parse map; its 2 asserts read the
  config object), and the 4 nodes that mapped before T19
  (`test__config__nested_config_tests`, `test__config__rules_set_to_none`,
  `test__config__rules_group_with_exclude`, and
  `test__config__invalid_prefer_quoted_keyword_style`).
- No traced call (129): `fluffconfig_test.py` 25, `ini_test.py` 4,
  `loader_test.py` 39, `validate_test.py` 58 (`config`), and
  `helpers/file_test.py` 2 and `linter/discovery_test.py` 1
  (`config_fixtures`). They read a FluffConfig object or call the loader,
  validate, and path functions in Python; no node has an untraced call.
- Refused: 0. The refused calls of the plan data of T17 map now.

- Speed: `scripts/verify --s7` (machine lock) gives `s7-run` 41.9 s and
  `s7-oracle` 19.4 s; at T22 (PR #112) this file gives 42.7 s and 21.1 s. The
  2 new nodes add 2 cases for each tool and 2 traced nodes for each oracle
  tool. No tool code, adapter, bench code, or benchmark input changes (each
  changed path is a path of the S7-tests track), so no benchmark changes.
  `sqll-harness bench compare` of 2 full-profile reports (dialect ansi,
  sqlfluff and sqruff; this machine, serial, machine lock; both runs at the
  first commit of PR #115, `b2bdf75`, with the same tools and bench code as
  main `c2c70f3`): 20 compared, slower 0, faster 0, same 19, not valid in
  both 1 (sqruff `fix/ansi/large`: warmup timeout in both).

## Config tests (T9)

T9 (convert the config tests; goal: the 140 nodes of `config` and
`config_fixtures` are black-box cases or excluded with a class) of S7 (CLI
and config parity: the sqlfluff CLI, config, and Python rule tests as
black-box cases; sqll passes 100% of the converted cases; cases that need the
Jinja templater move to the Jinja templater stone) converts 7 nodes and
excludes 129 nodes. Thus each of the 140 nodes is converted or excluded with
a class, and no node of the 2 groups is not converted yet. It uses the maps
of T19 (trace oracle and case runner, extension 4; goal: the trace oracle
maps and proves each config call of the config nodes that a CLI command
shows, and fails closed on each other call), PR #115, and the older maps. No
change to the trace oracle, the case runner, or a tool.

| Source file | Group | Nodes | Converted | Excluded (`python-internal`) | Goal of T9 |
|---|---|---|---|---|---|
| `core/config/fluffconfig_test.py` | `config` | 36 | 11 (7 in T9; 2 of T2, 2 of T19) | 25 | The 140 nodes of `config` and `config_fixtures` are black-box cases or excluded with a class |
| `core/config/ini_test.py` | `config` | 4 | 0 | 4 | The 140 nodes of `config` and `config_fixtures` are black-box cases or excluded with a class |
| `core/config/loader_test.py` | `config` | 39 | 0 | 39 | The 140 nodes of `config` and `config_fixtures` are black-box cases or excluded with a class |
| `core/config/validate_test.py` | `config` | 58 | 0 | 58 | The 140 nodes of `config` and `config_fixtures` are black-box cases or excluded with a class |
| `core/helpers/file_test.py` | `config_fixtures` | 2 | 0 | 2 | The 140 nodes of `config` and `config_fixtures` are black-box cases or excluded with a class |
| `core/linter/discovery_test.py` | `config_fixtures` | 1 | 0 | 1 | The 140 nodes of `config` and `config_fixtures` are black-box cases or excluded with a class |
| Total | | 140 | 11 | 129 | The 140 nodes of `config` and `config_fixtures` are black-box cases or excluded with a class |

- Data: a trace (`trace-nodes`, then `oracle.map_call` on each traced call)
  of the 136 nodes that were not converted, with sqlfluff and with
  `sqlfluff[rs]`, on 2026-11-30. Each node passed in each trace, and the 2
  traces give the same column for each node: each call maps 7, no traced
  call 129, untraced 0, refused 0 (the plan data of T19).
- Converted (7 nodes, 7 cases, each a `cli` case; the map of each):
  - `test__config__nested_config_tests`: a Linter path call with a config
    from overrides (T16), `lint -f json --dialect ansi --exclude-rules CP02
    test/fixtures/config/inheritance_b`. The source compares the file names
    with Windows separators (`nested\\example.sql`), so on Linux its 6
    asserts do not run. Each check gives what its assert says for the file of
    the assert (the `file` key of a violation check), and the trace output
    has these violations. These checks are stronger than the source run on
    Linux; the case file gives the reason.
  - `test__config__rules_set_to_none` and
    `test__config__rules_group_with_exclude`: the Linter path map (T3),
    `lint -f json <file>` in the sqlfluff root; the CLI reads the config files
    of the fixture folder.
  - `test__config__templater_selection[afefhlsakufe-None-True]` and
    `[-None-True]`: the error of a FluffConfig construction (T19), `lint -`
    in a temporary folder with the `.sqlfluff` file of the overrides: exit
    code 2 and `Error loading config: Requested templater '<name>' which is
    not currently available. ...` on stdout.
  - `test__config__invalid_prefer_quoted_keyword_style`: an error call of
    `RuleSet.get_rulepack` (T17), `lint -` in a temporary folder with the
    `.sqlfluff` file of the config: exit code 2, and on stderr the `User
    Error` and each of the 4 texts of the asserts.
  - `test__api__immutable_config`: the simple-API parse with a config
    (T19), `parse -f json -` in a temporary folder with the `.sqlfluff` file
    of the config model; the check is the parse tree that the call returned.
- Asserts: the 7 nodes have 24 asserts. A check cites each of 18. The other
  6 are rows of
  [s7-tests-not-reproduced.md](../docs/decisions/s7-tests-not-reproduced.md)
  (the first rows of the record), each with its reason:
  - L107 and L108 of the 2 `templater_selection` error nodes: they are in the
    branch of a templater that exists, which does not run for these
    parameters, and they compare the class of the templater object.
  - L429 and L433 of `test__api__immutable_config`: they read the dialect of
    the FluffConfig object before and after the parse. No CLI command shows a
    config object. The case of the node has no citing check (an empty
    `asserts` map); `test_each_recorded_node_has_an_asserts_map` permits
    an empty map only for this node, and only because the record has each
    assert of the source test.
- Jinja: no converted node needs Jinja (the rule of T18: Jinja tags in the
  SQL, or Jinja delimiters in the config). The `.sqlfluff` file of
  `test__api__immutable_config` has a Jinja context value of the fixture
  file, and its SQL has no Jinja tag; S7 keeps it (`needs_jinja: false`). The
  `s11_jinja` count stays 16.
- Excluded (129 nodes, `exclusions.yml`, each with its node id, the class
  `python-internal`, and a reason of one line for each test function):
  fluffconfig_test.py 25, ini_test.py 4, loader_test.py 39, validate_test.py
  58, helpers/file_test.py 2, linter/discovery_test.py 1. Each reads a
  FluffConfig object or calls a loader, validate, or path function of
  sqlfluff in Python. The trace oracle checks the class: each node passes
  with each tool and has no traced call (5 of them patch with
  `unittest.mock`: the 4 `test__config__get_user_config_dir_path` nodes and
  `test__config__load_user_appdir_config`; they have no Linter call). No node
  is `needs-python-runtime` or `environment`: no node needs a Python plugin
  or a condition that the harness cannot make. The nodes that use the Jinja
  templater in Python (for example
  `test__config__templater_selection[jinja-JinjaTemplater-False]` and
  `test__config__toml_ini_context_equivalence[jinja]`) are also
  `python-internal`: they call no CLI command.
- Results: sqlfluff and `sqlfluff[rs]` pass each of the 11 converted config
  nodes, and each agrees with its trace with each tool. sqruff fails the 7
  new nodes with `unsupported: sqlfluff CLI command 'lint'` (6) or `'parse'`
  (1): the cases have no sqruff translation. These are 7 new lines of
  `known_failures/sqruff.txt`, each with its reason.
- Harness tests: the recorded counts change (`test_s7_tests_harness.py`,
  `test_s7_tests_ci.py`, `test_s7_tests_oracle.py`); a new check gives 0
  nodes that are not converted for the 2 groups; the oracle tests check the
  6 rows and the 129 `python-internal` nodes, and use the recorded record as
  the default record (the test trees of the maps get a record with no row,
  as before). No test is skipped or deleted.
- The other nodes of the recorded result before T9, and their traces, do
  not change: `report.json` and the traces add only the 7 converted nodes
  and the 129 excluded nodes.
- Speed: `scripts/verify --s7` (machine lock) gives `s7-run` 50.7 s and
  `s7-oracle` 24.8 s at the T9 head `0645603` (2 runs, the same times); at
  T19 (PR #115) this file gives 41.9 s and 19.4 s. The same check on main
  `821a799` (T19 merged), on this machine on the same day, gives 52.8 s and
  25.0 s: the machine is slower today, and T9 adds no time that the noise
  does not hide. T9 adds 7 cases for each tool (each a CLI run) and 136
  traced nodes for each oracle tool (pytest runs them in about 4 s). No tool
  code, adapter, bench code, or benchmark input changes (each changed path is
  a path of the S7-tests track), so no benchmark changes. `sqll-harness bench
  compare` of 2 full-profile reports (dialect ansi, sqlfluff and sqruff; this
  machine, serial, machine lock; BASE main `821a799`, NEW `0645603`): 20
  compared, slower 0, faster 0, same 19, not valid in both 1 (sqruff
  `fix/ansi/large`: warmup timeout in both).

### Plan data of T20 (T9)

The plan data of T20 (trace oracle and case runner, extension 5; goal: the
trace oracle maps and proves the CLI calls of the CLI nodes that do not use
`CliRunner.invoke`, and fails closed on each other call), from T9. A trace with the
oracle of T19 (`trace-nodes`, then `oracle.map_call` on each traced call), on
2026-11-30, of the 285 `cli` nodes that are not converted, with sqlfluff and
with `sqlfluff[rs]`. The columns are those of "Plan data (T17)". The 2
traces give the same column for each node. With sqlfluff, each of the 285
nodes passed; with `sqlfluff[rs]`, 279 passed and 6 failed (5 nodes of the
column "each call maps" and 1 refused node: the CP01 description of
`use_rust_rules`, as `test__cli__command_directed`; they will be known
failures of sqlfluff-rs).

| Group | Nodes | Each call maps | No traced call | Untraced | Refused |
|---|---|---|---|---|---|
| `cli` | 285 | 197 | 55 | 5 | 33 |

- For T20 (23 nodes): 21 refused nodes with an untraced CLI command
  (`Command.main` and `get_config`): 13 `test__cli__command_lint_nocolor`
  nodes, which also call `Linter.lint_paths` with options, and 8 nodes
  with `CliRunner.invoke` arguments that the trace cannot read (7
  `test__cli__fix_error_handling_behavior` nodes and
  `formatters_test.py::test__cli__fix_no_corrupt_file_contents`). Also the
  2 untraced nodes with only an untraced `get_config`
  (`test_cli_get_default_config`, `test_cli_get_config_color_override`).
  These are the 23 nodes of T20 in the plan data of T17.
- For T21 (trace oracle and case runner, extension 6; goal: the trace
  oracle maps and proves the other calls of the CLI nodes, and fails closed
  on each other call): the other 12 refused nodes: 8
  `test__cli__command_lint_serialize_multiple_files[outfile-*]` (paths in
  the sqlfluff root and a temporary folder in one call), 2 nodes that start
  a new Python process, 1 config file in a temporary folder
  (`test__cli__command_invalid_pyproject_toml_user_error`), and 1 input file
  that is not UTF-8 (`test_encoding[utf-32-utf-32]`). In the plan data of
  T17 this was 14 nodes: the map of T18 for a config file in a temporary
  folder now maps 2 of them.
- The other 3 untraced nodes have an untraced Linter render and parse
  (`python-internal` candidates).
- The trace wrote the 4 ignored files of limit 9 of the design record in the
  submodule; they were removed before the next run, and
  `scripts/check-submodule` gave exit code 0.

## Trace oracle, extension 5 (T20)

T20 (trace oracle and case runner, extension 5; goal: the trace oracle maps
and proves the CLI calls of the CLI nodes that do not use `CliRunner.invoke`,
and fails closed on each other call) of S7 (CLI and config parity: the
sqlfluff CLI, config, and Python rule tests as black-box cases; sqll passes
100% of the converted cases; cases that need the Jinja templater move to the
Jinja templater stone). The design record gives each map and its limits
("Case runner", "Trace oracle", "Limits of the oracle").

- Data before T20: "Plan data of T20 (T9)": 21 refused nodes with an
  untraced CLI command (`Command.main` and `get_config`) and 2 untraced nodes
  with only an untraced `get_config`. The trace shows that each of the 21
  nodes runs a command object directly (`fix([...])` or `lint([...])`, thus
  `Command.main`), not `CliRunner.invoke`: the Linter path options and the
  "arguments that the trace cannot read" of the plan data were the inner
  calls of these commands.
- New maps:
  - Command call (`Command.main` of a sqlfluff command outside each traced
    call): the `cli` case of its argv, with the rules of a CLI call (the
    sqlfluff root, or one temporary folder with its files before and after
    the call). The outputs are the exit code of the `SystemExit` and the
    files of the folder. The command writes to the streams of the node, so
    the case has no stdout or stderr check (a check of them is an error).
  - `get_config` call that returns: the case `lint [options] -` with an
    empty stdin in the sqlfluff root, where the options give the arguments
    of the call (`--config`, `--ignore-local-config`, `--nocolor` or
    `--color`, `-v`, `--dialect`, `--templater`, `--rules`,
    `--exclude-rules`). The trace runs that case in process and records the
    config of each `get_config` call of the run (the lint command has 2);
    the oracle maps the call only if each config of the run is the config of
    the call (the values, the overrides, `extra_config_path`, and
    `ignore_local_config`; an exact compare of the JSON text, so True is not
    1).
  - Case runner: `sqlfluff-rs` gets its layer for a case that gives
    `--config FILE` in a copy of FILE with the 2 layer keys
    (`runner.layered_config`; TOML for `pyproject.toml`, else INI). Before
    T20 such a case was an `error` (`RustConfigConflict`). FILE must exist and
    must have no layer key. FILE must also have no key that ends with `_path`
    or `_dir` in a sqlfluff section: sqlfluff reads such a value as a path
    from the folder of its config file, so the copy in another folder gives
    another value (see "Review of T20"). The runner reads an INI copy again:
    it must be FILE with only the 2 layer keys added. The output of the run
    must not name the folder of the copy (see "Review of T20, round 2").
- Fail-closed checks (exit code 1 with a message): a command call with no
  `args`, `args` that are not a list or a tuple, `prog_name`, `complete_var`,
  `standalone_mode=False`, `windows_expand_args=False`, another argument of
  `Command.main`, the argument `-`, the environment variable `NO_COLOR`, a
  `unittest.mock` patch of the node, 2 temporary folders, paths in the
  sqlfluff root with a temporary folder, a config file in a temporary
  folder with the sqlfluff root as the working folder, a stdin, no
  `SystemExit`, or a stdout or stderr check; a `get_config` call that
  raised (for example `SystemExit` of an unknown dialect), in another
  folder, with a config file in a temporary folder or a config path that is
  not a text, with `ignore_local_config` that is not a bool, with
  `require_dialect` True, with an argument that no option gives (also a
  `nocolor` that is not a bool), with a config that the trace could not
  read, with no CLI run, or whose CLI run did not run, runs another argv or
  stdin, raises, has no `get_config` call, or gives another config; a
  `python-internal` node with a command or `get_config` call. A
  `Command.main` or `get_config` call in another traced call than a CLI or
  command call (for example in a Linter call) is still an untraced call.
  For `sqlfluff-rs`, another form of `--config` (`--config=FILE`, 2
  options, no file), a file that does not exist, a layer key in the
  file, a file that the runner cannot read (not INI, or a value at a table of
  `tool.sqlfluff.core`), a key of a sqlfluff section that ends with `_path`
  or `_dir`, a copy that is not the file with only the layer, and an output
  that names the folder of the copy are an `error`.
- Proof nodes (2):
  - `formatters_test.py::test__cli__fix_no_corrupt_file_contents[...]`
    (command map; case `fix`: `fix --force --dialect postgres
    --disable-progress-bar --nocolor` in the temporary folder with
    `testing.sql`; exit code 1, and `testing.sql` does not change). Its 2
    asserts: `L173:raises` (the exit code) and `L179` (the file).
  - `commands_test.py::test_cli_get_default_config` (`get_config` map; case
    `get_config`: `lint --config test/fixtures/config/toml/pyproject.toml
    --ignore-local-config -` in the sqlfluff root; exit code 2, no dialect).
    The config file sets `verbose = 2`, so the lint command prints the
    config ("Raw Config"); its 2 asserts cite the lines `nocolor: True`
    (`L2862`) and `verbose: 2` (`L2863`) of stdout. With `sqlfluff-rs` the
    case gets the layer in a copy of the config file (the new runner rule).
  - sqlfluff and `sqlfluff[rs]` pass both, and each agrees with its trace.
    sqruff fails both with `unsupported: sqlfluff CLI command '<command>'`
    (no sqruff translation): 2 new lines of `known_failures/sqruff.txt`, each
    with its reason. Each of the 4 asserts has a check that cites it.
- The other proof candidate of the `get_config` map,
  `test_cli_get_config_color_override`, maps (2 cases, `lint
  --ignore-local-config --color -` and `--nocolor`), but the case output
  does not show the `color` value of its asserts: with no dialect, each run
  stops at the dialect check with the same stderr, and click removes the
  ANSI codes of that message (not a terminal). T10 to T14 (the conversion of
  the CLI tests) decide its asserts. The other candidates of the command
  map: the 7 `test__cli__fix_error_handling_behavior` nodes map; each has
  the assert `len(sql) == len(fixed)` of 2 parameters of the test, which no
  case check can cite.
- Harness tests: `test_s7_tests_oracle.py` has a seventh test tree (5 nodes
  that map, 23 refused calls, and a stdout check of a command call) with
  each oracle tool, the oracle script on it (exit code 0, and exit code 1 for
  a changed input of each map, another config in the CLI run, and each
  refused call), and 24 mutations of the recorded traces and cases of the 2
  proof nodes. `test_s7_tests_runner.py` tests the layer in a copy of the
  `--config` file (4 files), 9 refused forms and files, 6 refused files with
  a path key, an output that names the copy (stdout and stderr), and 2 files
  with a path key of another tool (they get the layer). The tree node of T3
  `test_untraced_cli` now runs its command in a Linter string call: a
  command call of a node is now a traced call, and the node still checks
  the untraced `Command.main` and `get_config`. The recorded counts change.
  No test is skipped or deleted.
- The recorded results change only by the 2 proof nodes: the other nodes of
  `report.json` and `oracle.json`, and their traces, do not change (a
  compare of each node of the old and new files; the `parse_runs` count of
  the `sqlfluff-rs` trace grows by the Rust parses of the 2 new nodes).
- Speed: `scripts/verify --s7` (machine lock) gives `s7-run` 46.7 s and
  `s7-oracle` 24.3 s (8 checks pass); at T9 (PR #120) this file gives 50.7 s
  and 24.8 s at the T9 head and 52.8 s and 25.0 s on main. T20 adds 2 cases
  for each tool and 2 traced nodes for each oracle tool; the noise of this
  machine hides them. Each changed path is a path of the S7-tests track: no
  tool code, adapter, bench code, or benchmark input changes, so no
  benchmark changes. `sqll-harness bench compare` of 2 full-profile reports
  (dialect ansi, sqlfluff and sqruff; this machine, serial, machine lock;
  both runs at the first commit of PR #124, `779ef01`, with the same tools
  and bench code as main `5250233`): 20 compared, slower 0, faster 2
  (sqlfluff `fix/ansi/medium` and `lint/ansi/large`, the same code: noise),
  same 17, not valid in both 1 (sqruff `fix/ansi/large`: warmup timeout in
  both).

### Review of T20

The review of the full diff of PR #124 by the author on 2026-11-30, before
the independent review, for T20 (trace oracle and case runner, extension 5;
goal: the trace oracle maps and proves the CLI calls of the CLI nodes that do
not use `CliRunner.invoke`, and fails closed on each other call) of S7 (CLI
and config parity: the sqlfluff CLI, config, and Python rule tests as
black-box cases; sqll passes 100% of the converted cases; cases that need the
Jinja templater move to the Jinja templater stone). It found 2 gaps. Each has
a correction and harness tests that fail without the correction.

- Merge of main: the branch has main `c6f3707` (PR #121 of the track core
  (the track that does S3b and owns the shared core): the records of R1
  (first usable release: a released, installable sqll binary that the human
  owner can run on real SQL projects now, and a release process for each
  later version)). The merge had no conflict and changes no path of the
  track S7-tests.
- Gap 1 (case runner, `runner.layered_config`): sqlfluff reads the value of
  a config key that ends with `_path` or `_dir` as a path from the folder of
  its config file (`sqlfluff.core.config.file`, `_resolve_paths_in_config`).
  The runner gives `sqlfluff-rs` a copy of the `--config` file in another
  folder, so such a key gets another value there, and the record said that
  the layer changes no setting of the case. Data with the sqlfluff binary
  (4.4.0): a file `d/x.cfg` with `library_path = lib` in
  `[sqlfluff:templater:jinja]` and a folder `d/lib`; `lint --config d/x.cfg
  -vv -` prints `library_path: <folder>/d/lib`, and the same file as
  `e/x.cfg` prints `library_path: lib`. No converted case has such a file
  (the proof node gives `test/fixtures/config/toml/pyproject.toml`, which has
  no such key). Correction: a `--config` file with such a key in a sqlfluff
  section is an `error` (`RustConfigConflict`, with the keys in the message),
  also with an absolute path and in the Jinja context section; a key of
  another tool in the same file is not a path of sqlfluff. The runner also
  reads the INI copy again: it must be the file with only the 2 layer keys
  added (for example, a `[sqlfluff]` line that is the text of a value is not
  the section). A file that is not INI and a TOML file with a value at a
  table of `tool.sqlfluff.core` are an `error` with a message, not an
  exception of the run.
- Gap 2 (oracle, `get_config` map): the compare of each config of the CLI
  run with the config of the call used the Python `==` of the values of the
  joined keys. Thus True and 1 were the same value, and 2 configs whose keys
  with `:` give the same joined key were the same config. Correction: the
  compare is exact (the JSON text of the 2 configs with their keys in order).
  No recorded trace has such a difference.
- Harness tests: `test_s7_tests_runner.py` has 6 refused files with a path
  key (INI and TOML; a relative path, an absolute path, a list of paths, a
  key of the `[DEFAULT]` section, a key with capital letters, and the Jinja
  context section), 3 more refused files (not INI, a `[sqlfluff]` line that
  is the text of a value, and a value at `tool.sqlfluff`), and 2 files with
  a path key of another tool, which get the layer. `test_s7_tests_oracle.py`
  has 2 more mutations of the recorded trace of the `get_config` proof node
  (a value of another type, and another structure of the keys): exit code 1.
  Without the corrections, 9 of the runner tests and the 2 oracle tests
  fail. No test is skipped, weakened, or deleted.
- The recorded results do not change: `report.json`, `oracle.json`, and
  `summary.json` of a new run are the recorded files. The plan data does not
  change: the oracle of this head on the 2 traces of "Plan data (T20)" gives
  the same column and the same details for each of the 283 nodes (205, 53,
  3, 25 with each tool).
- Proof at the commit of the corrections, `efc980f` (this machine, machine
  lock): `scripts/verify --s7`: 8 of 8 checks pass, `s7-run` 49.7 s,
  `s7-oracle` 24.3 s (on the merge of main `8b2e46c`, before the
  corrections: 47.3 s and 25.4 s; the corrections add no case and no traced
  node, so the difference is noise). `scripts/verify --s6` (the suites of S6
  (templater parity: sqll passes 100% of the placeholder and Python
  format-string templater fixtures that do not need a Python runtime) use
  the same runner and oracle): 9 of 9 checks pass, `s6-run` 12.2 s,
  `s6-oracle` 5.3 s. `scripts/check-submodule`: exit code 0.
- Speed (G3: sqll is faster than sqlfluff on each benchmark, not slower
  than sqruff on any benchmark, and a change that makes a benchmark slower
  gives the reason): `sqll-harness bench compare` of the base report of
  PR #124 (`779ef01`) and a new full-profile report at `efc980f` (dialect ansi,
  sqlfluff and sqruff; this machine, serial, machine lock): 20 compared,
  slower 0, faster 2 (sqlfluff `fix/ansi/medium` and `lint/ansi/large`; the
  tools and the bench code are the same, thus noise of the base run), same
  17, failure 0, not valid in both 1 (sqruff `fix/ansi/large`: warmup
  timeout in both). The corrections change only the S7 case runner and the
  S7 oracle: no tool code, adapter, bench code, or benchmark input changes.

### Review of T20, round 2

The second review of the full diff of PR #124 by the author on 2026-11-30,
after the merge of main `c6f3707` and before the independent review, for T20
(trace oracle and case runner, extension 5; goal: the trace oracle maps and
proves the CLI calls of the CLI nodes that do not use `CliRunner.invoke`, and
fails closed on each other call) of S7 (CLI and config parity: the sqlfluff
CLI, config, and Python rule tests as black-box cases; sqll passes 100% of
the converted cases; cases that need the Jinja templater move to the Jinja
templater stone). It examined each new fail-closed check for a harness test
that gives exit code 1 (an acceptance rule of the task). It found 1 gap of
the case runner, 3 weak points of the `get_config` map, and checks with no
test. Each has a correction or a test.

- Gap (case runner): sqlfluff names its config file in some messages. Data
  with the sqlfluff binary (4.4.0): a file `d/x.cfg` with `hanging_indents =
  True` in `[sqlfluff:rules:L003]`; `lint --config d/x.cfg -` prints `Error
  loading config: Config file '<folder>/d/x.cfg' set an outdated config
  value rules:L003:hanging_indents.` (exit code 2), and the same file as
  `e/x.cfg` prints `<folder>/e/x.cfg`. With `sqlfluff-rs`, the runner gives a
  copy of the `--config` file in another folder, so the output named the
  copy: a check of the path of the file of the case failed for `sqlfluff-rs`
  only because of the copy (data with the 2 binaries through the runner, a
  case with that file and a stdout check of `Config file '{tmp}/x.cfg' set
  an outdated config value`: sqlfluff `pass`, `sqlfluff-rs` `fail`). Such a
  failure could become a false line of a known-failure list. Correction: a
  run whose stdout or stderr names the folder of the copy is an `error`
  (`RustConfigConflict`) with a message; the same case now gives sqlfluff
  `pass` and `sqlfluff-rs` `error`. No converted case has such an output
  (the proof node of the `get_config` map passes with `sqlfluff-rs`). A later
  task that needs such a case adds the map with its proof.
- Weak point 1 (`get_config` map, the 2 option tables): a `nocolor` value
  that is not a bool was looked up in the table of the flags. In Python, 1
  is a key of a table with the key True, so `nocolor=1` gave `--nocolor`
  (only the exact compare of the configs could then refuse the call), and a
  value with no hash (a list) stopped the oracle with a `TypeError`, not
  with a message. Correction: only a bool gives a flag; each other value is
  refused with the message of an argument that no option gives.
- Weak point 2 (oracle messages): a `get_config` call whose config the trace
  could not read had the message "the trace has no CLI run", which was
  false; and the message for another stdin of the CLI run did not give the
  stdin. Correction: each case has its own, true message.
- Weak point 3 (`trace-nodes`): the trace recorded the config of a
  `get_config` call of the CLI run of a proof only if the call was not in
  another scope of the trace. Each `get_config` call of the lint command is
  outside such a scope, so the recorded traces do not change. Correction:
  the trace records the config of each `get_config` call of that run, as the
  design record says.
- Tests for checks that had none: 11 nodes of the seventh test tree (a
  command call with no `args`, `args` that are a text, `complete_var`,
  `windows_expand_args=False`, another argument of `Command.main`, and a
  config file in a temporary folder with the sqlfluff root as the working
  folder; a `get_config` call with `ignore_local_config` None, a path
  object as the config path, `nocolor=1`, `verbose=0`, and a list of rules):
  each is refused with its message by the trace step and the oracle script
  (exit code 1), with each oracle tool. 4 mutations of the recorded trace of
  the `get_config` proof node (another stdin of the CLI run, a CLI run that
  did not run, a config that the trace could not read, and a flag value
  that is not a bool): exit code 1. 2 runner tests (an output that names the
  copy, on stdout and on stderr; the other tools pass the same case). The
  runner test of the layer now also checks that the copy is not in the
  folder of the case (the fake binary printed its arguments before; now it
  prints `where=outside`). On the oracle before the corrections, 4 of the
  mutation tests fail (2 by the new messages, 1 by the false message, and 1
  by the `TypeError`), and the 2 runner tests fail on the runner before the
  correction. No test is skipped, weakened, or deleted.
- The recorded results do not change: the traces of the 2 oracle tools,
  `report.json`, `oracle.json`, and `summary.json` of a new run are the
  recorded files (`cmp` of each file).
- The plan data does not change: a new trace of the 283 `cli` nodes of "Plan
  data (T20)" with the changed `trace-nodes` and oracle, with each tool
  (sqlfluff: 283 passed; `sqlfluff[rs]`: 277 passed, 6 failed), gives the
  same column and the same details for each node (205, 53, 3, 25 with each
  tool). The trace wrote the 4 ignored files of limit 9 of the design record
  in the submodule; they were removed, and `scripts/check-submodule` gave
  exit code 0.

- Proof at the commit of the corrections, `27d63a1` (this machine, machine
  lock, 2026-11-30): `scripts/verify --s7`: 8 of 8 checks pass, exit code 0,
  `s7-run` 53.1 s, `s7-oracle` 24.3 s. `sqll-harness s7 run` with the
  known-failure check: sqlfluff 107 of 107 nodes passed, `sqlfluff-rs` 106 of
  107 (the known failure `test__cli__command_directed`), sqruff 8 of 107;
  "The results are the known failures of results/S7-tests/known_failures."
  Trace oracle: 123 of 123 nodes agree with each tool, 254 asserts, 6
  not-reproduced records, exit code 0. `scripts/verify --s6` (the suites of
  S6 (templater parity: sqll passes 100% of the placeholder and Python
  format-string templater fixtures that do not need a Python runtime) use
  the same runner and oracle): 9 of 9 checks pass, `s6-run` 12.0 s,
  `s6-oracle` 5.2 s. `scripts/check-submodule`: exit code 0. The harness
  tests of the track and of the protocol documents (`-k "s7_tests or
  protocol or ownership or names or status"`), on the tree with the
  corrections of the oracle and of `trace-nodes` and their tests, before the
  correction of the runner: 878 passed. After the correction of the runner,
  `test_s7_tests_runner.py`: 66 passed (64 before, and its 2 new tests).
  After that, another track had the machine lock for a long benchmark run,
  so the run of all harness tests on the last tree is the proof of CI
  (PROCESS.md, "Tracks", rule 7).
- Speed of the S7 checks: 3 runs of `scripts/verify --s7` on this machine on
  the same day, with the same cases and traced nodes (the corrections add
  none): at the head before the corrections, `8945f3b`, `s7-run` 43.2 s and
  `s7-oracle` 25.5 s; with the corrections in the worktree, before the
  commit, 65.1 s and 29.7 s; at `27d63a1`, 53.1 s and 24.3 s. The runner
  change is one text search in the output of a `sqlfluff-rs` run with a copy
  of a `--config` file (1 case). Thus the differences are noise of this
  machine.
- Speed (G3: sqll is faster than sqlfluff on each benchmark, not slower
  than sqruff on any benchmark, and a change that makes a benchmark slower
  gives the reason): `sqll-harness bench compare` of the base report of
  PR #124 (`779ef01`) and a new full-profile report at `27d63a1` (dialect
  ansi, sqlfluff and sqruff; this machine, serial, machine lock; the
  worktree had one changed sentence of this file), exit code 0: 20 compared,
  slower 0, faster 3 (sqlfluff `fix/ansi/small`, `fix/ansi/medium`, and
  `lint/ansi/large`; the tools and the bench code are the same, thus noise
  of the base run), same 16, failure 0, not valid in both 1 (sqruff
  `fix/ansi/large`: warmup timeout in both). The corrections change only
  the S7 case runner, the S7 oracle, and `trace-nodes`: no tool code,
  adapter, bench code, or benchmark input changes.

### Review of T20, round 3

The third review of the full diff of PR #124 by the author on 2026-12-01, at
the head `c26c303` (the branch has the newest main, `c6f3707`) and before the
independent review, for T20 (trace oracle and case runner, extension 5; goal:
the trace oracle maps and proves the CLI calls of the CLI nodes that do not
use `CliRunner.invoke`, and fails closed on each other call) of S7 (CLI and
config parity: the sqlfluff CLI, config, and Python rule tests as black-box
cases; sqll passes 100% of the converted cases; cases that need the Jinja
templater move to the Jinja templater stone). It found no gap of the code
and 1 sentence of the design record that was not exact. Its commit changes
only this file and the design record.

- Correction (design record, "Trace oracle", command call): the record said
  that the trace marks "`args` that are not a list (the command then reads
  `sys.argv`)". The command reads `sys.argv` only with no `args`. Data
  (click 8.4.2 of the oracle, `Command.main`): `args = sys.argv[1:]` for
  None, else `args = list(args)`, so a text becomes a list of its
  characters. The trace marks the 2 inputs with 2 messages ("Command.main
  with no args: the command reads sys.argv" and "Command.main args of type
  str"), and the seventh test tree has a node for each
  (`test_command_no_args` and `test_command_args_text`). The record and the
  list of the fail-closed checks of this file now give the 2 inputs. The
  trace reads a list or a tuple of `args` (click makes a list of each).
- Fail-closed checks and their tests: the review compared each new error of
  the oracle (the command map, the `get_config` map, and the class check of
  a `python-internal` node), each input that the trace marks, and each new
  `RustConfigConflict` of the case runner with the harness tests. Each has a
  test that gives exit code 1 (the oracle) or the status `error` (the
  runner).
- `get_config` map, data of the proof node: the call
  `get_config("test/fixtures/config/toml/pyproject.toml", True, nocolor=None,
  verbose=None, require_dialect=False)` and the 2 `get_config` calls of the
  CLI run of the recorded trace each have the overrides
  `{"require_dialect": false}`, the same `extra_config_path`, and
  `ignore_local_config` True (sqlfluff removes each None from the
  overrides, and the lint command gives `require_dialect=False`).
- Proof at `c26c303` (this machine, machine lock, 2026-12-01):
  `scripts/verify --s7`: 8 of 8 checks pass, exit code 0, `s7-run` 45.9 s,
  `s7-oracle` 26.8 s. `sqll-harness s7 run` with the known-failure check:
  sqlfluff 107 of 107 nodes passed, `sqlfluff-rs` 106 of 107 (the known
  failure `test__cli__command_directed`), sqruff 8 of 107; "The results are
  the known failures of results/S7-tests/known_failures." Trace oracle: 123
  of 123 nodes agree with each tool, 254 asserts, 6 not-reproduced records,
  exit code 0. The 2 traces, `report.json`, `oracle.json`, and
  `summary.json` of the new run are the recorded files (`cmp` of each
  file). The harness tests of the track and of the protocol documents (`-k
  "s7_tests or protocol or ownership or names or status"`): 880 passed (285
  s; the 878 tests of round 2 and the 2 runner tests of its last
  correction). A new trace of the 283 nodes of "Plan data (T20)" with each
  tool (sqlfluff: 283 passed; `sqlfluff[rs]`: 277 passed, 6 failed) gives
  205, 53, 3, 25 with each tool, and the same column and details for each
  node with the 2 tools. The trace wrote the 4 ignored files of limit 9 of
  the design record in the submodule; they were removed, and
  `scripts/check-submodule` gave exit code 0.
- Speed (G3: sqll is faster than sqlfluff on each benchmark, not slower
  than sqruff on any benchmark, and a change that makes a benchmark slower
  gives the reason): `sqll-harness bench compare` of the base report of
  PR #124 (`779ef01`, 2026-11-30) and a new full-profile report at `c26c303`
  (dialect ansi, sqlfluff and sqruff; this machine, serial, machine lock,
  clean worktree), exit code 0: 20 compared, slower 0, faster 2 (sqlfluff
  `fix/ansi/medium` and `lint/ansi/large`; the tools and the bench code are
  the same, thus noise of the base run), same 17, failure 0, not valid in
  both 1 (sqruff `fix/ansi/large`: warmup timeout in both). The compare
  gives the warning "the machine of BASE and NEW differ": the machine
  started again between the 2 runs with another kernel build
  (`6.18.44-fc-v880`, then `6.18.44-fc-v1045`; the same CPU model and CPU
  count). No tool code, adapter, bench code, or benchmark input changes.

### Plan data (T20)

The plan data of T21 (trace oracle and case runner, extension 6; goal: the
trace oracle maps and proves the other calls of the CLI nodes, and fails
closed on each other call) and of T10 to T14 (convert the CLI tests, parts 1
to 5; goal of T14: each of the 295 `cli` nodes is a black-box case or is
excluded with a class). A trace with the oracle of T20 (`trace-nodes`, then
`oracle.map_call` on each traced call), on 2026-11-30, of the 283 `cli`
nodes that are not converted after T20, with sqlfluff and with
`sqlfluff[rs]`, in one run for each tool (with no `NO_COLOR` in the
environment). The columns are those of "Plan data (T17)". The 2 traces give
the same column for each node. With sqlfluff, each of the 283 nodes passed;
with `sqlfluff[rs]`, 277 passed and 6 failed (the same 6 nodes as in "Plan
data of T20 (T9)": 5 of the column "each call maps" and 1 refused node).

| Group | Tool | Nodes | Each call maps | No traced call | Untraced | Refused |
|---|---|---|---|---|---|---|
| `cli` | sqlfluff | 283 | 205 | 53 | 3 | 25 |
| `cli` | sqlfluff-rs | 283 | 205 | 53 | 3 | 25 |

- Each call maps (205): the 197 nodes of "Plan data of T20 (T9)" and 8
  nodes that map now: the 7 `test__cli__fix_error_handling_behavior` nodes
  (command calls) and `test_cli_get_config_color_override` (2 `get_config`
  calls).
- No traced call (53): 50 nodes with no call, and the 3 nodes with an
  untraced Linter render and parse (`python-internal` candidates). The 2
  `get_config` nodes are not in this column now.
- Refused (25), for T21 and T10 to T14:
  - 13 `test__cli__command_lint_nocolor` nodes: command calls in a node that
    patches `sys.stdout.isatty` and `click.utils.should_strip_ansi` with
    `unittest.mock` (8 of them also set `NO_COLOR`; each also gives a path
    in the sqlfluff root and an output file in a temporary folder). The
    checks of the node need a terminal; candidates for the class
    `environment` (T14).
  - 8 `test__cli__command_lint_serialize_multiple_files[outfile-*]` nodes:
    paths in the sqlfluff root and a temporary folder in one call (T21).
  - 2 nodes that start a new Python process
    (`test__cli__command_lint_parse[command20]` and
    `test__cli__lint_quiet_preserves_rule_diagnostics[extra_args2-...]`).
  - 1 config file in a temporary folder whose run in the folder gives other
    outputs (`test__cli__command_invalid_pyproject_toml_user_error`).
  - 1 input file that is not UTF-8 (`test_encoding[utf-32-utf-32]`).
- The trace wrote the 4 ignored files of limit 9 of the design record in the
  submodule (with each tool); they were removed before the next run, and
  `scripts/check-submodule` gave exit code 0.

## Trace oracle, extension 6 (T21)

T21 (trace oracle and case runner, extension 6; goal: the trace oracle maps
and proves the other calls of the CLI nodes, and fails closed on each other
call) of S7 (CLI and config parity: the sqlfluff CLI, config, and Python rule
tests as black-box cases; sqll passes 100% of the converted cases; cases that
need the Jinja templater move to the Jinja templater stone). The design
record gives each map and its limits ("Case format", "Case runner", "Trace
oracle", "Limits of the oracle").

- Data before T21: "Plan data (T20)": 12 refused `cli` nodes that are not
  `test__cli__command_lint_nocolor` nodes, with 4 call types: (a) 8
  `test__cli__command_lint_serialize_multiple_files[outfile-*]` nodes (paths
  in the sqlfluff root and an output file in a temporary folder in one CLI
  call), (b) 2 nodes that start new Python processes, (c) 1 node with a
  config file in a temporary folder whose run in the folder gives other
  outputs, and (d) 1 node with an input file that is not UTF-8 text.
- Result: each of the 4 call types has a map with a proof by the trace. Each
  of the 12 nodes maps with sqlfluff and with `sqlfluff[rs]` (table below).
  No call type stays refused, so no node of the 12 gets an exclusion class.
- New maps:
  - (a) and (c), call in the sqlfluff root with a temporary folder: before
    T21, the case of a call with a temporary folder was always a case in the
    folder (`cwd: tmp`), and the oracle refused the call if that case was not
    the call. Now such a call is a case in the sqlfluff root with the folder:
    `cwd: sqlfluff` with the new key `tmp_folder: true`. The folder is
    `{tmp}` in argv, stdout, and stderr; `files` are the files of the folder
    before the call; the `files` check reads the folder after the call. The
    case has the working folder, the argv, and the files of the call, so the
    map needs no model. The oracle chooses the form from the trace: a `cwd:
    tmp` case if no other argument is a path in the root and (with a config
    or ignore file in the folder) the run of the call in the folder gives
    each output of the call (the map of T18); else a case in the root. A
    `cwd: tmp` case of a call that needs the root is an error with the same
    message as before T21. The map is also for a command call
    (`Command.main`). A call with a worker pool and a config or ignore file
    in the folder is always a case in the root: the sqlfluff runner gives the
    result of each file when its worker ends, so the order of the files in
    the output can change between 2 runs, and the run in the folder is no
    proof. Data (2026-12-02): `lint --processes 2 {tmp}/a.sql {tmp}/b.sql`
    with a `.sqlfluff` file in the folder, 12 traces with sqlfluff: in 3 of
    them, the call and its run in the folder gave the 2 files in another
    order. No node of the 12 has this pattern (the 2 nodes of (b) have no
    temporary folder).
  - (a), the `files` check with a text matcher: the output files of the 8
    nodes have the time of each step (`json`, `yaml`) or the description of
    each violation, and the description of CP01 is not the same with
    `use_rust_rules`. The source test reads only the number of records,
    paths, or lines. Thus a check of a new or changed file can be a text
    matcher on its content (the matchers of `stdout`), not only the content.
    A `startswith` or `contains` matcher is weaker than an assert that
    counts records, values, or lines; the structural matchers `parsed` and
    `lines` (independent review, round 1, finding B1) give such an assert.
  - (c): for `test__cli__command_invalid_pyproject_toml_user_error`, the call
    in the root gives `User Error: Failed to parse TOML config file
    {tmp}/pyproject.toml: ...` on stderr and an empty stdout; the run in the
    folder gives `Error loading config: Failed to parse TOML config file ...`
    on stdout and an empty stderr (exit code 2 for each). The asserts of the
    test read stderr, so the case must run in the root.
  - (d), a file that is not UTF-8 text: the trace, the case format, and the
    runner give the bytes of the file as `{base64: <text>}`, for the files of
    a case and for the content of a `files` check. Each content has one form
    (bytes that are UTF-8 text are a text). For
    `test_encoding[utf-32-utf-32]`, the trace gives 3 `cwd: tmp` cases (`lint
    --dialect=ansi --rules LT01 {tmp}/testing.sql`, the fix, and the lint
    again): the file has 548 bytes before the fix and 536 bytes after it, and
    each has the UTF-32 mark `ff fe 00 00`.
  - (b), the worker processes of a CLI call: the 2 nodes give `-p 2` or
    `--processes 2` to `lint`. The sqlfluff runner then makes a pool of 2
    worker processes with the start method `spawn`: these are the "new
    Python processes" of the plan data (and the resource tracker of
    multiprocessing, which the first pool of a Python process starts). They
    are a part of the CLI call, as in a run of the binary. The trace now
    records each new Python process that starts in a CLI call
    (`CliRunner.invoke`) with its kind, and the size of each pool that the
    sqlfluff runner makes in the call. The oracle maps the call to its CLI
    case only if each process is a pool worker or the resource tracker and
    the call has no more workers than its pools have.
  - (b), the Rust settings of a worker: `--rust` gives the Rust parser and
    rules to each FluffConfig of the pytest process (`force_rust`). A worker
    is a new Python process, so before T21 it did not have them. Data
    (2026-12-02) for `lint --quiet --disable-progress-bar --processes 2
    test/fixtures/linter/indentation_error_simple.sql
    test/fixtures/cli/fail_many.sql`: the `sqlfluff-rs` binary with its
    config layer prints `CP01 | Keywords must be consistent.` (the
    description of the Rust rules, with and without `--processes 2`); the
    `--rust` trace before T21 printed `CP01 | Keywords must be consistently
    upper case.` (the Python rules); the `--rust` trace of T21 prints
    `Keywords must be consistent.`. Now the trace gives each worker the Rust
    settings before the worker runs, the worker writes each parse run to the
    process log (they count in the parse runs of the trace: no run of the
    Python parser), and the oracle checks that each worker of a `--rust`
    trace has the Rust settings and that no worker of a sqlfluff trace has
    them.
- The 12 nodes (a fresh trace with each tool, 2026-12-02; "maps" is the
  column "each call maps" of the plan data, for sqlfluff and for
  `sqlfluff[rs]`):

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

  The tasks of the column "Next": T10 (convert the CLI tests, part 1; goal:
  the CLI nodes of commands, arguments, and exit codes are black-box cases),
  T11 (convert the CLI tests, part 2; goal: the CLI nodes of output formats
  are black-box cases), T13 (convert the CLI tests, part 4; goal: the CLI
  nodes of fix and format are black-box cases), and T14 (convert the CLI
  tests, part 5; goal: each of the 295 `cli` nodes is a black-box case or is
  excluded with a class). With sqlfluff, each of the 12 nodes passes in the
  trace. With `sqlfluff[rs]`, 11 pass and `outfile-human` fails: the CP01
  description of `use_rust_rules` is shorter, so the output file has 24
  lines, not 25 (it will be a known failure of sqlfluff-rs, with a check
  that gives that outcome). The input `fail_many.sql` of the node of T14 has
  Jinja tags: its conversion task decides `needs_jinja`. The output of that
  node has the 2 files in the order in which the workers end: its checks
  must not need the order. The resource tracker is in the record of the
  first call with a pool of a trace run only (it is a process of the pytest
  process).
- Data of the 12 maps through the binaries (2026-12-02, not recorded cases):
  the inputs of each map of the sqlfluff trace as cases, with a check of the
  exit code of the trace, of the 2 SQL paths in each new text file (a text
  matcher), of the bytes of the UTF-32 file after the fix, and of the stderr
  and stdout texts that the asserts of the nodes of (b) and (c) read:
  sqlfluff passes 12 of 12 nodes, `sqlfluff-rs` 12 of 12, and sqruff 0 of 12
  (`unsupported: sqlfluff CLI command '<command>'`: no sqruff translation).
  These checks do not read the number of lines of the `human` file.
- Fail-closed checks (exit code 1 with a message):
  - The loader: `tmp_folder` that is not a bool, with `cwd: tmp`, or with no
    `{tmp}` in argv; `files`, a `files` check, or `{tmp}` with no temporary
    folder; a file content that is not a text or `{base64: <text>}`; a
    `base64` value that is not base64 text, that is UTF-8 text, or that is
    not the standard text of its bytes; a text matcher of a file with no
    matcher or with an unknown key.
  - The oracle: a `cwd: tmp` case of a call in the root that such a case
    cannot give (the message gives the reason: paths in the root, other
    outputs of the run in the folder, or a worker pool with a config file in
    the folder); a case in the root with no
    `tmp_folder` for a call with a temporary folder; a CLI call with a
    Python process that is not a pool worker or the resource tracker, with
    more workers than its pools have (also a pool of the node in the call),
    with pool sizes that are not counts, or with 2 resource trackers; a new
    Python process of a command call or outside each CLI call, a program,
    and a fork (as before T21); a worker whose Rust settings are not those
    of the tool of the trace, or that had an error of them; a text matcher
    on a file that is not UTF-8 text (a failed check).
  - The runner: for `sqlfluff-rs`, a layer key in a file that is not UTF-8
    text (UTF-16 and UTF-32 have a zero byte between the letters of a key;
    the check now also reads such a file without its zero bytes) and in the
    folder of a case in the root are an `error`. The runner now compares the
    bytes of each file of the folder; before, it read each file as text and
    replaced the bytes that are not UTF-8.
- Proof nodes (2):
  - `commands_test.py::test__cli__command_lint_serialize_multiple_files[outfile-github-annotation]`
    (the map of a call in the root with a folder, and a matcher of the
    content of a file; case `lint`: `lint
    test/fixtures/linter/indentation_errors.sql
    test/fixtures/linter/multiple_sql_errors.sql --format github-annotation
    --disable-progress-bar --write-output {tmp}/outfile.json`, `tmp_folder:
    true`; exit code 1, and `outfile.json` is JSON whose records name 2
    different files: the structural matcher `parsed` with `path:
    "[*].file"`, `distinct: true`, and `length: 2`, added in "Independent
    review of T21, round 1"; it replaces a `startswith` and a `contains`
    matcher). The format has no time in its output, so the recorded trace
    is the same in each run. Its 13 asserts:
    `L2209:ret_code` (the exit code) and `L2257` (the set of the `file`
    values has 2 paths) have citing checks; the other 11 are in the branches
    of the 7 other formats, which do not run for this parameter: 11 rows of
    `docs/decisions/s7-tests-not-reproduced.md`, each with its reason.
  - `commands_test.py::test__cli__command_lint_parse[command20]` (the map of
    the worker processes; case `processes`: `lint -n --ignore linting -p 2
    test/fixtures/linter/operator_errors.sql
    test/fixtures/linter/comma_errors.sql`; exit code 0). Its 1 assert,
    `L642:ret_code`, has a citing check. The recorded traces have the pool
    of 2 workers, the 2 workers, and the resource tracker; in the
    `sqlfluff[rs]` trace each worker has the Rust settings.
  - sqlfluff and `sqlfluff[rs]` pass both through `sqll-harness s7 run`, and
    each agrees with its trace with each tool. sqruff fails both with
    `unsupported: sqlfluff CLI command 'lint'` (no sqruff translation): 2 new
    lines of `known_failures/sqruff.txt`, each with its reason. The
    known-failure check gives exit code 0.
- Harness tests: `test_s7_tests_oracle.py` has an eighth test tree with each
  oracle tool (7 nodes that map: the 4 call types, the format `none`, a
  command call in the root with a folder, and a call with a pool and a
  config file in the folder; 3 refused calls: a Python process
  in a CLI call that is not a pool worker, a pool of the node in a CLI call,
  and the worker processes of a command call), the oracle script on it with
  each oracle tool (exit code 0, and exit code 1 for 13 changed inputs of the
  maps, for 10 changed process records, and for each refused call; each
  changed process record gives 1 error, that of the node with the pool), 8
  changes of the cases and 10 changes of the recorded traces of the 2 proof
  nodes (exit code 1), and 2 changes of the Rust settings of a worker in the
  recorded `sqlfluff[rs]` trace. A test of `process_kind` of
  `trace/s7trace.py` gives the kind of 16 command lines: only a child process
  of multiprocessing with the start method `spawn` is a worker, and only the
  resource tracker is a tracker. `test_s7_tests_cases.py` has 14 refused case
  files and a case in
  the root with a folder, bytes, and a text matcher (it loads; 3 changes of
  it are refused). `test_s7_tests_runner.py` has 7 new tests (a case in the
  root with a folder, the bytes of a file, a text matcher and bytes in the
  files check, and 3 inputs with a layer key). Without the new check of the
  layer keys, the 2 tests with a UTF-16 and a UTF-32 file fail (`pass`, not
  `error`).
- Changed tests (no test is skipped, weakened, or deleted): the recorded
  counts change. `test_tmp_mark_needs_a_tmp_case` has the new message of the
  loader (`{tmp} needs cwd: tmp or tmp_folder: true`) and also loads the
  case with `tmp_folder: true`. The 3 tree nodes of T18 (convert the rule
  tests, part 3, the Jinja rule nodes; goal: each rule node that needs the
  Jinja templater is a black-box case marked for the Jinja templater stone)
  and of T20 (trace oracle and case runner, extension 5; goal: the trace
  oracle maps and proves the CLI calls of the CLI nodes that do not use
  `CliRunner.invoke`, and fails closed on each other call) for a call in the
  root with a temporary folder (`test_tmp_config_root_other_outputs`,
  `test_command_root_and_tmp`, `test_command_root_config`) keep their error
  message, now for a `cwd: tmp` case (before: for each case), and the tests
  also check that each call maps to a case in the root with the folder.
- The recorded results change only by the 2 proof nodes. A compare of each
  node of the old and new files: `report.json` 123 and 125 nodes (2 added, 0
  removed, 0 changed) and 237 excluded nodes (0 changed); `oracle.json`, for
  each tool, 123 and 125 nodes (2 added, 0 changed) and 143 `python-internal`
  nodes (0 changed); each trace 266 and 268 nodes (2 added, 0 changed). The
  `parse_runs` count of the `sqlfluff[rs]` trace grows from 224 to 228 Rust
  parses: the 2 files of each new node (for `command20`, in the workers).
- `scripts/check-submodule` gives exit code 0 after each run. No fixture of
  the pinned sqlfluff version changes.

### Review of T21

The review of the full diff of PR #128 by the author on 2026-12-08, before
the independent review, for T21 (trace oracle and case runner, extension 6;
goal: the trace oracle maps and proves the other calls of the CLI nodes, and
fails closed on each other call) of S7 (CLI and config parity: the sqlfluff
CLI, config, and Python rule tests as black-box cases; sqll passes 100% of
the converted cases; cases that need the Jinja templater move to the Jinja
templater stone). The branch has the newest main, `dc360b7` (merge commit
`e17114a`; the merge had no conflict and changes no path of the track
S7-tests). The review found no gap of the code and 1 false number of this
file.

- Correction (this file): the number of the pull request. The first commit
  of the task (`d7694e2`, 2026-12-02) gave PR #127 before the pull request
  was open. PR #127 is a pull request of the track release (the track that
  does R1 (first usable release: a released, installable sqll binary that
  the human owner can run on real SQL projects now, and a release process
  for each later version)). The pull request of this task is PR #128.
- The review compared each new map and each new fail-closed check of
  `trace-nodes`, `trace/s7trace.py`, `oracle.py`, `caseformat.py`, and
  `runner.py` with the harness tests. Each has a test that gives exit code 1
  (the oracle), a refused case file (the loader), or the status `error` (the
  runner). The review also examined these items:
  - Process records: a CLI call is never an inner call of another traced
    call (`trace-nodes` records an inner call only for a Linter call in a
    test helper call and for a Linter string call in a simple-API call).
    Thus `oracle._cli` checks the process records of each recorded CLI call.
    A worker pool in another traced call (a command call or a Linter call)
    has no call id: its workers are processes of the node, which is an
    error.
  - Form of the case: `cwd_paths` are the arguments that are not in the
    temporary folder, do not start with `-`, and are paths that exist from
    the working folder. An existing path gives a case in the root, which is
    the call as it ran. An argument that the trace does not see as a path
    gives a case in the folder, as before this task; the run of sqlfluff
    through `sqll-harness s7 run` then fails if the case is not the call.
  - The same process records in each run: 6 traces of the proof node
    `test__cli__command_lint_parse[command20]` with each tool gave, in each
    trace, the pool of 2 workers, 2 worker records (with the Rust settings
    only with `sqlfluff[rs]`), 1 resource tracker, and no process of the
    node; with `sqlfluff[rs]`, 2 runs of the Rust parser and 0 of the Python
    parser.
  - The 12 nodes: a new trace with each tool gives the table of "Trace
    oracle, extension 6 (T21)" again: each call of each node maps, with the
    same form of the case (8 and 1 in the root with the folder, 2 in the
    root with 1 pool of 2 workers, 3 cases in the folder for
    `test_encoding[utf-32-utf-32]`). sqlfluff: 12 passed. `sqlfluff[rs]`: 11
    passed, and `outfile-human` failed. The inputs of each map of the
    sqlfluff trace through the binaries, with the checks of "Data of the 12
    maps through the binaries": sqlfluff 12 of 12 nodes pass, `sqlfluff-rs`
    12 of 12, sqruff 0 of 12 (`unsupported`).
- Proof at the merge commit `e17114a` (this machine, machine lock,
  2026-12-08): `scripts/verify --s7`: 8 of 8 checks pass, exit code 0.
  `sqll-harness s7 run` with the known-failure check: sqlfluff 109 of 109
  nodes passed, `sqlfluff-rs` 108 of 109 (the known failure
  `test__cli__command_directed`), sqruff 8 of 109; "The results are the
  known failures of results/S7-tests/known_failures." Trace oracle: 125 of
  125 nodes agree with each tool (sqlfluff: 125 pass; `sqlfluff[rs]`: 124
  pass, 1 fail), 268 asserts, 17 not-reproduced records, 143
  `python-internal` nodes, exit code 0. The 2 traces, `report.json`,
  `oracle.json`, and `summary.json` of the new run are the recorded files
  (`cmp` of each of the 5 files). `scripts/verify --s7` on main `dc360b7`
  gives the 5 recorded files of main, and a compare of each node of these
  files of the 2 runs gives the result of "Trace oracle, extension 6 (T21)"
  again: `report.json` 123 and 125 nodes (2 added, 0 removed, 0 changed) and
  237 excluded nodes (0 changed); `oracle.json`, for each tool, 123 and 125
  nodes (2 added, 0 changed) and 143 `python-internal` nodes (0 changed);
  each trace 266 and 268 nodes (2 added, 0 changed); the Rust parse runs 224
  and 228. `scripts/verify --s6` (the suites of S6 (templater parity: sqll
  passes 100% of the placeholder and Python format-string templater fixtures
  that do not need a Python runtime) use the same runner and oracle): 9 of 9
  checks pass, `s6-run` 11.2 s, `s6-oracle` 4.8 s. `scripts/check-submodule`:
  exit code 0 after each run.
- Proof at `5aa100e` (the commit of the correction; it changes only this
  file): the harness tests of the track and of the protocol documents (`-k
  "s7_tests or protocol or ownership or names or status"`): 922 passed, 3212
  deselected in 267 s. The new trace of "Plan data (T21)" (see there).
- Speed of the S7 checks: `scripts/verify --s7` on this machine on
  2026-12-08 (machine lock), 4 runs on main `dc360b7` and 4 runs on the
  branch, in 2 rounds. Round 1 (2 runs on main, then 2 runs at `e17114a`):
  main `s7-run` 62.6 s and 48.3 s, `s7-oracle` 27.2 s and 25.0 s; branch
  `s7-run` 59.3 s and 68.8 s, `s7-oracle` 38.1 s and 29.7 s. Round 2 (main,
  `5aa100e`, main, `5aa100e`, in this order): main `s7-run` 38.8 s and 57.7
  s, `s7-oracle` 20.1 s and 24.5 s; branch `s7-run` 50.5 s and 53.8 s,
  `s7-oracle` 23.7 s and 22.2 s. The times of this machine change much
  between 2 runs of the same commit (main: `s7-run` 38.8 s to 62.6 s,
  `s7-oracle` 20.1 s to 27.2 s). This task adds 2 cases for each of the 3
  tools and 2 traced nodes for each of the 2 oracle tools. Data: a trace of
  the 2 new nodes only takes 1.2 s to 1.7 s with each tool, and a trace of 1
  other node (`test__cli__command_version`) 0.6 s to 0.8 s (the start of
  pytest and sqlfluff is in each number). Thus the cost of this task is
  approximately 1 s for each oracle tool, which is less than the noise of
  this machine. At T20 (trace oracle and case runner, extension 5; goal: the
  trace oracle maps and proves the CLI calls of the CLI nodes that do not
  use `CliRunner.invoke`, and fails closed on each other call), PR #124,
  this file gives `s7-run` 45.9 s and `s7-oracle` 26.8 s.
- Speed (G3: sqll is faster than sqlfluff on each benchmark, not slower
  than sqruff on any benchmark, and a change that makes a benchmark slower
  gives the reason): `sqll-harness bench compare` of 2 full-profile reports
  of 2026-12-08 (dialect ansi; sqlfluff, sqll, and sqruff; this machine,
  serial, machine lock, clean worktrees, the same kernel; BASE main
  `dc360b7`, NEW `e17114a`), exit code 0, no warning: 30 compared, slower 0,
  faster 1 (sqruff `fix/ansi/medium`; the tools and the bench code are the
  same, thus noise), same 22, failure 0, not valid in both 7 (the 6 lint and
  fix benchmarks of sqll: `unsupported`, sqll does not have 76 of the 79
  rules of the settings; sqruff `fix/ansi/large`: warmup timeout in both).
  On the 4 benchmarks that are valid for the 3 tools in NEW (start and
  parse), sqll is faster than sqlfluff and faster than sqruff on each (wall
  time ratio sqll / sqruff 0.660). This task changes only the case runner
  and the trace oracle of the track, the trace scripts, their tests, and the
  records: no tool code, adapter, bench code, or benchmark input changes.

### Review of T21, round 2

A second review of PR #128 by the author on 2026-12-08, at `f1d6fc7` (the
branch with main `dc360b7`), before the independent review, for T21 (trace
oracle and case runner, extension 6; goal: the trace oracle maps and proves
the other calls of the CLI nodes, and fails closed on each other call) of S7
(CLI and config parity: the sqlfluff CLI, config, and Python rule tests as
black-box cases; sqll passes 100% of the converted cases; cases that need the
Jinja templater move to the Jinja templater stone). The review read the full
diff again and changed the code of T21 to see if a test fails. It found 2
gaps of the tests and no gap of the code. This round changes only
`test_s7_tests_oracle.py`, this file, and the design record: no map, no case,
and no recorded result changes.

- Changed code (mutation checks, machine lock): 18 changes of the code of
  T21, one at a time, with the tests of `test_s7_tests_oracle.py`,
  `test_s7_tests_runner.py`, and `test_s7_tests_cases.py`. `oracle.py` (7):
  more workers than the pools have is no error; no check of the Rust
  settings of a worker; a call with paths in the root is a case in the
  folder; a process of another kind is no error; the run in the folder is a
  proof for a call with a pool and a config file; a `cwd: tmp` case of a
  call in the root is no error; `tmp_folder` is not an input of the case.
  `runner.py` (4): a text matcher passes on bytes; the runner does not read
  the folder of a case in the root; no check of the layer keys without the
  zero bytes; no `{tmp}` in the outputs of a case in the root.
  `trace/s7trace.py` (3): each multiprocessing command line is a worker;
  each other process is a worker; a worker gets no Rust settings.
  `trace-nodes` (2): the trace records no pool; the trace records a pool of
  99. `caseformat.py` (2): `base64` bytes that are UTF-8 text load;
  `tmp_folder` needs no `{tmp}` in argv. Result: a test failed for 17 of
  the 18 changes. No test failed for 1 change: `process_kind` gave the kind
  `worker` to the code of a multiprocessing child with no
  `--multiprocessing-fork` argument (multiprocessing always gives that
  argument, so no trace changes).
- Gap 1 (the change with no failed test): the new test
  `test_the_kind_of_a_new_python_process` gives the kind of 16 command lines
  (2 workers, 2 resource trackers, and 12 others, for example the code of a
  multiprocessing child with no `--multiprocessing-fork`, that argument with
  other code, and the code as an argument of a script). With it, a test
  fails for each of the 18 changes.
- Gap 2: `test_the_oracle_script_on_the_maps_of_t21` ran the oracle script on
  the eighth test tree only with sqlfluff (the trace step test ran with each
  tool). Now it runs with each oracle tool: exit code 0 on the tree, and
  exit code 1 for the 13 changed inputs, the 10 changed process records, and
  the 3 refused calls, with sqlfluff and with `sqlfluff[rs]`. The test also
  checks that each changed process record gives 1 error, and that the error
  is of the node with the pool.
- Proof at `6048026` (the commit of the 2 test changes; this machine,
  machine lock, 2026-12-08, a clean worktree): `scripts/verify --s7`: 8 of 8
  checks pass, exit code 0 (`s7-run` 46.5 s, `s7-oracle` 20.3 s; a run at
  `f1d6fc7` before the test changes: 54.4 s and 24.0 s). `sqll-harness s7
  run` with the known-failure check: sqlfluff 109 of 109 nodes passed,
  `sqlfluff-rs` 108 of 109 (the known failure
  `test__cli__command_directed`), sqruff 8 of 109; "The results are the
  known failures of results/S7-tests/known_failures." Trace oracle: 125 of
  125 nodes agree with each tool (sqlfluff: 125 pass; `sqlfluff[rs]`: 124
  pass, 1 fail), 268 asserts, 17 not-reproduced records, 143
  `python-internal` nodes, exit code 0. `report.json`, `oracle.json`,
  `summary.json`, and the 2 traces of the run are the recorded files (`cmp`
  of each of the 5 files). A new compare of each node of the recorded files
  of main `dc360b7` and of the branch gives the result of "Trace oracle,
  extension 6 (T21)" again: 2 added nodes (the 2 proof nodes), 0 removed, and
  0 changed in `report.json`, in `oracle.json` with each tool, and in each
  trace; 0 changed excluded and `python-internal` nodes. The harness tests of
  the track and of the protocol documents (`-k "s7_tests or protocol or
  ownership or names or status"`), with the 2 test changes: 924 passed, 3212
  deselected in 353 s (2 more than at `5aa100e`: the new test, and the oracle
  script test with `sqlfluff[rs]`). `scripts/check-submodule`: exit code 0
  after each run.
- A third trace of the 281 `cli` nodes that are not converted (see "Plan
  data (T21)"), with a new script: the same counts, and each of the 10 nodes
  of T21 that are not converted maps with each tool, with the form of the
  case of the table of "Trace oracle, extension 6 (T21)".

### Independent review of T21, round 1

The fixes of the independent review of PR #128 ("Review round 1", 2026-12-08,
at `5ed6ad3`) for T21 (trace oracle and case runner, extension 6; goal: the
trace oracle maps and proves the other calls of the CLI nodes, and fails
closed on each other call) of S7 (CLI and config parity: the sqlfluff CLI,
config, and Python rule tests as black-box cases; sqll passes 100% of the
converted cases; cases that need the Jinja templater move to the Jinja
templater stone).

- B1 (blocking, G4: the tests keep their strength): the check of the output
  file of the proof node
  `test__cli__command_lint_serialize_multiple_files[outfile-github-annotation]`
  was a `startswith` and a `contains` matcher, which is weaker than assert
  L2257 (`len({r["file"] for r in json.loads(payload)}) == 2`). Fix (option
  1 of the finding): the case format, the runner, and the oracle have the
  structural matchers `parsed` (`format` json or yaml, `path`, `distinct`,
  `length`) and `lines` (see "Case format" of the design record). Each step
  of `parsed` is the Python operation, so the check fails where the Python
  statements of the source test raise. The case now has `parsed: {format:
  json, path: "[*].file", distinct: true, length: 2}`, and L2257 cites only
  it. The oracle uses the same `match_text` as the runner, so it needs no
  other change. Tests: 10 pass and 10 fail inputs of `parsed`, the `lines`
  matcher, `value_path`, 16 refused case files, and
  `test_output_file_mutation_of_the_serialize_node_makes_the_oracle_fail` (4
  changes of the traced output file with each oracle tool: a third file, a
  text that is not JSON, one file, and a record with no `file`). Proof on the
  recorded traces of the 2 oracle tools: with the old matchers, the third
  file, the text that is not JSON, and the record with no `file` gave no
  error; with `parsed`, each of the 4 changes gives "check 2: the checks on
  the traced outputs give fail, pytest gives passed", and the traces with no
  change give pass with no error. For the 7 other `outfile-*` nodes of T11
  (convert the CLI tests, part 2; goal: the CLI nodes of output formats are
  black-box cases), `parsed` and `lines` give only some asserts (made exact
  for the review finding N2 of round 2, see "Independent review of T21,
  round 2").
- N1: a `tmp_folder` case with `files` runs in the sqlfluff root with paths
  in its folder, so sqlfluff reads the config files of each folder from `/`
  to the path. The runner now fails closed (status error, `OuterConfig`) if
  a folder above its temporary folder has a config or ignore file
  (`.sqlfluff`, `setup.cfg`, `tox.ini`, `pep8.ini`, `pyproject.toml`,
  `.sqlfluffignore`). Correction of 2026-12-19: the check is for each
  `tmp_folder` case, because a case with no `files` that gives its folder
  as a path to lint also reads these folders (design record, "Case
  runner"). A `cwd: tmp` case does not read them. Test:
  `test_a_config_file_above_the_temporary_folder_is_an_error` (each of the 6
  names in 2 folders above the folder).
- N2: "Plan data (T21)" now says that the columns "No traced call" and
  "Untraced" overlap.
- Proof (this machine, machine lock, 2026-12-08, the worktree with the fixes
  before the commit): `scripts/verify --s7`: 8 of 8 checks pass, exit code 0
  (`s7-run` 49.2 s, `s7-oracle` 33.9 s). `report.json`, `summary.json`,
  `oracle.json`, and the 2 traces of the run are the recorded files (`cmp`
  of each of the 5 files): no recorded result changes. The harness tests of
  the track and of the protocol documents (`-k "s7_tests or protocol or
  ownership or names or status"`): 972 passed, 3212 deselected in 306 s (48
  more than at `6048026`: the new tests). `scripts/check-submodule`: exit
  code 0. No tool code, adapter, bench code, or benchmark input changes.

### Independent review of T21, round 2

The fixes of the independent review of PR #128 ("Review round 2", 2026-12-09,
at `7ee8377`) for T21 (trace oracle and case runner, extension 6; goal: the
trace oracle maps and proves the other calls of the CLI nodes, and fails
closed on each other call) of S7 (CLI and config parity: the sqlfluff CLI,
config, and Python rule tests as black-box cases; sqll passes 100% of the
converted cases; cases that need the Jinja templater move to the Jinja
templater stone).

- B1 (blocking): the merge commit `ae24ab8` adds main `8fb714c` (PR #127 of
  R1 (first usable release: a released, installable sqll binary that the
  human owner can run on real SQL projects now, and a release process for
  each later version), T3). The merge had no conflict and changes no path
  of the track S7-tests.
- B2 (blocking): the PR body is new and gives the state of the head.
- B3 (blocking): `pep8.ini` was not in `CONFIG_FILES` of `oracle.py` and of
  `trace-nodes`, but the config loader of the pinned sqlfluff reads it in a
  folder (`loader.py`, `filename_options`). Thus a call in the sqlfluff root
  with only a `pep8.ini` file in its temporary folder gave a `cwd: tmp` case
  with no run of the call in the folder (fail-open). Fix: the 2 lists have
  `pep8.ini`. Tests: the new tree node `test_tmp_pep8_root_other_outputs`
  of `test_trace_step_maps_the_calls_of_t18` (a `pep8.ini` with
  `output_line_length = 30`): the trace has the run in the folder
  (`cwd_outputs`), a `cwd: tmp` case is an error ("the run of the call in
  the folder gives other outputs: ['stdout']"), and the case in the root
  with the folder (`tmp_folder`) passes. The new test
  `test_config_file_names_are_those_of_the_pinned_sqlfluff` reads
  `filename_options` of the pinned loader, compares it and the ignore file
  with the 2 lists, and checks `oracle._in_root` for each of the 6 names.
  Without the fix, both tests fail (`'cwd_outputs' in ...` and "Extra items
  in the right set: 'pep8.ini'").
- N1: `lines` split the text only at `\n`, but a source test reads a file
  with `open()` in text mode (universal newlines). Fix: for a file,
  `lines` counts the lines of the text as `open()` reads it
  (`runner.python_text`: `\r\n` and `\r` are `\n`); a stream (the stdout
  of CliRunner) does not change, and each other matcher of a file reads the
  text as it is. Test: `test_lines_matcher_of_a_file_reads_as_python_open`
  (5 byte inputs, each count compared with `open()`), and 2 stream inputs
  in `test_lines_matcher`.
- N2: the statement of round 1 is now exact. `parsed` and `lines` only
  count. For `outfile-sarif`, `parsed` gives `len(result["runs"]) == 1` and
  the number of the different `uri` values, but not the asserts on values
  (`$schema`, `version`, the driver name): these need `json`, `equals`, or
  a weaker text matcher. For `outfile-github-annotation-native`, the test
  deletes only an empty last line before it counts, so one `lines` check
  is not that assert. T11 (convert the CLI tests, part 2; goal: the CLI
  nodes of output formats are black-box cases) records each difference
  (limit 3). The design record ("Case format", "Limits of the oracle")
  has this text.
- Proof (this machine, machine lock, 2026-12-09, clean worktree at
  `80645a4`): `scripts/verify --s7`: 8 of 8 checks PASS, exit code 0
  (`s7-run` 38.8 s, `s7-oracle` 20.3 s). `report.json`, `summary.json`,
  `oracle.json`, and the 2 traces of the run are the recorded files (`cmp`
  of each of the 5 files): no recorded result changes. The harness tests of
  the track and of the protocol documents (`-k "s7_tests or protocol or
  ownership or names or status"`): 981 passed, 3236 deselected in 281 s (9
  more than at `7ee8377`: the 6 new tests, and 3 status tests of R1 from
  main `8fb714c`). `scripts/check-submodule`: exit code 0. No tool code,
  adapter, bench code, or benchmark input changes.

### Plan data (T21)

The plan data of T10 to T14 (convert the CLI tests, parts 1 to 5; goal of
T14: each of the 295 `cli` nodes is a black-box case or is excluded with a
class). A fresh trace with the oracle of T21 (trace oracle and case runner,
extension 6; goal: the trace oracle maps and proves the other calls of the
CLI nodes, and fails closed on each other call) (`trace-nodes`, then
`oracle.map_call` on each traced call), on 2026-12-02, of the 281 `cli` nodes
that are not converted after T21, with sqlfluff and with `sqlfluff[rs]`, in
one run for each tool (with no `NO_COLOR` in the environment). The columns
are those of "Plan data (T17)". The 2 traces give the same column and the
same details for each node. With sqlfluff, each of the 281 nodes passed;
with `sqlfluff[rs]`, 275 passed and 6 failed. Each of the 6 is now in the
column "each call maps" ("Plan data (T20)": 5 and 1 refused node), and each
has the CP01 description of `use_rust_rules` in an output that its test
reads: 2 `test__cli__command_lint_serialize_from_stdin` nodes (`yaml` and
`json`), `test__cli__command_lint_serialize_multiple_files[outfile-human]`,
`test__cli__command_lint_serialize_github_annotation`, 1
`test__cli__command_lint_serialize_github_annotation_native` node, and
`test__cli__command_lint_serialize_gitlab`. They will be known failures of
sqlfluff-rs. A new trace of the same 281 nodes on 2026-12-08, at `5aa100e`
(the branch with main `dc360b7`; the track code is that of the first trace),
gives the same result: the same counts with each tool, the same column and
the same details for each node with the 2 tools, sqlfluff 281 passed, and
`sqlfluff[rs]` 275 passed and the same 6 failed. A third trace of the same
281 nodes on 2026-12-08, at `f1d6fc7` ("Review of T21, round 2"; a new script
with `trace-nodes` and `oracle.map_call`, and `oracle.trace_errors` gives no
error for each trace), gives the counts of the table again with each tool:
sqlfluff 281 passed, `sqlfluff[rs]` 275 passed and the same 6 failed, the
same column and the same details for each node with the 2 tools, and the 13
refused nodes are the 13 `test__cli__command_lint_nocolor` nodes.

The columns "No traced call" and "Untraced" overlap (review finding N2): the
53 nodes of "No traced call" include the 3 nodes of "Untraced". Thus "Each
call maps", "No traced call", and "Refused" give each node 1 time: 215 + 53 +
13 = 281.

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
  class `environment`. T14 decides their class; T21 does not change them. No
  other node is refused.
- The trace wrote the 4 ignored files of limit 9 of the design record in the
  submodule (with each tool); they were removed before the next run, and
  `scripts/check-submodule` gave exit code 0 (also in the 2 traces of
  2026-12-08).

## Recorded results

The recorded results of T21 (trace oracle and case runner, extension 6; goal:
the trace oracle maps and proves the other calls of the CLI nodes, and fails
closed on each other call) of
S7 (CLI and config parity: the sqlfluff CLI, config, and Python rule tests as
black-box cases; sqll passes 100% of the converted cases; cases that need the
Jinja templater move to the Jinja templater stone):
[report.json](../results/S7-tests/report.json),
[summary.json](../results/S7-tests/summary.json),
[oracle.json](../results/S7-tests/oracle.json) with the traces, and
[known_failures/](../results/S7-tests/known_failures/). The counts: in scope
643, converted 125, excluded 237, not yet converted 281. The converted nodes:
`cli` 12, `rules` 102, `config` 11. 16 converted nodes need Jinja and move to
S11 (Jinja templater: the last stone; decision of the human owner
(2026-11-07): do not write a Jinja engine in sqll; decide with data how sqll
supports Jinja; sqll passes 100% of the Jinja cases that the decision keeps,
and S8 (code generation: types of query parameters and result columns as JSON
Schema; the JSON Schema output is valid and correct for each parameter style,
code made from the schema by one existing tool compiles, and the harness shows
one parse for each file when one command lints and generates code) supports
Jinja if kept; each other Jinja case is in a known-failure list with its
reason): the 13 nodes of T18 (see "Rule tests, part 3, the Jinja rule nodes
(T18)"), `std_LT04_test.py::test__rules__std_LT04_unparseable`,
`std_test.py::test__rules__std_file[JJ01-heavy_templating.sql-violations16]`,
and `std_LT02_oscillation_test.py::test_rules_std_LT02_loop_comma_no_oscillation`.
The report counts them as `needs_jinja` (16) and gives their result as
`s11_jinja`, apart from the parity of S7. The excluded nodes: 143
`python-internal`, 2 `needs-python-runtime`, 92 `engine-comparison`, 0
`environment`. The `rules` group: 208 nodes, converted 102, excluded 106, not
yet converted 0. The `config` and `config_fixtures` groups: 140 nodes,
converted 11, excluded 129, not yet converted 0. The `cli` group: 295 nodes,
converted 12, excluded 2, not yet converted 281.

Parity of the 109 converted nodes that S7 (CLI and config parity: the sqlfluff CLI, config, and Python rule tests as
black-box cases; sqll passes 100% of the converted cases; cases that need the
Jinja templater move to the Jinja templater stone) keeps (nodes):

| Tool | Nodes | Passed | Failed | Error |
|---|---|---|---|---|
| sqlfluff | 109 | 109 | 0 | 0 |
| sqlfluff-rs | 109 | 108 | 1 | 0 |
| sqruff | 109 | 8 | 101 | 0 |

Result of the 16 converted nodes that need Jinja (`s11_jinja`, nodes): sqlfluff
16 of 16 pass, sqlfluff-rs 16 of 16 pass, sqruff 0 of 16 pass (each fails with
`unsupported: <item>`: 15 have no sqruff translation of the CLI command, 1 is
`rule all`).

- sqlfluff-rs: `test__cli__command_directed` fails. With
  `use_rust_rules`, the CP01 description is "Keywords must be consistent."
  and not "Keywords must be consistently upper case.".
- sqruff: 99 nodes fail with `unsupported: <item>`: 80 CLI nodes with no
  sqruff translation of the command (59 of them rule nodes, 11 config
  nodes, the 2 proof nodes of T20, and the 2 proof nodes of T21: the cases
  of the trace oracle maps), 18 `rule all`, and 1 output fields.
  2 translated CLI nodes fail on the output: `test__cli__command_directed`
  (sqruff writes the lint output to stderr, not to stdout) and
  `test__cli__command_dialect` (exit code 1, not 2). sqruff passes the 8
  rule nodes whose source call gives `rules`: `std_CV02`, `std_LT01_LT04`,
  and the 6 converted nodes of `std_ST12` that give no config.

Results of each suite with each tool. The parity columns count the converted
nodes that S7 (CLI and config parity: the sqlfluff CLI, config, and Python rule tests as
black-box cases; sqll passes 100% of the converted cases; cases that need the
Jinja templater move to the Jinja templater stone) keeps (passed/nodes):

| Suite | In scope | Converted | Excluded | sqlfluff | sqlfluff-rs | sqruff |
|---|---|---|---|---|---|---|
| `s7_rules` | 208 | 102 | 106 | 86/86 | 86/86 | 8/86 |
| `s7_config` | 140 | 11 | 129 | 11/11 | 11/11 | 0/11 |
| `s7_cli` | 295 | 12 | 2 | 12/12 | 11/12 | 0/12 |

Trace oracle (`results/S7-tests/oracle.json`):

| Tool | Nodes | Agree | Pass | Fail | Asserts | Not reproduced | `python-internal` |
|---|---|---|---|---|---|---|---|
| sqlfluff | 125 | 125 | 125 | 0 | 268 | 17 | 143 |
| sqlfluff-rs | 125 | 125 | 124 | 1 | 268 | 17 | 143 |

- Each of the 125 converted nodes agrees with its trace, with sqlfluff and
  with `sqlfluff[rs]`. The 1 sqlfluff-rs failure is
  `test__cli__command_directed`: the pytest node fails too.
- Each of the 268 asserts of the converted source tests has a check that
  cites it, but 17: a row of
  [s7-tests-not-reproduced.md](../docs/decisions/s7-tests-not-reproduced.md)
  has each of these: 6 asserts of 3 config nodes of T9 (see "Config tests
  (T9)"), and 11 asserts of the proof node
  `test__cli__command_lint_serialize_multiple_files[outfile-github-annotation]`
  in the branches of the other output formats (see "Trace oracle, extension
  6 (T21)").
- The 143 `python-internal` nodes pass the class check with each tool. With
  sqlfluff, the 9 mock and spy nodes of T8 (Rust dispatch tests cp01, cp03,
  cp04: classification and conversion; goal: each Rust dispatch node is
  converted or excluded by decision 3) skip (no Rust parser); with
  `sqlfluff[rs]` they pass.
- The nodes of the recorded result before T21, and their traces, do not
  change: T21 adds 2 converted nodes (see "Trace oracle, extension 6
  (T21)").

Known failures (nodes):

| Tool | Known failures | Reason |
|---|---|---|
| sqlfluff | 0 | sqlfluff passes each converted node |
| sqlfluff-rs | 1 | `test__cli__command_directed`: with `use_rust_rules`, the CP01 description is different; the pytest node fails with `--rust` too |
| sqruff | 117 | 115 `unsupported: <item>`: 95 CLI nodes with no sqruff translation of the command, 19 `rule all`, 1 output fields. 2 translated CLI nodes fail on the output: `test__cli__command_directed` (the lint output is on stderr) and `test__cli__command_dialect` (exit code 1, not 2). 16 of the 117 need Jinja and move to S11 (Jinja templater: the last stone; decision of the human owner (2026-11-07): do not write a Jinja engine in sqll; decide with data how sqll supports Jinja; sqll passes 100% of the Jinja cases that the decision keeps, and S8 (code generation: types of query parameters and result columns as JSON Schema; the JSON Schema output is valid and correct for each parameter style, code made from the schema by one existing tool compiles, and the harness shows one parse for each file when one command lints and generates code) supports Jinja if kept; each other Jinja case is in a known-failure list with its reason): the 13 Jinja nodes of T18 (convert the rule tests, part 3, the Jinja rule nodes; goal: each rule node that needs the Jinja templater is a black-box case marked for the Jinja templater stone), `test__rules__std_LT04_unparseable`, `test__rules__std_file[JJ01-heavy_templating.sql-violations16]`, and `test_rules_std_LT02_loop_comma_no_oscillation` |
