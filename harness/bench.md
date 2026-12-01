# S2 benchmark design

The S2 benchmarks (STONES.md S2; CONSTITUTION.md G3, G4.4), tasks T2 to
T8. "Measured" facts: runs of the `scripts/setup` tools on 2026-10-19 (4
CPUs); PR #12 has the commands and the output.

## Benchmarks

| Id | Command and input |
|---|---|
| `start/<dialect>` | `parse` of `SELECT 1;` with the dialect set |
| `<parse\|lint\|fix>/<dialect>/<small\|medium\|large>` | the command on the built input |

`<dialect>`: each of the 28 dialect folders of the pinned fixtures (280
benchmarks for each tool). The templater benchmarks (117 for each tool)
have a templater group in place of the dialect: see "Templater
benchmarks". Reason: STONES.md asks for 3 sizes of each
command for each dialect; start time does not depend on the input size.
`start` includes the config and dialect load, because a user feels it
(G3.1).

## Inputs

Source: `test/fixtures/dialects/<dialect>/*.sql` of the submodule (sqlfluff
4.4.0, MIT, THIRD_PARTY.md), read in place. The harness builds each input at
run time; the repository has no copy. External corpora are S9.

**Selection.** A file is used only if it has its `.yml` tree and:

1. The tree has no `unparsable` node (measured: no file has one).
2. It has no in-file config line (`-- sqlfluff`), because all tools get the
   same settings (measured: 1 file, `clickhouse/create_user.sql`).
3. The sqlfluff test gives it no config override (`ansi/expression_recursion`,
   `DEEP_PARSE_DEPTH_OVERRIDES`).
4. It is not in the frozen list `sqll_harness/bench/exclusions.txt` (a
   reason for each file): the 139 dialect cases with `unparsable segment` in
   `known_failures/sqruff.txt` (sqlfluff and `sqlfluff[rs]` have none), and
   `ansi/bracket_in_comment` ("Join"). A new tool does not change the list.
5. The tree has a leaf. Measured: 3 files have none (`ansi/comments`,
   `ansi/empty_file`, `sqlite/block_comment_end_of_input`). The last is an
   unclosed comment: without this rule, 86% of sqlite large is comment.

Measured: 2161 of 2306 files remain. Reason: one unparsable file makes the
input invalid for a tool; S3 needs valid sqruff timings. Bias: the inputs
are SQL that sqruff parses (soql: unsupported, kept).

**Join.** The builder adds a missing new line. If the last tree leaf is not
a terminator (`statement_terminator`, `function_script_terminator`, or
`slash`), it adds `;` and a new line. Measured:

- Plain concatenation of ansi files (16374 bytes): `sqlfluff parse` gives 1
  unparsable node of 13977 bytes. Joined ansi large: none.
- `;` after a `/` line is unparsable for all 3 tools (exasol, oracle).
- `ansi/bracket_in_comment` with `;` added (`)` on its own line in a block
  comment): only `sqlfluff[rs]` gives an unparsable `;`. On one line, no
  tool does. The fixture has no `;`, so S1 passes.

**Fill.** Targets: small 1024, medium 4096, large 16384 bytes. In sorted
path order, the builder adds each file that keeps the input at or below the
target. It does this again until a pass adds no file. Thus files repeat in
34 of 84 inputs: each input whose target is more than the bytes of all used
files of its dialect, and some others. Measured sizes: small 985 to 1024,
medium 4017 to 4096, large 16350 to 16383 bytes.
Large is below the 20000-byte default skip limit of sqlfluff and sqruff;
larger inputs make a full run too long ("Time budget"). The definitions
(`definitions.json`, same folder) store for each input its bytes, lines,
and sha256, and the sqlfluff reference (G1): the rule codes of `lint`,
and if `fix` changes the file. `sqll-harness bench reference` makes it with
the sqlfluff adapter; each run must pass the checks of "Validity".

## Settings

All tools get the same settings, in the sqlfluff config structure: the
dialect, `templater = raw`, `rules = all` (the sqlfluff default), and
`large_file_skip_byte_limit = 0` and `large_file_skip_char_limit = 0` (no
size limit). The S1 adapters translate them (`sqlfluff[rs]`: also
`use_rust_parser` and `use_rust_rules`; sqruff: one `.sqruff` file). An
unsupported setting gives the status `unsupported`. Reason: the same input
and work for each tool (G3.3).

