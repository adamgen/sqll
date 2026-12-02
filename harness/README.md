# sqll harness

The harness runs the sqlfluff test fixtures through tool binaries. It does not
import the tools. Each tool is in its own virtual environment.

## Run

```sh
git submodule update --init
scripts/test                       # all tools, all suites
scripts/test --tool sqlfluff --suite dialects --jobs 8
scripts/test --filter dialects/ansi/   # only ids that start with this text
```

Use a checkout with no sqlfluff config file in its parent folders, and a
temp folder (`TMPDIR`) with no such file in it or in its parent folders. The
tools read the config files in each folder above a case, as sqlfluff does,
and the autofix suite runs its cases in the temp folder. Thus `scripts/test`
and `scripts/verify` first run `sqll_harness/preflight.py`. It stops with
exit code 2 and names the file if one of these folders has `.sqlfluff`,
`pyproject.toml` with `[tool.sqlfluff]`, or `setup.cfg`, `tox.ini`, or
`pep8.ini` with a `[sqlfluff]` section. Example: a `pyproject.toml` with
`[tool.sqlfluff]` above the checkout gave 73 false sqruff failures.

`scripts/test` runs `scripts/setup` and `scripts/build-sqll`, writes
`out/tools.json` with `sqll-harness tools`, runs `pytest harness/tests`,
then runs the suites. The
exit code is not 0 if a result is different from `known_failures/<tool>.txt`.
`scripts/check-submodule` fails if `third_party/sqlfluff` has a change or an
untracked or ignored file. `scripts/test` runs it before the tests and after
the run. CI runs it after the tests and after each shard.

`scripts/verify [--jobs N] [--quick | --full-bench | --s7 | --s6]` runs each CI
check locally: the lint job, the sqll build (`scripts/build-sqll` and
`cargo test --locked` with the list check of the base native tests
(`scripts/s3/base_native_tests.py check`), as the `build` job; it needs the Rust toolchain of
`rust-toolchain.toml`), one unsharded run of all tools and suites, the
report and dialect-oracle checks, one run of all S7 suites and tools with
the checks of the `s7-report` job (see [S7 suites](#s7-suites)), one run of
all S6 suites and tools with the checks of the `s6-report` job, the smoke
benchmark
(`out/bench.json`), the corpus smoke run (`out/corpus.json`), and their
baseline checks. Exit code 0 only if all pass;
details in `out/verify.json` and `out/verify/*.log`. `--quick` (fast
checks only) is not the full verification; it writes
`out/verify-quick.json` and `out/verify-quick/*.log`. `--s7` runs only the
setup, the tools, the ruff checks, and the S7 checks; it is not the full
verification; it writes `out/verify-s7.json` and `out/verify-s7/*.log`.
`--s6` runs only the setup, the tools, the ruff checks, the sqll build, and
the S6 checks; it is not the full verification; it writes
`out/verify-s6.json` and `out/verify-s6/*.log`.
Only one run at a time can use a checkout. Each mode but `--quick` also
takes the machine lock `/tmp/sqll-machine.lock` (PROCESS.md, "Tracks",
rule 7): it waits while another long run on the machine has it, and it uses
the lock of a parent process (`flock /tmp/sqll-machine.lock
scripts/verify`). A warning line shows a worktree with changes.
`scripts/verify --full-bench` is the one command of G4.4 (all tests and
benchmarks): the full verification, then the full benchmark
(`out/bench-full.json`, as the `bench-full` job) and the full corpus run
(`out/corpus-full.json`, as `corpus-full`), each with its baseline check
(as `bench-merge` and `corpus-merge`). Its result,
`out/verify-full-bench.json`, has `reports`: the path of each report.
CI-only steps (checkout, image, artifacts, shard merges)
are in `CI_ONLY` in `sqll_harness/verify.py`. `tests/test_verify.py` fails if
a CI step is in no list, or if the command lines of a CI step (with its env
and matrix values) are not the same as those of its local checks. It also
fails if the run text or env of a CI-only step is not the text in
`CI_ONLY_RUN`, if a job `if`, `needs`, or `outputs`, or a step `if` or `id`,
is not the recorded one, or if CI uses a key that it does not know (for
example `shell`, `working-directory`, or `continue-on-error`) or
`defaults`. No local command and no CI run text can have `||`, `true`, or
`:`; no CI run text can have an `exit` with no positive code; no local
command can have `--filter` or other words that can hide a failure. Each
artifact upload must have `if-no-files-found: error`. The local copy of the
full CI benchmark is `scripts/bench` (see "Benchmark runs"); the test fails
if its `bench run` command is not the CI shard command without `--profile
full --shard K/N --out FILE`.

## Tools

`scripts/setup` installs the pinned tools in `SQLL_TOOLS_DIR` (default
`.tools/`; `/opt/sqll/tools` in the CI image). The harness reads the same
setting. Needs: uv, Python 3.13 with a shared libpython, and cargo.

| Tool | Pin | Installed as |
|---|---|---|
| `sqlfluff` | `tools/sqlfluff/uv.lock` | `<dir>/sqlfluff` (venv) |
| `sqlfluff-rs` | `tools/sqlfluff-rs/uv.lock` | `<dir>/sqlfluff-rs` (venv with `sqlfluffrs`) |
| `sqruff` | `tools/sqruff/uv.lock` | `<dir>/sqruff/bin/sqruff` and `<dir>/sqruff/python` |
| `sqll` | the worktree (`Cargo.toml`, `crates/`) | `out/sqll/bin/sqll`, built by `scripts/build-sqll`, not by `scripts/setup` |

It also installs `<dir>/sqlfluff-oracle` for the oracle scripts
(`scripts/sqlfluff-dialect-oracle`, `scripts/sqlfluff-rule-oracle`,
`scripts/sqlfluff-autofix-oracle`, `scripts/sqlfluff-templater-oracle`), and
`<dir>/sqlfluff-rs-oracle` for the same scripts with `--rust`.

`tools/sqruff/install.sh` builds sqruff with `cargo install --locked
--features parser,python`. The `parser` feature adds the `parse` command. The
`python` feature adds the jinja, python, dbt, and sqlmesh templaters. They
import the `sqruff` Python package. The interpreter in sqruff finds it through
the first `python3` on `PATH`, so run sqruff with `tools.sqruff_env()`. The
binary links to the libpython of the Python that it was built with.

`sqll-harness tools` prints each tool as JSON: name, version, pin, binary, and
checks. It fails if a version is not the pin, if `sqlfluffrs` does not import
in the `sqlfluff-rs` venv, if `sqlfluff-rs` does not log that it uses the Rust
parser, or if `sqruff parse` or its jinja templater does not work. For
sqll it also fails for a stale binary or a binary that needs libpython
([sqll.md](sqll.md)).
`sqll-harness run` makes the same check for the tools that it runs, before
the first case.

The `sqlfluff-rs` adapter is the `sqlfluff` adapter with the Rust parser and
rules forced on. See [sqlfluff-rs.md](sqlfluff-rs.md). The `sqruff` adapter
gives each config to sqruff as one translated `.sqruff` file. A case that
uses an item that sqruff does not support fails with the reason
`unsupported: <item>`. See [sqruff.md](sqruff.md). The `sqll` adapter
runs `sqll parse`; the rule, autofix, and templater cases fail with
`unsupported: <item>`. See [sqll.md](sqll.md).

## Shards and CI

`sqll-harness run --shard K/N` runs only the cases in shard K. The shard of a
case is a hash of its id. `sqll-harness merge REPORT...` merges shard reports
into `out/report.json` and does the known-failure check again on all results.
Thus it reports a listed id that no shard ran. It fails if a shard report is
missing or is in two reports, or if 2 reports have a different record of a
tool.

CI (`.github/workflows/ci.yml`):

1. `image`: `ci/image_tag.py` hashes all inputs of `ci/Dockerfile`. If
   `ghcr.io/adamgen/sqll-ci:<hash>` does not exist, CI builds and pushes it.
2. `lint`: `sqll-harness tools` (the tools of `scripts/setup`), ruff, the
   unit tests (also the case-count test, see [Case counts](#case-counts)),
   and the oracles on the harness dialect, rule, autofix, and templater
   fixtures (also with `--rust`), in the image.
3. `test`: one job for each suite, tool, and shard in `ci/matrix.d/*.json`
   (one fragment for each track, `ci/matrix.py`). It needs the `build` job:
   a sqll job runs the binary of the `sqll-build` artifact.
4. `report`: `sqll-harness merge --expect ci/matrix.d`,
   `sqll-harness summarize`, then the rule, autofix, and templater oracles
   on the merged report for `sqlfluff`, and again with `--rust` for
   `sqlfluff-rs`. Then it compares `results/s1/summary.json` with the
   summary of the run (see [Summary](#summary-resultss1summaryjson)). It
   uploads `out/report.json`, `out/summary.json`, and the
   `out/*oracle.jsonl` files.
5. `dialect-oracle`: `scripts/sqlfluff-dialect-oracle` on the merged report,
   one job for `sqlfluff` and one for `sqlfluff-rs` (`--rust`). It takes some
   minutes.
6. `s7` and `s7-report`: the S7 suites (see [S7 suites](#s7-suites)). The
   S7 entries of `ci/matrix.d` (suites `s7_rules`, `s7_config`, `s7_cli`)
   are not in the `test` matrix: `ci/matrix.py --s7` gives them to the `s7`
   jobs, one for each suite and tool. `s6` and `s6-report` do the same for
   the S6 suites (`s6_placeholder`, `s6_python`; `ci/matrix.py --s6`) with
   `--scope s6`; the `s6` jobs need the `build` job for the sqll binary.
7. The S9 corpus (`../corpus/README.md`; `python -m sqll_harness.corpus`):
   `corpus-smoke` (each full run, after `build`) does `fetch --smoke`,
   `notices`, `run --profile smoke`, and `check --baseline
   results/S9/baseline.json`. `corpus-full` (push to main,
   `workflow_dispatch`, after `build`) runs one job for each shard of
   `corpus/ci-shards.json` (`ci/corpus_matrix.py`); `corpus-merge` does
   `merge --expect corpus/ci-shards.json` and `check --baseline
   results/S9/baseline.json --full`. A cache keyed by a hash of
   `corpus/sources.json` keeps the downloaded files; the fetch checks the
   sha256 of each. `corpus-smoke` and `corpus-full` get the sqll binary
   of the `sqll-build` artifact, as `bench-smoke` and `bench-full` do.
   Each artifact also has `out/corpus-notices/` (the manifest and the
   license files). No job compares timings.

To add a suite or a tool to CI, add an entry to the fragment of your track,
`ci/matrix.d/<track>.json` (PROCESS.md, "Tracks").

The `changes` job runs `ci/changes.py` first. If each file that a pull
request changes is a document in its `DOCS` list (`*.md`, `harness/*.md`,
and `status/*.md`; a `*` does not match `/`), CI does not run `test`,
`report`, `dialect-oracle`, `s7`, `s7-report`, `s6`, `s6-report`,
`bench-smoke`, and
`corpus-smoke`. The `image`
job (a registry lookup, because no document is an image input) and `lint`
always run: the unit tests read some documents, for example STATUS.md. Each other change, a change that is not known, and
each push to main run all jobs. The full jobs run unless the `changes` job
output is `full=false`. A new pull request run stops the old run of the same
pull request. A push to main does not stop a run that has started.

The `Ownership` workflow (`.github/workflows/ownership.yml`) runs
`ci/ownership.py` on each pull request, also when its labels change. It
fails if the pull request changes a path that another track owns in
`tracks.yml` and has no `cross-track` label (PROCESS.md, "Tracks").
`harness/tests/test_ownership.py` tests it. It has no local check in
`scripts/verify`, because it needs a pull request.

`sqll-harness known-failures REPORT --tool T` prints the known-failures file
of a tool from a report (sorted ids, one reason each). With `--counts` it
prints the number of failures for each reason prefix and suite.

## Suites

| Suite | Fixtures | Checks |
|---|---|---|
| `dialects` | `test/fixtures/dialects/<d>/*.sql` with `.yml` or `_nc.yml` | `exact`, `no_unparsable` |
| `rules` | each case key in `test/fixtures/rules/std_rule_cases/*.yml` | `pass_str`, `fail_str`, `fix`, `after_fix` |
| `autofix` | each entry `test/fixtures/linter/autofix/<d>/<case>` | `tree`, `non_linting`, `violations`, `fix` |
| `templater` | each row of `test__templater_full` (`test/fixtures/templater/<subpath>.sql`) | `exact`, `no_unparsable` |
| `code_only` | the dialect cases; only for `sqlfluff` | `filter` |

`code_only` is a check of the harness, not a parity suite: the code-only
filter that the sqruff adapter uses must give the `parse -c` tree of
sqlfluff from its full tree (see [sqruff.md](sqruff.md)). A suite with
`TOOLS` runs only for those tools.

Dialect case id: `dialects/<dialect>/<stem>` (`<stem>_nc` for `_nc.yml`).
`scripts/sqlfluff-dialect-oracle` runs the sqlfluff dialect tests
(`test__dialect__base_parse_struct`, `test__dialect__base_file_parse`) on the
same cases and compares the status with the report.

- `exact`: the tree is equal to the YAML tree, with the sqlfluff rules
  (`process_struct`). Two trees with no children are equal. Parity uses this
  check.
- `no_unparsable`: the tree has no `unparsable` node, and the tool gave no
  error and exit code 0. `sqlfluff parse -f json` gives no violation codes; a
  PRS, LXR, or TMP violation gives exit code 1.

A case passes only if all its checks pass.

In the dialects suite the sqlfluff adapter uses `--templater raw`, because
the sqlfluff test does not use a templater. Extra config goes in a temporary
file named `pyproject.toml`, because sqlfluff reads a config file as TOML only
with that name. It also uses `--ignore-local-config`, because the sqlfluff test
reads no config file. Without it the CLI reads the `.sqlfluff` files in
`test/fixtures/dialects/<d>/`. The CLI also applies the in-file config lines
(`-- sqlfluff:...`) of the SQL file, and the test does not.
[not-reproduced.md](not-reproduced.md) records this difference.

## Rule cases

Rule case id: `rules/<file stem>/<key>`. [rules.md](rules.md) gives the
checks, the lists of violations that each check uses, and the comparison with
the sqlfluff test (`scripts/sqlfluff-rule-oracle`).
[not-reproduced.md](not-reproduced.md) gives the checks of the sqlfluff tests
that the harness does not reproduce.

## Autofix cases

Autofix case id: `autofix/<dialect>/<case>`. [autofix.md](autofix.md) gives
the checks and the comparison with the sqlfluff test
(`scripts/sqlfluff-autofix-oracle`). In this suite the tool reads the config
files of the case as for a user, with the sqlfluff root as the current
folder.

## Templater cases

Templater case id: `templater/<subpath>`. [templater.md](templater.md)
gives the checks, the `needs_python` tag, the fixture files that are not
cases, and the comparison with the sqlfluff test
(`scripts/sqlfluff-templater-oracle`). As in the autofix suite, the tool
reads the config files as for a user, with the sqlfluff root as the current
folder.

## S7 suites

`sqll-harness s7 run [--suite S] [--tool T] [--jobs N] [--out FILE]
[--require-pass T] [--check FILE]` runs the S7 suites (S7: CLI and config
parity, the sqlfluff CLI, config, and Python rule tests as black-box
cases): `s7_rules`, `s7_config`, and `s7_cli`, for `sqlfluff`,
`sqlfluff-rs`, and `sqruff`. A case is one pytest node of the sqlfluff
tests, written as black-box CLI or simple-API cases in
`sqll_harness/s7_tests/cases/`. The command writes the S7 report (default
`out/s7-tests/report.json`): the result of each converted node for each
tool, each excluded node with its class and reason apart from parity, and
the in-scope, converted, and excluded counts of its suites. It fails closed
(exit code 2) on a case format error, and on an assert of a converted test
with no citing check and no row of the S7 not-reproduced record
([not-reproduced.md](not-reproduced.md), "S7 test conversion"). `--jobs N`
sets the number of nodes that run at the same time (default 4).
`--require-pass T` gives exit code 1 if tool T does not pass each converted
node; the run must include tool T. `--check FILE` gives exit code 1 if the
report is not FILE for the suites and the tools of the run.
`--known-failures DIR` gives exit code 1 if a node fails and is not in
`DIR/<tool>.txt`, or if a listed node of a suite of the run passes or is
not a converted node of the run. The lists of the S7 suites are
`results/S7-tests/known_failures/<tool>.txt`: one pytest node id on each
line, sorted, each with its reason after `#`; each id must be a node of
`scope.json`. `sqll-harness s7 known-failures REPORT --tool T` prints the
list of a tool from a report.

CI: each `s7` job runs `s7 run --suite S --tool T --known-failures
results/S7-tests/known_failures --check results/S7-tests/report.json`.
The `s7-report` job runs `sqll-harness s7 merge --expect ci/matrix.d
--known-failures results/S7-tests/known_failures` on the reports of the
jobs (each S7 suite and tool of `ci/matrix.d` once, the same nodes for each
tool of a suite, one version for each tool), then `sqll-harness s7
summarize out/s7-tests/report.json --check results/S7-tests/summary.json`
(the recorded summary: the counts and the parity of each suite and tool,
and the number of known failures of each tool), then the trace oracle
`scripts/s7-tests/oracle --report out/s7-tests/report.json --check
results/S7-tests/oracle.json`. `scripts/verify` (and `scripts/verify
--s7`) runs the same checks on one run of all S7 suites and tools. To
record new results, copy `out/s7-tests/report.json`, `summary.json`, and
`oracle.json` of the `s7-report` artifact or of `scripts/verify --s7`.
`sqll-harness run` does not run the S7 suites, so the report and summary
of S1 (binary test harness: run the sqlfluff test fixtures through a
binary, not through function calls; sqlfluff passes 100% of the cases
through the harness, and the results of the other tools are recorded) do
not change. The design, the case format, and the report:
[s7-tests-design.md](../docs/decisions/s7-tests-design.md).

`--scope s6` gives the scope file of S6 (templater parity: sqll passes 100%
of the placeholder and Python format-string templater fixtures that do not
need a Python runtime) to the same runner: the 54 black-box nodes of
`results/S6/scope.json` (`sqll_harness/s6/scope.py`), the case files of
`sqll_harness/s6/cases/`, the suites `s6_placeholder` and `s6_python`, and
the tools `sqlfluff`, `sqruff`, and `sqll` (default report
`out/s6/report.json`). `scripts/s7-tests/oracle --scope s6 --report
out/s6/report.json` proves these cases with the templater map of the trace
oracle. `s7 merge`, `s7 summarize`, and `s7 known-failures` also take
`--scope s6` (merge then expects the S6 entries of `ci/matrix.d`). CI: each
`s6` job runs `s7 run --scope s6 --suite S --tool T --known-failures
results/S6/known_failures --check results/S6/report.json`; the `s6-report`
job runs `s7 merge --scope s6`, `s7 summarize --scope s6 --check
results/S6/summary.json`, and `scripts/s7-tests/oracle --scope s6 --check
results/S6/oracle.json`. `scripts/s6/record.py` records new results in
`results/S6/`. The design: [s6-templaters.md](../docs/decisions/s6-templaters.md),
"Black-box form" and "CI".

## Report: `out/report.json`

```json
{
  "sqlfluff_ref": "<commit of third_party/sqlfluff>",
  "scope": {"suites": [], "tools": [], "filter": null, "shard": "K/N"},
  "tools": {"<tool>": {"version": "<version>", "config": {}, "preflight": {}}},
  "summary": {"<suite>": {"<tool>": {
    "total": 0, "passed": 0, "failed": 0, "skipped": 0, "<check>": 0}}},
  "known_failures": {"<tool>": {"new_failures": [], "unexpected_passes": []}},
  "cases": [{"id": "", "suite": "", "tool": "", "status": "pass|fail|error|skip",
             "checks": {"<check>": true}, "reason": "", "duration_ms": 0,
             "tags": []}]
}
```

`config` is the config layer that the adapter adds to each case, and
`preflight` the details of the tool check. A tool has them only if they are
not empty. `scope` is what the run tried to run. A merged report has `"scope": null` and
a `parts` list with the scope of each merged report. `<check>` is the number
of cases where that check is true. A case has only the checks that apply to
it. `failed` counts `fail` and `error`. `error` means that the case did not
complete, or that the harness cannot know the result of a check. A `fail`
with a reason that starts with `unsupported: ` means that the tool does not
support an item of the case (see [sqruff.md](sqruff.md)). `skip`
means that the fixture skips the case; a skipped case must not be in
`known_failures/`. `tags` give facts about a case that are not results:
`needs_python` (templater suite) means that the case needs a Python
runtime.

## Benchmark report: `out/bench.json`

The S2 report ([bench.md](bench.md)). `sqll_harness/bench/timer.py` measures,
`sqll_harness/bench/report.py` builds and checks it.

```json
{
  "kind": "sqll-bench-report",
  "format": 2,
  "sqlfluff_ref": "<commit of third_party/sqlfluff>",
  "harness": {"commit": "<commit>", "clean": true},
  "profile": "smoke|full",
  "policy": {"warmup_runs": 1, "min_runs": 3, "max_runs": 20,
             "budget_s": 2.0, "timeout_s": 120.0},
  "machine": {"cpu_model": "", "cpu_count": 4, "memory_kib": 0, "os": "",
              "kernel": "", "arch": "", "python": ""},
  "timer": {"clock": "time.perf_counter_ns", "rusage": "os.wait4",
            "overhead": {"argv": ["/bin/true"], "samples": [], "stats": {}}},
  "scope": {"tools": [], "dialects": [], "commands": [], "sizes": [],
            "shard": "K/N"},
  "tools": {"<tool>": {"version": "", "settings": {}}},
  "inputs": {"<input>": {"bytes": 0, "lines": 0, "sha256": ""}},
  "results": [{"id": "", "command": "", "dialect": "", "size": "", "input": "",
               "tool": "", "status": "valid|invalid|unsupported|error",
               "reason": "", "runs": {"warmup": 1, "timed": 3}, "work": {},
               "samples": [{"kind": "warmup|timed", "wall_s": 0.0,
                            "user_s": 0.0, "sys_s": 0.0, "max_rss_kib": 0,
                            "exit_code": 0, "timed_out": false}],
               "stats": {"wall_s": {"n": 3, "median": 0.0, "min": 0.0,
                                    "max": 0.0, "mad": 0.0},
                         "cpu_s": {}},
               "ratio": {"wall": 0.0, "cpu": 0.0}}],
  "totals": {"<tool>": {"valid": 0, "invalid": 0, "unsupported": 0,
                        "error": 0, "wall_s": 0.0, "cpu_s": 0.0}},
  "pairs": [{"tools": ["<a>", "<b>"], "benchmarks": 0, "skipped": 0,
             "wall_s": [0.0, 0.0], "cpu_s": [0.0, 0.0], "wall_ratio": 0.0}],
  "parts": [{"shard": "K/N", "machine": {}, "timer": {}}]
}
```

- `harness.clean`: the worktree had no change. `policy`: the policy of the
  profile. `memory_kib` can be null. `scope` is what the run tried to run
  (before the shard); `scope.shard` is null for a run of all shards.
- `id`, `command`, `dialect`, `size`, and `input` are those of the
  definitions; `size` is null for `start`. `input` is a key of `inputs`.
- Times are in seconds, `max_rss_kib` in KiB (`ru_maxrss`). CPU time
  (`cpu_s`) is user and system time. A negative `exit_code` is a signal.
- `status`: `valid` (the warmup run passed its check, and each timed run
  has its exit code); `invalid` (a check failed, an exit code is wrong, or
  a timeout; `reason` says which); `unsupported` (the tool does not
  support the benchmark); `error` (the harness could not run it).
- `stats` (n, median, min, max, MAD) are of the timed samples only, not of
  the warmup. Only a `valid` result has `stats` and no `reason`. Other
  results keep their samples (often only the warmup), with `stats` null.
- `work`: null, or the facts that the validity check of the tool found:
  `lint` `{"violations": 0, "codes": []}`, `fix` `{"changed": true,
  "fixed_sha256": ""}`.
- `totals`: for each tool, the count of each status, and the sums of the
  median times of its `valid` results. `pairs`: for each 2 tools, the sums
  over the benchmarks where both are `valid`; `skipped` counts the other
  benchmarks of the 2 tools. `wall_ratio` is the first sum divided by the
  second (null if it is 0).
- `ratio`: the median wall and CPU times of the result divided by those of
  the `sqlfluff` result of the same benchmark in the same report (null if
  the divisor is 0). It is null for `sqlfluff`, and if the result or the
  `sqlfluff` result is not `valid`.
- `parts`: null for one run. A merged report has one part for each shard,
  in order, and `scope.shard` null; its `machine` and `timer` are those of
  part 1.

`report.check()` refuses a missing or unknown field, an unknown status, a
`valid` result with no stats, a number of timed runs outside the policy,
and stats, totals, pairs, or ratios that are not those of the samples.
`write()` writes only a report with no error.

## Summary: `results/s1/summary.json`

`sqll-harness summarize out/report.json` writes the summary of a full-run
report to `out/summary.json` (or `--out`). With `--check FILE`, the exit
code is 1 if FILE does not have the same text as the new summary. The
command compares before it writes, and FILE must not be the `--out` file
(exit code 2). It refuses a report with a filter, a single shard, a repeated
case, a missing or extra suite or tool, or no known-failure check result for
a tool (exit code 2).

The summary has only counts. Thus `--check` finds a change of a count, but
not a swap of status between 2 cases or a changed case id. The run (and
`merge`) checks each case id against `known_failures/`, and the oracles
check each case id of sqlfluff and `sqlfluff-rs`.

The summary has `sqlfluff_ref`, the record of each tool from the report
(`version`, `config`, `preflight`), and for each tool:

- `parity`: `total` and `passed` over the 4 parity suites. `code_only` is a
  check of the harness and is not in it.
- `known_failures_check`: the number of new failures and unexpected passes
  of the known-failure check.
- `suites`: for each suite `total`, `passed`, `failed`, `error`, `skipped`
  (their sum is `total`; here `failed` does not include `error`), the
  number of cases where each check is true (`checks`), and for each tag the
  number of cases and of passed cases (`tags`; `needs_python` is always
  there).

To record new results, copy `out/summary.json` to
`results/s1/summary.json`. Get it from the `report` artifact of CI or from a
full local run (`scripts/verify`). `harness/tests/test_recorded_summary.py`
checks that the recorded summary, `known_failures/`, and the tables in
`status/S1.md` agree.

## Case counts

`harness/tests/test_case_counts.py` proves that the harness finds the cases
that the pinned sqlfluff tests collect. `scripts/sqlfluff-case-ids` (run
with the Python of `tools/sqlfluff-oracle`) runs `pytest --collect-only` on
the sqlfluff submodule and prints the parameter id of each case of these
tests. The unit test makes the same id from each harness case and compares
the 2 lists, with repeats:

| Suite | sqlfluff test | Cases in 4.4.0 |
|---|---|---|
| `dialects` | `test/dialects/dialects_test.py::test__dialect__base_parse_struct` | 2306 |
| `rules` | `test/rules/yaml_test_cases_test.py::test__rule_test_case` | 2527 |
| `autofix` | `test/rules/std_fix_auto_test.py::test__std_fix_auto` | 61 |
| `templater` | `test/core/templaters/jinja_test.py::test__templater_full` | 43 |

The total is 4937. `test__dialect__base_file_parse` also has 2306 cases,
one for each dialect SQL file. In 4.4.0 the rule test gives 3 ids to 2 cases
each (`LT01-literals.yml` and `LT01-operators.yml` have the same keys);
pytest adds `0` and `1` to them. The harness ids have the file name, so they
are unique.

## Benchmark inputs

[bench.md](bench.md) gives the S2 design.
`sqll-harness bench inputs [--out DIR]` builds the benchmark inputs from the
dialect fixtures (read in place) and writes `DIR/start.sql`,
`DIR/<dialect>/<small|medium|large>.sql`, the templater inputs
`DIR/<group>/<size>.sql` with their settings
`DIR/<group>/<size>.settings.json` (`<group>` is a templater group, for
example `tsql+placeholder-colon`; [bench.md](bench.md), "Templater
benchmarks"), and `DIR/manifest.json`. The
default `DIR` is `out/bench/inputs`. It refuses a folder in the repository
that is not below `out/`, and a folder that is not empty and has no earlier
build (exit code 2). It replaces an earlier build. The exit code is 1 if a
build is not equal to the definitions.

- `sqll_harness/bench/exclusions.txt`: the frozen list of fixture files that
  the inputs do not use, with a reason for each (the format of
  `known_failures/`).
- `sqll_harness/bench/definitions.json`: the definitions. They have no tool
  entry. `format`, `sqlfluff_ref`, `source` (the source, the version, and
  the license of the fixtures that the inputs are made from; `sqlfluff_ref`
  is their commit), `sizes` (target bytes), `selection`
  (file counts for each skip reason, and the number of added terminators
  and new lines), `inputs` (`bytes`, `lines`, `sha256` of each input of
  the dialect benchmarks),
  `templated` (for each templater input: `bytes`, `lines`, `sha256`;
  `base`, the input of its templated text; `params`, the placeholder
  count; `settings_sha256`),
  `reference` (`sqlfluff_version`, and for each input of the 2 lists except
  `start`: `sha256`, `lint_codes`, `fix_changes`; see "Benchmark
  adapters"), `benchmarks` (`id`, `command`, `dialect`, `size`,
  `input`: the 280 dialect benchmarks), and `templater_benchmarks` (the
  same fields: the 117 templater benchmarks; their `dialect` is the
  templater group). A `start`
  benchmark runs the `parse` command of the tool on the `start` input
  (`SELECT 1;`). A templater group has no `start` benchmark.
- `manifest.json`: the same data for each input, plus `files` (the fixture
  files in input order, with repeats), `passes`, and `repeats`, and the
  skipped and changed files of the selection.

A dialect that has no input stops the build (exit code 2). After a change
to the builder, the exclusion list, or the fixtures, the unit tests fail
until `sqll-harness bench inputs --write-definitions` writes new
definitions. A change of the fixtures needs a human approval (a new sqlfluff
pin).

## Benchmark adapters

`sqll_harness/bench/adapter.py` has the validity checks of
[bench.md](bench.md) and `BenchAdapter`; `tools.py` has the adapters, and
`registry.py` the tools. Each job runs in `<work>/<tool>/<id>/`: `config/`
has the config file, `runs/<warmup|1|2...>/` a fresh copy `input.sql` of
the input. The input must have the sha256 of the definitions.

| Tool | Command (`start` is `parse` of `start.sql`) |
|---|---|
| `sqlfluff`, `sqlfluff-rs` | `sqlfluff parse -f json`, `lint -f json`, or `fix`, then `--ignore-local-config --config config/pyproject.toml input.sql` |
| `sqruff` | `sqruff parse -f json`, `lint -f json --parsing-errors`, or `fix -f human`, then `--config config/.sqruff input.sql` |
| `sqll` | `sqll parse -f json`, `lint -f json`, or `fix`, then `--ignore-local-config --config config/pyproject.toml input.sql`. `lint` and `fix` run only if sqll has each rule of the settings; else `unsupported: rule ...`, no run |

The env is that of S1 (`isolated_env`, empty `HOME`; sqruff:
`sqruff_env`). A config file that sqlfluff or sqruff can read in the work
folder or above it stops the run (`ConfigAbove`). A command, dialect, or
setting that the tool does not support gives `unsupported: <item>` and no
run (sqruff: `dialect soql`). Since S3b C11 sqll (`bench/sqll.py`) reads
the settings from the sqlfluff config file, as sqlfluff does; a setting
that it cannot do stops the run with exit code 2 (`unsupported: setting
...`).

`sqll-harness bench reference [--write] [--jobs N]` builds the inputs and
runs sqlfluff `fix` (and thus `lint` and `parse`) on each input with the
checks, but with no reference comparison. It writes the rule codes and the
fix change of each input to `reference` in the definitions (`--write`), or
fails (exit code 1) if they are not the recorded ones. A run that is not
valid gives no reference (exit code 1). `bench inputs` fails if an input
has no reference for its sha256.

## Benchmark runs

```sh
scripts/bench                      # the full report of all tools: out/bench.json
scripts/bench --profile smoke      # start and small, 1 timed run
sqll-harness bench run --tool sqruff --dialect ansi --command lint --size large
sqll-harness bench run --profile smoke --shard 2/4 --out out/bench-2.json
sqll-harness bench merge out/bench-*.json --out out/bench.json
sqll-harness bench check out/bench.json
sqll-harness bench check out/bench.json --baseline results/s2/baseline.json
sqll-harness bench check out/bench.json --baseline results/s2/baseline.json \
    --baseline results/S6/bench-baseline.json --full
sqll-harness bench g3 out/bench.json
```

`sqll-harness bench run [--tool T] [--dialect D | --family F] [--command C]
[--size S] [--profile smoke|full] [--shard K/N] [--out FILE]` (each filter
but `--family` can repeat; the default is all) runs the benchmarks of the
definitions and writes the report (default `out/bench.json`). `D` is a
dialect or a templater group; the default is each dialect and each
templater group. `--family dialects` runs each dialect, and `--family
templaters` each templater group: the scope of the baseline of that family
("Benchmark baseline"). `--dialect` with `--family` is an error (exit code
2). The default profile is `full`; `smoke`
has only `start` and `small`. First it runs the tool check of
`sqll-harness tools`, then builds the inputs in a temp folder and compares
them with the definitions. The benchmarks run one at a time. For each
benchmark, each tool does its warmup run, then the tools do their timed
runs in turn (sorted tool names). The shards divide the dialects and the
templater groups of the scope (sorted; dialect `i` from 0 is in shard
`i % N + 1`), so all benchmarks of a dialect or group are in one shard. Each input other than `start` is
in one shard; `start` is in each shard that has a `start` benchmark. It
prints one line for each benchmark on stderr, and a summary: the status
counts of each tool, the median ratio to `sqlfluff` of each command, the
pairs, and each result that is not `valid`.

Exit code: 2 if the scope is bad, a tool check fails, the inputs are not
those of the definitions, or a config file is above the work folder (no
report); 1 if the report has a schema error (no report), or if it does not
have exactly one result for each benchmark of its scope and each tool, and
the inputs of the definitions.
A result that is not `valid` does not change the exit code. This command
does not compare the statuses with a baseline; `bench check --baseline`
does.

`sqll-harness bench merge [--expect MATRIX_JSON] REPORT...` merges the
reports of the shards of one run, as `sqll-harness merge` does for S1. It
fails (exit code 2) if a report has a schema error or is not complete, if a
shard is missing or in two reports, if 2 reports have a different sqlfluff
ref, harness, profile, scope (other than the shard), tool record, or input
record, or if the shard count is not the `shards` of `--expect`
(`{"shards": N}`, as `ci/bench-matrix.json`).
`sqll-harness bench check REPORT [--baseline FILE]... [--full]` runs the
schema and completeness checks (exit code 1 on an error). With
`--baseline` (repeat it for each baseline), it also fails (exit code 1) if
a FILE is not a full baseline (see "Benchmark baseline"), if 2 FILEs have
the same group or other tool records, or if the stable data of REPORT is
not that of the FILEs: the sqlfluff ref, the version and settings of each tool, the record
of each input (`sha256`, `bytes`, `lines`), and for each result its
benchmark and status (and its `work`, if both are `valid`). A tool, input,
or result that FILE does not have is an error. With `--full`, a result of
FILE that REPORT does not have, or another profile, is also an error (a
full run). It does not compare timings, reasons, or the machine. Exit code
2 if a file cannot be read, or for `--full` with no `--baseline`.

`sqll-harness bench g3 REPORT [--reasons FILE]` is the G3 check of the
templater benchmarks ([bench.md](bench.md), "Templater benchmarks"): for
each templater benchmark where sqll is not `unsupported`, sqll must be
`valid`, faster than sqlfluff, and not slower than sqruff (noise limit of
`bench compare`; at least 1.18 for a result with fewer than 3 timed runs)
unless FILE (default `results/S6/bench-slower.txt`, the format of
`known_failures/`, a reason for each id) has the benchmark. It also fails
if FILE has a benchmark that is not a templater benchmark, or a benchmark
of REPORT for which sqll has no `valid` result. Exit code 1 on a failure,
2 if a file cannot be read or FILE is not valid.

`scripts/bench [ARGS]` is the one command of the S2 exit: the preflight,
`scripts/setup`, `scripts/build-sqll`, `sqll-harness tools`
(`out/tools.json`),
`scripts/check-submodule`, `sqll-harness bench inputs` (an early check of
the inputs; `bench run` builds and checks them again), `sqll-harness bench
run ARGS`, and
`scripts/check-submodule` again. The exit code is not 0 if a step fails.

### Benchmarks in CI

| Job | When | Command | Artifact |
|---|---|---|---|
| `bench-smoke` | each full run (pull request with a code change, push to main, `workflow_dispatch`), after `build` | `bench run --profile smoke --out out/bench.json`, then `bench check out/bench.json --baseline results/s2/baseline.json --baseline results/S6/bench-baseline.json` and `bench g3 out/bench.json` | `bench-smoke` |
| `bench-full` | push to main, `workflow_dispatch`, after `build` | `bench run --profile full --shard K/N`, one job for each shard of `ci/bench-matrix.json` (`ci/bench_matrix.py`) | `bench-shard-K-of-N` |
| `bench-merge` | after all `bench-full` jobs pass | `bench merge --expect ci/bench-matrix.json`, then `bench check out/bench.json --baseline results/s2/baseline.json --baseline results/S6/bench-baseline.json --full` and `bench g3 out/bench.json` | `bench-full` (`out/bench.json`) |

Each job runs in the CI image. `bench-smoke` and `bench-full` run sqll
with the binary of the `sqll-build` artifact, and `scripts/check-submodule`
after the benchmarks. No job compares timings
("Noise control" in [bench.md](bench.md)). `ci/bench-matrix.json` has 7
shards (5 or 6 dialects and templater groups each).

Job timeouts (measured on the CI runners, runs 39358966536, 39374292833,
and 39374294152): the smoke benchmark step took 146 to 260 s (timeout 20
min); a shard took 512 to 1105 s (timeout 90 min); the merge took 1 s
(timeout 10 min). The margin is for slower runners and for runs that stop
at the 120 s run timeout. With the templater groups (run 46586095418): the
smoke benchmark step took 346 s. Each shard of the full run gets 1 or 2
templater groups: 170 to 359 s more for the samples of a shard (the sum
of the samples of these groups in `results/S6/bench-baseline.json`).

Local copies: `scripts/verify` runs the `bench-smoke` job.
`scripts/verify --full-bench` also runs `bench-full` and `bench-merge`: all
shards in one report, `out/bench-full.json`, and its baseline check.
`scripts/bench` with no arguments runs the same full benchmark to
`out/bench.json`.

## Benchmark baseline: `results/s2/baseline.json`

The templater benchmarks have their own baseline,
`results/S6/bench-baseline.json` ([bench.md](bench.md), "Templater
benchmarks"); `tests/test_bench_templaters.py` checks it, and
`tests/test_s6_bench.py` checks its tables in `status/S6.md`
(`scripts/s6/bench_tables.py` writes them). The rules below apply to each baseline, with "all
benchmarks of one family" (the dialects or the templater groups) in place
of "all benchmarks".

The S2 baseline is the `out/bench.json` of `scripts/bench --profile full`
(all tools, all 280 benchmarks) from a controlled run ([bench.md](bench.md),
"Baseline"). That run was before the templater benchmarks; now
`scripts/bench --profile full --family dialects` gives its scope.
`sqll_harness/bench/baseline.py` has the checks:
`recorded()` refuses a file with a schema error, another profile or
sqlfluff ref, a worktree with changes, a missing result or input, or a
scope that is not all tools of the registry on all benchmarks of the
definitions; `drift()` is the stable data check of `bench check
--baseline`. The `bench-smoke` job and `scripts/verify` run it on each
smoke run; the `bench-merge` job and `scripts/verify --full-bench` run it
with `--full` on each full run (`missing()`: the report must have the
profile and each result of the baseline).
`harness/tests/test_bench_baseline.py` checks the recorded file, the drift
check, and that the S2 tables of `status/S2.md` are those of the file.

A new tool or a new tool version makes the CI check fail until each
baseline is recorded again (the baselines of a check must have the same
tool records). Do one controlled run for each family: `scripts/bench
--profile full --family dialects`, and copy its `out/bench.json` to
`results/s2/baseline.json`; then `scripts/bench --profile full --family
templaters`, and copy its `out/bench.json` to
`results/S6/bench-baseline.json`. Then update `status/S2.md` and the tables
of `status/S6.md` (`scripts/s6/bench_tables.py`). A run with no `--family`
and no `--dialect` has each dialect and each templater group in one report:
it is the full run of CI, and `recorded()` refuses it as a baseline
(`tests/test_bench_templaters.py`). The record of sqll
(the version: crate version and table manifest hash; the settings) does
not change for each commit (`tests/test_sqll_bench.py`). A change to the
generated dialect tables changes the manifest hash, thus the sqll version,
and needs a new controlled run of each baseline.

## Benchmark compare

```sh
sqll-harness bench compare BASE NEW       # writes out/bench-compare.json
sqll-harness bench compare NEW --tool sqlfluff --tool sqruff
# Back to back: the tools run in turn for each benchmark.
scripts/bench --tool sqll --tool sqlfluff --command start --command parse
sqll-harness bench compare out/bench.json --tool sqll --tool sqlfluff
```

`sqll-harness bench compare [BASE] NEW [--tool T] [--out FILE]` compares
2 benchmark reports (G3.6) with the noise limit of [bench.md](bench.md)
("Slowdowns"), and the tools of NEW (G3.4, G3.5). `--tool` (can repeat;
default: all tools of the reports, sorted) sets the compared tools. With
only NEW, it compares only the tools of NEW. It prints a summary and
writes the output (default `out/bench-compare.json`). With 2 or more tools
in NEW, it also prints the table of these tools (`table`): the first
`--tool` is the reference of each ratio.

Exit code: 2, with no output (it deletes an old `--out` file), if a report
has a schema error or is not complete for its scope, if no report has a
`--tool`, or if an input of the 2 reports has a different record (`sha256`,
`bytes`, `lines`) or a compared tool has different settings. 1 if a
benchmark is `slower` or a `failure`. Else 0. A different tool version,
sqlfluff ref, profile, or machine, a worktree with changes, or a report
with 1 timed run for each benchmark (`smoke`) gives a warning.

```json
{
  "kind": "sqll-bench-compare",
  "format": 2,
  "base": {"path": "", "commit": "", "clean": true, "profile": "",
           "machine": {}},
  "new": {"path": "", "commit": "", "clean": true, "profile": "",
          "machine": {}},
  "noise": {"wall_pct": 0.25, "cpu_pct": 0.1, "k": 3.0,
            "min_diff_s": 0.005},
  "tools": {"<tool>": {"base": "<version>", "new": "<version>"}},
  "warnings": [""],
  "benchmarks": [{"id": "", "tool": "", "base_status": "", "new_status": "",
                  "reason": "",
                  "change": "slower|faster|same|failure|status|not_valid",
                  "wall": {"base": 0.0, "new": 0.0, "ratio": 0.0,
                           "limit": 0.0, "change": "slower|faster|same"},
                  "cpu": {}}],
  "only_base": [{"id": "", "tool": ""}],
  "only_new": [{"id": "", "tool": ""}],
  "totals": {"<tool>": {"benchmarks": 0, "wall_s": [0.0, 0.0],
                        "cpu_s": [0.0, 0.0], "wall_ratio": 0.0,
                        "cpu_ratio": 0.0}},
  "tool_totals": {"tools": [], "benchmarks": 0,
                  "excluded": [{"id": "", "statuses": {"<tool>": ""}}],
                  "wall_s": {"<tool>": 0.0}, "cpu_s": {"<tool>": 0.0},
                  "pairs": [{"tools": ["<a>", "<b>"], "wall_ratio": 0.0,
                             "cpu_ratio": 0.0, "first_slower": 0,
                             "first_faster": 0}]},
  "table": {"tools": ["<first>", "<tool>"],
            "benchmarks": [{"id": "", "group": "",
                            "wall_s": {"<first>": 0.0, "<tool>": 0.0},
                            "ratio": {"<tool>": 0.0}, "faster": "<tool>"}],
            "groups": [{"group": "", "benchmarks": 0,
                        "wall_s": {"<first>": 0.0, "<tool>": 0.0},
                        "ratio": {"<tool>": {"total": 0.0, "min": 0.0,
                                             "median": 0.0, "max": 0.0}},
                        "faster": {"<first>": 0, "<tool>": 0}}],
            "total": {"group": "total", "benchmarks": 0,
                      "wall_s": {"<first>": 0.0, "<tool>": 0.0},
                      "ratio": {"<tool>": {"total": 0.0, "min": 0.0,
                                           "median": 0.0, "max": 0.0}},
                      "faster": {"<first>": 0, "<tool>": 0}},
            "left_out": [{"id": "", "tool": "", "status": ""}]},
  "counts": {"compared": 0, "slower": 0, "faster": 0, "same": 0,
             "failure": 0, "status": 0, "not_valid": 0},
  "ok": true
}
```

- `base`: null with only NEW; then `benchmarks`, `only_base`, `only_new`,
  and `totals` are empty. A version is null if the report has no such tool.
- `benchmarks`: one entry for each benchmark and compared tool that both
  reports have, sorted by id and tool. `reason` is that of NEW.
- `wall` and `cpu` (the median wall and CPU times): only if both results
  are `valid`, else null. `ratio` is NEW / BASE. A metric is `slower` if
  `ratio` > 1 + `limit`, and `faster` if `ratio` < 1 / (1 + `limit`). If the
  BASE median is 0, `ratio` and `limit` are null, and the metric is `slower`
  only if it is more than `min_diff_s` slower.
- `change` of a benchmark: `slower` if a metric is slower, else `faster` if
  a metric is faster, else `same`. `failure`: `valid` in BASE, not `valid`
  in NEW. `status`: another status change. `not_valid`: the same status,
  not `valid`.
- `only_base`, `only_new`: results of a compared tool in one report only
  (for example a new tool, or a smaller scope). They are not compared.
- `totals`: for each tool in both reports, the sums of the medians
  (`[BASE, NEW]`) over the benchmarks where the tool is `valid` in both.
  A ratio is NEW / BASE (null if BASE is 0).
- `tool_totals`: the compared tools of NEW. The sums use only the
  benchmarks where each of these tools is `valid` (`benchmarks`).
  `excluded` gives the other benchmarks, with the status of each tool that
  has a result. A pair ratio is the sum of the first tool divided by the
  sum of the second. `first_slower` and `first_faster` count the
  benchmarks where the median wall time of the first tool is more or less
  than that of the second. Thus all tools have the same benchmarks; the
  `pairs` of a report use the benchmarks where 2 tools are `valid`.
- `table` (format 2): the compared tools of NEW, in the order of `--tool`
  (null with fewer than 2 tools). `benchmarks` has one row for each
  benchmark where each of these tools is `valid`, sorted by command, size,
  and id: the median wall time of each tool, the ratio of each other tool
  to the first tool (tool / first; null if the first is 0), and the
  `faster` tool (the smallest median; null for a tie). `groups` gives the
  subtotals of each command and size (`start`, `parse/small`, ...), and
  `total` those of all rows: the sums of the medians, for each other tool
  the ratio of the sums (`total`) and the min, median, and max of the
  ratios of the rows, and for each tool the count of rows where it is
  `faster`. The `total` row uses the same benchmarks and sums as
  `tool_totals`. `left_out` gives each tool that is not
  `valid` on a benchmark that has no row, with its status (null: no
  result).
- `ok`: no `slower` and no `failure` (exit code 0).