Measured on 24575 bytes of ansi with the default limit (20000 bytes), all
with exit code 0: sqlfluff `parse` and `lint` give `[]`, `fix` changes
nothing (log: `over the limit`); sqruff `lint` gives `{}` (no log), `fix`
logs `SKIP`, `parse` has no limit.

## Validity

A timing is valid only if the warmup run passes the check of its command,
and each timed run has the exit code of the warmup run:

- All: no crash, traceback, or panic; no size-limit skip message; no
  unknown-rule message; no `CRITICAL` log; no timeout (120 s; see "Time
  budget"). `sqlfluff[rs]`: no message that it used the Python parser.
- `parse`: exit code 0, a tree with no unparsable segment, and the text of
  its leaves is the input (measured: true for each tool on each of the 84
  inputs that it parses with exit code 0).
- `lint` and `fix`: the `parse` check of the same tool on the same input
  passes; the output has no parse error (`PRS`, `Unparsable section`). If
  no run checked the `parse` (or for `fix`, the `lint`) of the input, the
  check does one run of it, not timed.
- `lint`: exit code 0 or 1, a result for the input file, and the set of
  rule codes of the sqlfluff reference.
- `fix`: exit code 0 or 1, no `CRITICAL` log, a fresh copy of the input for
  each run. The `lint` check passes. The file changes if, and only if, it
  changes in the reference.

Else the status is `invalid`, `unsupported`, or `error`, with a reason. No
comparison or total uses its samples. Reasons (measured): the skips above
have exit code 0. sqruff `lint` has `--parsing-errors` (as in S1): without
it, an unparsable input gives exit code 0 and an empty result. A setting
that a tool ignores gives less work. On ansi large, sqlfluff `lint` gives
661 violations in 5.4 s; with `rules = LT01`, 85 in 1.9 s; with an unknown
rule, only a warning, exit code 0, no violations. Limit: the `parse`,
`lint`, and `fix` checks do not prove the same tree, violations, or fixes;
S1 parity measures that.

Measured valid results (of 28 `start` and 84 for each command): sqlfluff
and `sqlfluff[rs]` all; sqruff 27 `start`, 81 `parse`, 55 `lint`, 53
`fix`. Causes for sqruff: soql is `unsupported` (`unsupported: dialect
soql`; the adapter refuses the dialect, thus sqruff does not run); rule
panics, exit code 1 (mysql large, oracle medium and large, `fix` of tsql
large); `fix` of ansi large did not stop in 120 s (timeout); 23 inputs
have rule codes that are not those of sqlfluff (S1 rule differences). The
inputs stay the same. G3: an invalid or missing result of the tool under
test fails its comparison; skip a pair only if the other tool is invalid.
A total uses the same pairs for both tools.

## Time budget

Wall time of one run, median of the 28 dialects (measured):

| Command | Size | sqlfluff | `sqlfluff[rs]` | sqruff |
|---|---|---|---|---|
| start | | 0.52 s | 0.48 s | 0.020 s |
| parse | large | 1.32 s | 0.81 s | 0.080 s |
| lint | large | 3.80 s | 3.41 s | 0.36 s |
| fix | large | 13.3 s | 13.3 s | 1.21 s |

Slowest valid run: `sqlfluff[rs] fix` of ansi large, 33.7 s. On 18431
bytes of ansi, sqlfluff took 1.87 s (`parse`), 6.92 s (`lint`), and 41.7 s
(`fix`). One serial run of all 840 benchmarks took 1626 s (with the
timeout); `start` and `small` took 141 s. Thus a full run (1 warmup, at
least 3 timed runs) takes about 2 hours, and the time budget of
"Measurement" adds less than 28 min.

## Measurement

A Python timer in the harness (`sqll_harness/bench/timer.py`:
`subprocess`, `os.wait4`) gives wall time, user and system CPU time, and
max RSS. A prepare step (for `fix`: a fresh copy of the input) runs before
each run, outside the timed part. Each benchmark has 1 warmup run (the
validity run), then timed runs:

- `full`: at least 3 and at most 20 timed runs. Between these limits, it
  does more runs while their wall time is less than 2 s in total. Thus the
  budget adds less than 2 s to each of the 840 series (a benchmark and
  a tool).
- `smoke`: 1 timed run.

Statistics of the timed runs (not the warmup run): n, median, min, max, and
MAD of wall and CPU (user and system) time. The report records the timer
overhead: `/bin/true`, 10 runs (measured: median 1.4 ms). Not hyperfine:
one more binary to pin, and it does not examine the output of each run.

## Noise control

- The baseline is a controlled run: the CI image in docker on one
  machine, serial, no other load.
- The tools run in turn for each repeat, so drift has the same effect on
  each tool. Comparisons use ratios between tools of the same run.
- CI gates only on data that does not change between runs (ids, input
  hashes, tool versions, settings, statuses), not on timings of shared
  runners.

## Report

`out/bench.json`; `harness/README.md` has the schema. Top level: `kind`,
`format`, `sqlfluff_ref`, `harness` (commit), `profile`, `policy`,
`machine`, `timer`, `scope`, `tools` (version, settings), `inputs` (bytes,
lines, sha256), `results`, `totals`, `pairs`, `parts` (the shards of a
merged report). One result for each benchmark and tool: `id`, `command`,
`dialect`, `size`, `input`, `tool`, `status`, `reason`, `runs`, `work`
(`lint`: violation count and rule codes; `fix`: if the file changed, and
its sha256), `samples` (wall, CPU, max RSS, exit code), `stats` (only if
`valid`), and `ratio` (to `sqlfluff` on the same benchmark; only if both
are `valid`).

## Baseline

`results/s2/baseline.json` is the report of one controlled run of
`scripts/bench --profile full`, as recorded (the machine record and the
harness commit are in it). CI compares the stable data of each smoke run
and each full run with it, fail closed (`sqll-harness bench check
--baseline`; for a full run also `--full`: each result of the baseline
must be in the report): the sqlfluff ref, the tool versions and settings,
the input records, and the status of each result (and the `work` of a
result that is `valid` in both). Not the timings, reasons, or machine. A
new tool or tool version needs a new baseline. sqll joined in S3 T13; the
baseline of S3 T20 has the final S3 sqll (the S3 exit record,
`docs/decisions/s3-exit.md`). `status/S2.md` has the facts of its run.

Controlled run of the S2 exit (2026-10-20; now
`results/s3/phase-a/s2-baseline.json`): the CI image, built from
`ci/Dockerfile` on the local machine (4 CPUs, no other load), one
container, serial. The
egress proxy of that machine blocks `deb.debian.org` and the registry
blobs, so the build used `PYTHON_IMAGE` `python:3.13.16-trixie` (the same
Python, with git and gcc, thus no apt step) and the proxy CA. The tools
have the pinned versions (`sqll-harness tools` passes). The run of S3 T13
(2026-10-30) used the same build method, but a new image
(`sqll-ci:c70a02195bc651c4bf38`, with the Rust toolchain of S3 T11). A first
container with network
built sqll (`scripts/build-sqll`: cargo gets the crates); then the run
had no network (`CARGO_NET_OFFLINE=true`, the same cargo registry). The
run of S3 T20 used the same image and method on a fresh clone of main.

The templater benchmarks have their own baseline,
`results/S6/bench-baseline.json` ("Templater benchmarks"). A check gives
each baseline (`--baseline` repeats). Each baseline is a full run of all
tools on one family of the definitions: the dialects, or the templater
groups. The baselines must have the same sqlfluff ref and tool records, and
no group in 2 of them. `scripts/bench --profile full --family dialects` and
`scripts/bench --profile full --family templaters` are the runs of the 2
families. A run with no `--family` and no `--dialect` has the 2 families in
one report, so it is not a baseline. A new tool version needs a new run of
each baseline.

## Add a tool

The definitions have no tool entry; they store the reference data of the
pinned sqlfluff. A tool is a benchmark adapter (`BenchAdapter`: config
file, command lines, env, and the readers of its tree and lint output) and
a registry entry (`sqll_harness/bench/registry.py`). The validity checks
are the same for each tool. Proof: through the registry, a test-double tool
runs all 280 dialect benchmarks and the 117 templater benchmarks
("Templater benchmarks"), valid, and the definitions do not change.

sqll (S3 T13, `bench/sqll.py`) joined with no change to the definitions.
It has the commands of the sqlfluff adapter (S3b C14). `lint` and `fix`
run only if sqll has each rule that the settings of the benchmark select
(`sqll rules`).
The settings select all rules (`rules = all`) and sqll has 3 until S5, so
`lint` and `fix` are `unsupported: rule ...` with no run
(`unsupported_command`); the baseline statuses do not change. Thus G3.4
and G3.5 for lint and fix, and the G3.5 total, are for later stones. sqll
has the settings of all tools. A fake sqll binary runs all 280 dialect
benchmarks through the registry, and each of the 117 templater benchmarks
is `unsupported` with no run (`tests/test_sqll_bench.py`).

## CI and slowdowns

- Pull request (not documents only): the smoke profile (`start` and
  `small`, the validity run and 1 timed run; a valid result needs stats).
  Its stable data ("Noise control") must be equal to the baselines
  ("Baseline"). Then the G3 check of the templater benchmarks
  ("Templater benchmarks").
- Push to main and `workflow_dispatch`: the full profile, sharded by
  dialect and templater group. The merged report goes to an artifact. Its
  stable data must be equal to the baselines, with each result of them.
  Then the G3 check of the templater benchmarks.
- `scripts/verify` runs the smoke profile; the drift test covers the new
  CI steps. `scripts/verify --full-bench` also runs the full profile (one
  report, no shards) and its baseline check.
- CI does not run `sqll-harness bench compare` ("Slowdowns").
- `scripts/bench` writes the full report for the 3 tools in one command
  (the S2 exit). G4.4 (all tests and benchmarks in one command):
  `scripts/verify --full-bench`.

## Slowdowns

`sqll-harness bench compare BASE NEW` (G3.6; output and exit codes in
`harness/README.md`, "Benchmark compare") compares each benchmark and tool
that both reports have. For the median wall time and the median CPU time,
the ratio is NEW / BASE. A metric is slower if its ratio is more than 1 +
the noise limit. The limit is the largest of: 25% for wall time and 10% for
CPU time; 3 times the sum of the relative MADs (MAD / median) of the 2
results; and 5 ms divided by the BASE median. A benchmark is slower if a
metric is slower. PROCESS.md (rule 8): the pull request body must give the
reason.

Measured (2026-10-20, full profile, postgres and tsql, 3 runs of the same
commit, serial, compared in 3 pairs): the wall time ratios were 0.82 to
1.22, the CPU time ratios 0.90 to 1.09. With the limit, no benchmark is
slower. With 10% for both, 1 to 3 of 57 were slower in each pair. The
smoke profile (1 timed run) is not usable: 2 smoke runs in sequence gave
wall time ratios 0.46 to 2.18, and 23 of 336 benchmarks slower. Thus
compare 2 `full` reports from the same machine ("Noise control"); compare
gives a warning for a report with 1 timed run.

- It refuses (exit code 2) reports with a different input (`sha256`) or
  different settings of a compared tool. A different tool version gives
  only a warning: a new version of the tool under test is what it
  measures.
- A change from `valid` to another status is a failure (exit code 1).
  Other status changes are listed.
- It also compares the tools of NEW (G3.4, G3.5). The totals use only
  the benchmarks that are valid for all compared tools.

## Back-to-back comparison

To compare tools back to back, run them in one report: for each
benchmark, the tools do their timed runs in turn. Then compare the tools
of that report:

```sh
scripts/bench --tool sqll --tool sqlfluff --command start --command parse
sqll-harness bench compare out/bench.json --tool sqll --tool sqlfluff
```

The table gives, for each benchmark that is valid for all the tools, the
median wall time of each tool, the ratio to the first `--tool` (tool /
first), and the faster tool. The subtotals are by command and size: the
ratio of the sums, and the min, median, and max of the ratios. A note
gives the benchmarks that it leaves out, and why. On
`results/s2/baseline.json`, the table has 112 rows (sqll has only `start`
and `parse`), and the total ratio `sqlfluff/sqll` is the `wall_ratio` of
`tool_totals`.

## Speed check of a change

`scripts/speed-check` (Core track; G3.6) measures a change against its
base with the S2 method. Run it with the harness Python:

```sh
uv run --frozen --project harness python scripts/speed-check run --task C6 --scratch DIR
uv run --frozen --project harness python scripts/speed-check report --task C6 --check
```

`run` takes the machine lock (`flock /tmp/sqll-machine.lock`, or the lock
of a parent `flock`). HEAD is `--head` (default `HEAD`); BASE is `--base`
(default: the merge base of HEAD and `origin/main`). For each, it makes a
git worktree of the commit in the empty scratch folder `DIR` and builds sqll
with the `scripts/build-sqll` of that commit (on the host). Then one
container of the CI image (no network, serial, an idle machine) runs the
`start` and `parse` benchmarks of the full profile for `sqll` (HEAD),
`sqll-base` (BASE), sqlfluff, and sqruff. The tools run in turn for each
repeat. `sqll-base` is a registry entry with the adapter and settings of
sqll ([sqll.md](sqll.md), "Tool check"). A base binary from before the
config reader of sqll reads no config file (its `parse --help` has no
`--config`): `sqll-base` gives it the settings as options
(`legacy_options`). The speed check of the core exit record uses this
(`results/S3b/speed/C17.json`): its base is the exit head of the stone
that chose the base and made the sqll binary from it. The record and its
summary go to
`results/S3b/speed/<task>.json`:

- HEAD / BASE for each benchmark, with the noise limit of "Slowdowns", and
  the list of slower benchmarks. The pull request gives the reason for
  each (PROCESS.md, rule 8).
- G3.4 and G3.5: HEAD / sqlfluff and HEAD / sqruff for each pair of the
  run. sqlfluff runs in the check, so the pairs are of one machine and one
  session.

`report` makes the summary again from the committed record only;
`--check` fails if the file is not the new text
(`harness/tests/test_speed_check.py`). Exit codes: 0 if no benchmark is
slower and HEAD meets G3.4 and G3.5; 1 if not; 2 if there is no result
(a step fails, a binary is missing or stale, a tool is missing, or the
inputs, settings, versions, or sqlfluff and sqruff statuses are not those
of the definitions and `results/s2/baseline.json`).

Run time of one check (C5, `results/S3b/speed/C5.json`; BASE = HEAD =
main, a null change; 4 CPUs): 17 min. The 2 builds take 3 min each, and
the session takes 9 min. The result: 0 of 112 benchmarks slower, HEAD
faster than sqruff on 108 of 108 pairs and than sqlfluff on 112 of 112
pairs. sqruff has no `soql` dialect, so 4 benchmarks have no sqruff pair.

## Templater benchmarks

T10 (goal of the task: each templater benchmark measures sqlfluff, sqruff,
and sqll on the same input; sqll is faster than sqlfluff on each and not
slower than sqruff on any, and a slower benchmark has its reason) of S6
(templater parity: sqll passes 100% of the placeholder and Python
format-string templater fixtures that do not need a Python runtime).
Code: `sqll_harness/bench/templaters.py` and `gate.py`.

**Groups.** `tsql+placeholder-<param_style>` for each of the 12
`param_style` values of sqlfluff 4.4.0 (`KNOWN_STYLES`: `colon`,
`colon_optional_quotes`, `colon_nospaces`, `numeric_colon`, `pyformat`,
`dollar`, `dollar_surround`, `flyway_var`, `question_mark`,
`numeric_dollar`, `percent`, `ampersand`; sqruff 0.41.0 has each of them,
`test_sqruff_has_each_style`), and `tsql+python`. A group has `parse`,
`lint`, and `fix` of `small`, `medium`, and `large` (9 benchmarks), and no
`start`. The group is in the `dialect` field of a benchmark: the shards,
the scope, and `--dialect` use it as a dialect. The definitions keep the
117 templater benchmarks in `templater_benchmarks`, not in `benchmarks`
(the 280 dialect benchmarks), and their 39 inputs in `templated`, not in
`inputs` (the 85 inputs of the dialect benchmarks). Thus a script that
reads `benchmarks` or `inputs` gets the dialects only, for example the
tree checks of the `build` job (`scripts/s3/tree_guard.py`,
`scripts/s3b/tree_check.py`: the 84 parse inputs). `reference` has an
entry for each input of the 2 families. `sqll-harness bench run` with no
`--dialect` and no `--family` runs each dialect and each group, and
`--family dialects` or `--family templaters` runs the groups of one family
("Baseline"); `plan()` with no dialect gives the dialects only, so the
speed checks of a change (`scripts/speed-check`, "Speed check of a
change") do not change.

**Inputs.** Source: the S2 inputs of tsql, made at run time from the tsql
fixtures (`test/fixtures/dialects/tsql/`, the `.sql` files and their
`.yml` parse trees) of sqlfluff 4.4.0 (commit `0348222a`, MIT). The
definitions give the source, the version, and the license (`source`, and
`sqlfluff_ref` for the commit), as THIRD_PARTY.md does. No fixture file
changes. Reasons for tsql: of the 28 dialects, only tsql, teradata, and
impala have inputs with no text that a `param_style` regex matches, and
of these 3, sqruff is valid on the most S2 benchmarks of tsql (9 of 10:
all but `fix/tsql/large`, a panic; teradata 8, impala 6). Each literal
leaf of the fixture tree (`numeric_literal`, `integer_literal`, `quoted_literal`)
becomes a placeholder if:

- its text is the same after each value conversion of the tools: a
  number of digits (with one optional decimal part), or a quoted text of
  printable ASCII with no `'"#;%{}\`, no space at the start or end; and
  `str(ast.literal_eval(text))` is the text, or `literal_eval` refuses it;
- the character before and after it is white space, one of `(),;=<>+-*/`,
  or the start or end of the file.

Placeholder `i` (from 1) is `:p<i>`, `%(p<i>)s`, `$p<i>`, `?`, `$<i>`, and
so on (`FORMS`); in the python group it is `{p<i>}` (`'{p<i>}'` in a
quoted literal), and each other brace is doubled. The settings give each
placeholder the text that it replaced. Thus the templated text is the
tsql input, byte for byte: the builder checks this with the replacement
of sqlfluff (the `KNOWN_STYLES` regex, or `str.format` with the values of
`literal_eval`), and stops if a regex finds other text. Placeholders:
10 (`small`), 36 (`medium`), 99 (`large`). The definitions store, for each
templater input, its record (`bytes`, `lines`, `sha256`), its base input,
the placeholder count, and the sha256 of its settings (`templated`);
`bench inputs` writes the settings next to the input
(`<input>.settings.json`). A changed settings file gives `error`.

**Settings and validity.** Each tool gets the settings of "Settings", with
`core.templater` and the templater section of the input (sqruff: its
`[sqruff:templater:...]` sections). The `parse` check compares the leaves
of the tree with the templated text, not the source. The `lint` and `fix`
checks are those of "Validity", with the sqlfluff reference of the
templater input (`bench reference`). `test_bench_templaters.py` checks
that each tool gets the same input and settings.

**sqll.** Until sqll has a templater, it fails closed on the settings. The
adapter runs `sqll parse` on `SELECT 1` with the settings of the benchmark
(a probe, not timed). If sqll fails closed, each command is `unsupported:
templater <name> (<S6 tasks>): <item of sqll>`, with no run and no time.
The S6 tasks that remove it: T6 (sqll passes the 26 placeholder cases)
for the placeholder groups, and T8 (sqll passes the 24 black-box python
nodes that give a templated file) for the python group; `lint` and `fix`
also name T13 (lint and fix use the templater of the config). When sqll
has the templater, the benchmarks run with no harness change; the status
change fails the baseline check until a new templater baseline is
recorded. `lint` and `fix` also need each rule of the settings ("Add a
tool").

**G3 check.** `sqll-harness bench g3 REPORT [--reasons FILE]` (CI:
`bench-smoke` and `bench-merge`). For each templater benchmark where sqll
is not `unsupported`: sqll must be `valid`; its median wall time must be
less than that of sqlfluff (G3.4); and it must not be slower than sqruff
by more than the noise limit of "Slowdowns" (G3.5), unless
`results/S6/bench-slower.txt` gives a reason for the benchmark (G3.6). A
comparison with a tool that is not `valid` is skipped. The limit of a
comparison where a result has fewer than 3 timed runs (the smoke profile
has 1) is at least 1.18: sqll fails if its time is more than 2.18 times
that of sqruff. This is the largest ratio that 2 smoke runs of the same
tools gave ("Slowdowns"); the full run on main uses the limit of
"Slowdowns" with no change. Reason: a check in CI must not fail from the
noise of 1 run on a shared runner ("Noise control"). It fails if the
report has no templater result of sqll, if the file has a reason for a
benchmark that is not a templater benchmark, or if the file has a reason
for a benchmark of the report that sqll does not run with a `valid`
result (it has no sqll time, so the reason is false). A reason for a
benchmark where sqll is not slower in the report gives a note. Exit code
1 on a failure, 2 if a file cannot be read or the reasons file is not
valid.

**Baseline.** `results/S6/bench-baseline.json`: a controlled run of the
117 templater benchmarks of the 4 tools (`status/S6.md` has the facts of
the run and the tables).
