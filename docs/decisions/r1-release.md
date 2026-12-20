# R1 decision: the first usable release

Status: written on 2026-11-30 in T1 (goal of the task: the stone, the
track, the status file, and the design record of R1 are recorded and
tested) of R1 (first usable release: a released, installable sqll binary
that the human owner can run on real SQL projects now, and a release
process for each later version). Plan, tasks, and start data:
[status/R1.md](../../status/R1.md). In this record, "this stone" is R1
and "this track" is the track release (the track that does R1).

Each item has its options, its data, and its choice. The choices are
dated 2026-11-30 and are made under the standing delegation of the human
owner (CONSTITUTION.md, section 5): the orchestrator gave the items and
the expected choices in the task text of T1 (goal above), and the merge of
this record after an independent review is the decision. No choice
weakens a goal (G1 to G4) or an exit rule. The human owner approved GitHub
Releases of sqll on 2026-11-30 (STATUS.md). A package registry (crates.io,
PyPI, Homebrew, and others) still needs the human owner; no item here
publishes to a registry.

Names in this record and their goals (AGENTS.md, "Names"). In the prose,
a name in parentheses after a reason (for example "until S6") refers to
this table.

| Name | Goal |
|---|---|
| S4 | Parser parity: sqll passes 100% of the dialect parse fixtures with an exact tree match |
| S5 | Rule parity: sqll passes 100% of the rule fixtures, lint and fix; cases that need the Jinja templater move to the Jinja templater stone |
| S5 T8 | The task of S5 for `noqa` comments; goal of the task: sqll applies each `noqa` comment as sqlfluff does |
| S6 | Templater parity: sqll passes 100% of the placeholder and Python format-string templater fixtures that do not need a Python runtime |
| S7 | CLI and config parity: the sqlfluff CLI, config, and Python rule tests as black-box cases; sqll passes 100% of the converted cases; cases that need the Jinja templater move to the Jinja templater stone |
| S9 | External corpus: large, complex SQL files from public sources, with their source and license; the report shows parse success and speed for each file, for each tool |
| S11 | Jinja templater: the last stone; decision of the human owner (2026-11-07): do not write a Jinja engine in sqll; decide with data how sqll supports Jinja; sqll passes 100% of the Jinja cases that the decision keeps, and the code generation stone supports Jinja if kept; each other Jinja case is in a known-failure list with its reason |
| T3 | The task of R1 for the lenient rule selection; goal of the task: in the default mode, the default config `rules = all` lints with the rules that sqll has and names each other selected rule; the strict mode does not change; goal of its stone: the goal of R1 at the top of this record |
| T4 | The task of R1 for the per-file skips; goal of the task: in the default mode, each file with a skip reason of item 2 is skipped with its message on stderr and its record in the machine-readable fields, each other file is linted, and the exit code follows item 4; the strict mode does not change; goal of its stone: the goal of R1 at the top of this record |
| T12 | The task of R1 for the CI smoke tests on the built release binaries; goal of the task: each binary of a release and of a dry run passes the smoke tests on its own platform, and a failed test stops the release; goal of its stone: the goal of R1 at the top of this record |
| G1 | Lint parity with sqlfluff: sqll does all that the pinned sqlfluff version does (dialects, rules, fixes, configuration, templaters), except Python plugins and features that need a Python runtime. Only the human owner approves each version change (the standing delegation keeps it). Parity is the percentage of sqlfluff test cases that sqll passes through a binary. The same harness runs sqlfluff, sqruff, and sqll |
| G3 | Speed: each command, start time included, is as fast as reasonably possible and has a benchmark that measures sqlfluff, sqruff, and sqll on the same input. sqll is faster than sqlfluff on each benchmark, not slower than sqruff on any benchmark, and faster than sqruff on the total of all benchmarks. A change that makes a benchmark slower gives the reason. Correctness is more important than speed: do not make a result wrong to make it fast |
| G4 | Verification first: each behavior has an automated test; tests come from external sources (sqlfluff first, then large, complex public SQL files); external test data has its source, version, and license, and does not change to make a test pass; one command runs all tests and benchmarks, and the output is machine-readable; each known failure is in a list |

## Data

The start data is in [status/R1.md](../../status/R1.md), "Start data",
with the command of each line. In short (main `821a799`):

- sqll has 3 of the 79 rules of sqlfluff 4.4.0 (CP01, CP03, CP04). The
  default config `rules = all` selects 76 rules that sqll does not have,
  and `sqll lint` stops with exit code 2. Thus sqll does nothing on a real
  project with the default config.
- 7 more fail-closed points stop a lint: a Jinja tag or an empty file
  (templater jinja), a `noqa` comment, an in-file config line, and the
  templaters placeholder, python, and dbt. One such file stops the lint of
  all files.
- sqll reads `.sqlfluff`, `pyproject.toml`, `setup.cfg`, and `tox.ini`.
- The dialect tables are 85 generated files, 58871770 bytes, made by the
  pinned sqlfluff generator (Python) at build time. They are not in git.
  Compressed: `gzip -9` 4421474 bytes, `xz -9` 2529252 bytes.
- `crates/sqll_cli/src/lint/mod.rs` uses `std::os::unix`, and
  `crates/sqll_cli/src/tty.rs` uses `libc::termios` and `/dev/tty`.
- The binary of `scripts/build-sqll` is 17313664 bytes, glibc, dynamic.
  The build takes 3 minutes 10 seconds on 4 CPUs.
- The repository has 0 tags and 0 releases.

## 1. The lenient default and the strict option

Options:

- A. Lenient by default. The strict mode is opt-in: the flag `--strict`
  or the environment variable `SQLL_STRICT=1`.
- B. Strict by default (as now). The lenient mode is opt-in (`--lenient`).
- C. Lenient only. No strict mode.

Data: with option B, a new user gets exit code 2 on each project with the
default config (start data), and must find an option before sqll does
anything. With option C, the harness cannot tell a sqll pass from a skip:
the parity numbers of G1 (goal in "Names") would become false.

Choice (2026-11-30, standing delegation): option A.

- `--strict` (on `lint`, `fix`, `parse`, and `rules`) or `SQLL_STRICT=1`
  gives the strict mode. The strict mode is the fail-closed behavior of
  main `821a799`, byte for byte (stdout, stderr, and exit code).
- `SQLL_STRICT` not set, empty, or `0`: the default (lenient) mode. Each
  other value: exit code 2 with `Error: SQLL_STRICT must be 1 or 0, not
  '<value>'.` (fail closed on an unknown value).
- The lenient mode changes only 3 things: (1) the rule selection (a
  selected rule that sqll does not have, or cannot run with its config,
  is not checked and is named; items 3 and 4); (2) the per-file skips
  (item 2); (3) a setting that changes only speed or verbosity (for
  example `core:processes`) gives a warning on stderr and sqll continues.
  The warning is in the lenient mode only. In the strict mode, such a
  setting stays an error with exit code 2, as on main `821a799` (real
  output: `processes = 2` in `.sqlfluff` and `sqll lint a.sql b.sql`
  gives `Error: unsupported: 2 processes. sqll lints one file at a time
  (processes 1).` and exit code 2). Each other fail-closed point (for
  example `--format sarif`) stays an error with exit code 2 in both
  modes. The task of the lenient rule selection
  lists each fail-closed point of `crates/sqll_cli/src` and `sqll_lint`
  with its mode behavior, with a test for each.
- The one harness place: `isolated_env` in
  `harness/sqll_harness/adapters/base.py` sets `SQLL_STRICT=1`. Each run
  of sqll by the harness uses it: the sqll adapter (`_run`), the
  benchmarks (`bench/sqll.py`), the case runner of the test conversion of S7
  (`s7_tests/runner.py`; S6 plans to run its cases with it), and the S9
  corpus run (through the benchmark registry). A test finds each subprocess call of the harness and the
  scripts that runs sqll and checks that its environment comes from
  `isolated_env`. sqlfluff and sqruff ignore the variable.

## 2. The per-file skip reasons

In the lenient mode, a file with one of these reasons is skipped. Each
other file is linted. In the strict mode, each reason stays an error with
exit code 2.

| Reason code | When | Until |
|---|---|---|
| `jinja` | The templater is jinja and the file has a Jinja delimiter (`{{`, `{%`, or `{#`) | S11 |
| `noqa` | The file has a comment with `noqa` | S5 T8 |
| `inline-config` | The file has an in-file config line (`-- sqlfluff` or `--sqlfluff`) | the sqll part of S7 |
| `templater` | The templater of the file is dbt (it needs a Python runtime: G1, never), placeholder, or python (until S6) | see "When" |
| `unsupported` | Each other fail-closed point that is about one file (for example a parse error with no position) | the owning stone |

An empty file with the templater jinja: the pinned sqlfluff gives no
violation and exit code 0 (`sqlfluff lint e.sql` and `sqlfluff lint -f
json e.sql` in the scratch folder of the start data: `All Finished!`,
`"violations": []`). Choice: in the lenient mode, sqll lints an empty
file with the templater jinja as a Jinja-free file (it has no Jinja
delimiter, thus the reason `jinja` does not apply). The result is the
result of sqlfluff: no violation (`"violations": []`) and exit code 0.
sqll does not skip the file. Real output of main `821a799` with the
templater raw: `sqll lint --templater raw -f json e.sql` gives
`"violations": []` and exit code 0. In the strict mode, the empty file
stays an error with exit code 2, as on main. A Jinja-free file with
the templater jinja is linted as raw SQL: the record
`results/S3b/C14-jinja-raw.json` (3422 inputs of the rule and autofix
suites, 244 with a Jinja delimiter) shows that the jinja templater of the
pinned sqlfluff gives the file of the raw templater for each of the other
3178 inputs, with 0 notes. The sample projects of this stone check it
again against sqlfluff.

Other options: skip only Jinja files and keep the other points fatal
(rejected: one `noqa` comment would stop a project); lint a Jinja file as
raw SQL (rejected: the result is wrong, and correctness comes before
use).

Choice (2026-11-30, standing delegation): the table above.

## 3. The messages and the machine-readable fields

Choice (2026-11-30, standing delegation):

- stderr, once for each run, if a selected rule is not checked:
  `sqll: not checked: 76 of 79 selected rules (sqll does not have them
  yet): AL01, AL02, ... Use --strict to stop instead.` A rule that sqll
  has but cannot run with its config: `sqll: not checked: CP01
  (ignore_words_regex: <why>).`
- stderr, once for each skipped file: `sqll: skipped <path>: <reason
  code>: <why>.` For example `sqll: skipped models/a.sql: jinja: a Jinja
  tag at line 3 ("{{"); sqll has no Jinja templater yet.`
- stderr, at the end, if a file was skipped: `sqll: skipped <n> of <m>
  files (<code> <count>, ...).`
- human format (stdout): a skipped file has the line `== [<path>] SKIP`
  (as `PASS` and `FAIL` of sqlfluff).
- json and yaml formats: the sqlfluff keys do not change. A record of a
  linted file has the new key `rules_not_checked` (a sorted list of
  codes) if it is not empty; the config of each file can select other
  rules. A skipped file has a record with `"violations": []` and the new
  key `skipped` (`{"reason": "<code>", "message": "<why>"}`).
- github-annotation: a skipped file gives one annotation with the level
  `notice`, line 1, the title `sqll skipped this file`, and the message.
  The JSON form needs a file for each annotation, so the rules that are
  not checked are only on stderr. github-annotation-native: also one
  `::notice title=sqll rules not checked::<codes>` line with no file.
- none format: stderr only.
- The strict mode writes none of these.

Detail of T3 (goal of the task: in the default mode, the default config
`rules = all` lints with the rules that sqll has and names each other
selected rule; the strict mode does not change; goal of its stone: the
goal of R1 at the top of this record), 2026-12-02: the text of the binary
for the rules. It does not change the choice above.

- A rule that sqll has but cannot run with its config: the reason is the
  fail-closed message of the strict mode. Real output:
  `sqll: not checked: CP01 (setting ignore_words_regex = '^sel': sqll does
  not have the Python regex module (S5)).`
- "Once for each run": sqll writes each different line one time. With
  nested config files that select other rules, a run has one line for
  each different selection, before the output of the first file that has
  it.
- `rules_not_checked` is the last key of a file record. It has the rules
  of the 2 kinds (not in sqll; not run with the config). The `::notice`
  line of github-annotation-native is the last line and has the codes of
  all files.
- A setting that changes only speed or verbosity (item 1): `sqll: warning:
  <item>. <why>. Use --strict to stop instead.` Real output: `sqll:
  warning: 2 processes. sqll lints one file at a time (processes 1). Use
  --strict to stop instead.`
- A rule code, a selector, or a rule setting value that sqlfluff itself
  refuses keeps the sqlfluff behavior in the 2 modes (a warning for an
  unknown rule reference; `User Error: Invalid option ...` and exit code 2
  for a bad value). Such a rule is not in `rules_not_checked`.

Other options: a violation with a new code (for example `SQLL01`) for a
skip (rejected: it changes the violation counts and the exit code, and
sqlfluff has no such code); one top-level record (rejected: the json form
of sqlfluff is a list of file records, and a new top-level shape breaks
its readers).

## 4. The exit codes and the count of a skipped file

Choice (2026-11-30, standing delegation):

- 0: no violation and no parse error in the linted files. 1: a violation
  or a parse error remains in a linted file (as sqlfluff; `--nofail` gives
  0). 2: a usage, config, or input error, and in the strict mode each
  fail-closed point.
- A skipped file or a rule that is not checked does not change the exit
  code in the lenient mode. A run in which each file is skipped gives exit
  code 0 and the summary line of item 3.
- A skipped file is not a linted file. sqll counts it as skipped (the
  count `skipped` of `crates/sqll_cli/src/lint/mod.rs`, which also counts
  a large file that sqlfluff skips). `core:large_file_skip_fail` applies
  only to large files, as in sqlfluff.

Other options: exit code 1 for a skip (rejected: a project with one Jinja
file could never pass in CI); a new exit code 3 (rejected: pre-commit and
CI tools read only 0, 1, and 2 from sqlfluff). A user who wants a failure
on each skip uses `--strict`.

## 5. The dialect tables for `cargo install --git`

The tables come from the Python generator of the pinned sqlfluff. A user
of `cargo install --git` has no tool venv.

| Option | Size in git | Cost of a pin change | Other data |
|---|---|---|---|
| A. Tables in git on main | about 4.4 MB (zlib, as `gzip -9` 4421474 bytes) for each pin (git keeps one copy of a blob that does not change); each full clone gets the set of each pin; each clone of main, shallow, single-branch, and `--no-tags` clones included, gets the set of the current pin | a new set of 58871770 bytes in a diff of main; each pull request that changes the pin has a large diff | the rule "generated, not in git" of `scripts/build-sqll` changes |
| B. Tables only in the tag commit | about 4.4 MB for each pin (git keeps one copy of a blob that does not change); a plain `git clone` fetches all tags (`refs/tags/*`), thus each full clone gets the set of each pin, as with option A; a shallow clone of a branch, a `--single-branch` clone, and a `--no-tags` clone get 0 bytes of the tables (for example `actions/checkout` with depth 1) | 0 in main and in its diffs; the next tag commit has the new set, which adds about 4.4 MB to each full clone, as with option A | `cargo install --git ... --tag vX.Y.Z` works; main HEAD without a tag does not (build.rs tells the user to use a tag) |
| C. A verified download in build.rs | 0 in git; about 2.5 MB (`xz -9` 2529252 bytes) for each pin in a release asset | a new asset and a new sha256 in `generated.json` | a build needs the network; offline and vendored builds fail; new build dependencies (a decompressor) with their licenses |

Data of the clones (a local test on 2026-11-30; real output): a
repository with 2 empty commits on `main` and a tag `v0.1.0` on a commit
that only the tag holds, with a file of 2000000 random bytes. For each
clone kind, `git tag` and the `size-pack` line of `git count-objects -vH`:

| Clone | Tags | size-pack |
|---|---|---|
| `git clone` | `v0.1.0` | 1.91 MiB |
| `git clone --single-branch` | none | 1.64 KiB |
| `git clone --depth 1` | none | 1.49 KiB |
| `git clone --no-tags` | none | 1.64 KiB |
| `git clone --depth 1 --branch v0.1.0` | `v0.1.0` | 1.91 MiB |

Thus a full clone has the same size with option A and option B. The
difference is in main and its diffs, and in the shallow, single-branch,
and `--no-tags` clones of a branch.

Choice (2026-11-30, standing delegation): option B. Reason: with option
B, main and its diffs have no tables, so a pull request that changes the
pin does not have a diff of 58871770 bytes, and the review sees only the
pin. A shallow, single-branch, or `--no-tags` clone of a branch (for
example a CI checkout with depth 1) does not get the tables. A full clone gets the
tables of each pin with option A and with option B, so option B is not
larger than option A for any clone. Option C needs the network for each
build. The tag commit is a child of a commit of main. It adds only the tables at
`crates/sqll_dialects/tables/`, each equal to `generated.json` (path,
size, sha256). `scripts/release/tag` makes it with the pinned generator.
The release workflow checks the tag commit (its parent is on main, and it
adds only the checked tables) before it builds. `build.rs` reads the
tables from `SQLL_TABLES_DIR`, `target/sqll-tables`, or
`crates/sqll_dialects/tables/`, in that order, and checks each file
against `generated.json` as now. No Python and no network in a build from
a tag.

## 6. The targets and the musl speed check

Choice (2026-11-30, standing delegation): these targets. The release
workflow makes the tables one time on Linux (`scripts/build-sqll
--tables-only`) and gives them to each build job, so that no other runner
needs Python.

| Target | Runner | Note |
|---|---|---|
| `x86_64-unknown-linux-musl` | ubuntu x86_64 | static |
| `aarch64-unknown-linux-musl` | ubuntu arm64 | static |
| `x86_64-apple-darwin` | macOS Intel x86_64 (`macos-15-intel`) | native build and smoke tests (T12); if GitHub removes the Intel macOS runners, the smoke tests run with Rosetta 2 on macOS arm64, and the release notes and the record of T12 tell that the CPU is not native |
| `aarch64-apple-darwin` | macOS arm64 | |
| `x86_64-pc-windows-msvc` | windows x86_64 | only if it builds and passes the smoke tests; the Unix-only code needs a Windows form first |

The musl speed check: sqll has its own allocator for small blocks (at
most 1024 bytes, `crates/sqll/src/alloc.rs`); larger blocks go to the
system allocator, which is the musl `malloc` in a static musl binary. The
speed task runs the benchmarks (start, parse, lint, fix; small, medium,
large) of the musl binary and of the glibc binary of the CI build on the
same machine, with the slowdown rule of `sqll-harness bench compare`. If a
musl benchmark is slower, the fix is, in this order: (1) a faster
allocator for the large blocks in the musl build only (a new dependency
is a change of the track core with its license record); (2) a glibc
binary built for an old glibc. The record gives the data and the reason.
G3 (goal in "Names") applies to each released binary.

Other options: glibc binaries only (rejected first: they need a glibc at
least as new as the build machine); `cross` or `zig` for aarch64 Linux
(not needed while a native arm64 runner exists).

## 7. The version scheme and the release notes

Choice (2026-11-30, standing delegation):

- Versions `0.x.y`, each a GitHub pre-release while sqll does not have
  full parity (G1, goal in "Names"). The first is `v0.1.0`. Each merged
  group of rules of S5 gives a new minor version (`0.2.0`, `0.3.0`, ...);
  a fix gives a new patch version. A version `1.0.0` is a later decision.
- The tag is `v` and the version of `[workspace.package]` in `Cargo.toml`.
  The release workflow stops if they are not equal.
- The source of the notes: the section of the version in CHANGELOG.md
  (the format "Keep a Changelog"). The release workflow stops if the
  section is missing. It adds a generated part: the targets and their
  SHA-256 sums, the pinned sqlfluff version, the rules that sqll has
  (`sqll rules` with `rules = all` in the lenient mode), and the skip
  reasons of item 2.
- `sqll --version` stays `sqll, version <version>+tables.<sha256 of the
  tables>`.
- `docs/release.md` gives the release process for each later version.

Other options: the notes from the pull request titles (rejected: the
titles are long and have the names of tasks, not the changes for a user);
date versions (rejected: Cargo needs semantic versions).

## The fail-closed points and the 2 modes

The list of item 1, made in T3 (the lenient rule selection; goal in
"Names") from main `c652430`. A fail-closed point is a place where sqll
stops with `unsupported: ...` and exit code 2. The scope is the CLI code
(`crates/sqll_cli/src`, `crates/sqll/src`), `crates/sqll_lint/src`, and
the rules (`crates/sqll_rules/src`). The source of the list is
`scripts/release/fail_closed.py` (the points, their code sites, and their
cases); `python3 scripts/release/fail_closed.py table` prints the table.
The record `results/R1/fail-closed.json` has the result of each case in
the 2 modes.

- Strict mode: each point is an error with exit code 2. The result of
  each case is the output of the binary of main `c652430`, byte for byte.
  One difference (2026-12-19): sqll has more rules than that binary
  (`rules_after_base` in the record). Their codes are not in a list of the
  rules that sqll does not have. Each pull request that adds a rule makes
  the record again (`fail_closed.py record`).
  A usage error has the help of its command; T3 changes the help text of
  `--strict` and `-p`, thus the help is a marker (`<the help of sqll
  lint>`) in a result.
- Default mode: 5 points change. Each other point stays the same error
  (the column "Default mode"). The per-file points change in T4 (the
  per-file skips of item 2; goal in "Names").

A code site is `<file>:<function>` with no `crates/` prefix. "Cases" is
the number of cases of the record; a point with 0 cases gives its reason.

| Point | What | Code sites | Strict mode | Default mode | Cases |
|---|---|---|---|---|---|
| `rule-not-in-sqll` | A selected rule that sqll does not have | `sqll_lint/src/registry.rs:select`, `sqll_cli/src/info.rs:rules_command` | Error, exit code 2 | The rule is not checked and is named; sqll continues. Item 3 of the design record gives the text of the lines. | 20 |
| `rule-config` | A rule that sqll has, with a config that sqll cannot use (`ignore_words_regex`; a list or a section as the value of a rule setting) | `sqll_lint/src/registry.rs:select_lenient`, `sqll_lint/src/config.rs:get_str`, `sqll_rules/src/capitalisation.rs:settings` | Error, exit code 2 | The rule is not checked and is named; sqll continues. | 5 |
| `processes` | More than 1 process (`core:processes`, `-p`, `--processes`): only speed | `sqll_cli/src/strict.rs:speed_or_verbosity` | Error, exit code 2 | A warning on stderr; sqll continues. One file or processes 1: no point, as on main. | 4 |
| `verbose-option` | The options `-v` and `--verbose` of lint and fix: only verbosity | `sqll_cli/src/lint/mod.rs:common_opts`, `sqll_cli/src/args.rs:not_supported` | Error, exit code 2 | A warning on stderr; sqll continues. With one more option that sqll does not have (for example `--bench`), that option is the error in the default mode. | 3 |
| `verbose-setting` | `core:verbose` for lint and fix: only verbosity | `sqll_cli/src/strict.rs:speed_or_verbosity` | Error, exit code 2 | A warning on stderr; sqll continues. `sqll parse` with `core:verbose`: the point `config-setting`. | 3 |
| `option` | An option of sqlfluff that sqll does not have yet (`--bench`, `--logger`, `--library-path`, `--stdin-filename`, `--persist-timing`, `--recursion-limit`, `--version`, `--show-lint-violations`) | `sqll_cli/src/args.rs:not_supported`, `sqll_cli/src/lint/mod.rs:common_opts`, `sqll_cli/src/lint/mod.rs:FIX_OPTS`, `sqll_cli/src/info.rs:OPTS` | Error, exit code 2 | The same error, exit code 2. | 10 |
| `format` | The lint formats `sarif` and `gitlab` | `sqll_cli/src/lint/mod.rs:lint_command` | Error, exit code 2 | The same error, exit code 2. | 2 |
| `processes-not-int` | `core:processes` that is not an int | `sqll_cli/src/lint/mod.rs:check_processes` | Error, exit code 2 | The same error, exit code 2. | 1 |
| `config-setting` | A setting or a config value that sqll_config does not read (for example `encoding`, `recursion_limit`, `library_path`, a TOML date, a working folder that is not UTF-8; `core:verbose` for `sqll parse`) | `sqll_cli/src/info.rs:config_error`, `sqll_cli/src/lint/file.rs:config_error`, `sqll_cli/src/lint/mod.rs:setup`, `sqll_cli/src/parse/config.rs:config_error`, `sqll_lint/src/lib.rs:from` | Error, exit code 2 | The same error, exit code 2. The points of sqll_config have their tests in that crate. They do not read the mode. | 11 |
| `templater` | The templaters placeholder and python | `sqll_cli/src/parse/config.rs:check_templater` | Error, exit code 2 | The same error, exit code 2. The task of the per-file skips makes it a skip of the file in the default mode (reason `templater`). | 4 |
| `jinja` | The templater jinja for a file with a Jinja tag or an empty file | `sqll_cli/src/lint/file.rs:parse`, `sqll_lint/src/linter.rs:parse` | Error, exit code 2 | The same error, exit code 2. The task of the per-file skips makes it a skip of the file in the default mode (reason `jinja`; an empty file is linted). | 5 |
| `noqa` | A `noqa` comment | `sqll_lint/src/linter.rs:check_noqa`, `sqll_cli/src/lint/file.rs:lint_error` | Error, exit code 2 | The same error, exit code 2. The task of the per-file skips makes it a skip of the file in the default mode (reason `noqa`). | 3 |
| `inline-config` | An in-file config line (`-- sqlfluff:`) | `sqll_cli/src/lint/file.rs:lint_text` | Error, exit code 2 | The same error, exit code 2. The task of the per-file skips makes it a skip of the file in the default mode (reason `inline-config`). | 2 |
| `char-limit` | `large_file_skip_char_limit` (the old name of the byte limit) | `sqll_cli/src/lint/file.rs:lint_text` | Error, exit code 2 | The same error, exit code 2. | 1 |
| `parse-error-no-position` | A parse error with no position (for example a bracket that does not close) | `sqll_cli/src/lint/file.rs:lint_text` | Error, exit code 2 | The same error, exit code 2. The task of the per-file skips makes it a skip of the file in the default mode (reason `unsupported`). | 1 |
| `fix-even-unparsable` | `core:fix_even_unparsable` | `sqll_lint/src/config.rs:from_config` | Error, exit code 2 | The same error, exit code 2. | 2 |
| `runaway-limit` | `core:runaway_limit` that is not an int | `sqll_lint/src/config.rs:from_config` | Error, exit code 2 | The same error, exit code 2. | 0. The config load of sqll_config refuses the value first (a config error of sqlfluff, exit code 2 in the 2 modes); the case `lint, runaway_limit` of the class none shows it. |
| `ignore-files` | `.sqlfluffignore` files and `ignore_paths` | `sqll_cli/src/lint/files.rs:ignore_error` | Error, exit code 2 | The same error, exit code 2. | 3 |
| `path-not-utf8` | A file name, an argument, or a working folder that is not UTF-8 | `sqll_cli/src/lint/files.rs:walk`, `sqll_cli/src/lint/mod.rs:expand_paths`, `sqll/src/main.rs:utf8_args` | Error, exit code 2 | The same error, exit code 2. For the working folder, sqll_config gives the error first (the point `config-setting`). | 3 |
| `encoding-of-file` | A file that is not UTF-8 | `sqll_cli/src/lib.rs:read_sql` | Error, exit code 2 | The same error, exit code 2. The task of the per-file skips makes it a skip of the file in the default mode (reason `unsupported`). | 2 |
| `file-4-gib` | A file of 4 GiB or more | `sqll_cli/src/lint/file.rs:new` | Error, exit code 2 | The same error, exit code 2. | 0. A case needs a file of 4 GiB. The point does not read the mode (the test of the mode sites). |
| `output-line-length` | `core:output_line_length` of `sqll rules` that is not an int above 25 | `sqll_cli/src/info.rs:output_line_length` | Error, exit code 2 | The same error, exit code 2. | 1 |
| `parse-format` | The format `yaml` of `sqll parse` | `sqll_cli/src/parse/mod.rs:parse_args` | Error, exit code 2 | The same error, exit code 2. | 1 |
| `parse-folder` | A folder as the path of `sqll parse` | `sqll_cli/src/parse/config.rs:load` | Error, exit code 2 | The same error, exit code 2. | 1 |
| `rule-fix-of-node` | A CP01 fix of a node with children (sqlfluff stops the rule with an exception) | `sqll_rules/src/capitalisation.rs:handle_segment`, `sqll_cli/src/lint/file.rs:lint_error` | Error, exit code 2 | The same error, exit code 2. The task of the per-file skips makes it a skip of the file in the default mode (reason `unsupported`). | 0. No SQL text of a dialect that reaches it is known. The point does not read the mode (the test of the mode sites). |
| `rule-cv12-exception` | A CV12 fix for which sqlfluff stops the rule with an exception: the new ON expression starts or ends with a new line or a comment, an alias expression has no identifier, or a join clause has no table | `sqll_rules/src/cv12.rs:exception`, `sqll_cli/src/lint/file.rs:lint_error` | Error, exit code 2 | The same error, exit code 2. The task of the per-file skips makes it a skip of the file in the default mode (reason `unsupported`). | 0. BASE does not have CV12, so its strict output cannot be the record of a case. The tests of `crates/sqll_rules/tests/convention.rs` have SQL texts that reach it. The point does not read the mode (the test of the mode sites). |
| `sqlfluff-refuses` | A value of a rule setting that sqlfluff itself refuses, with the default rules (a user error of sqlfluff, not a point of sqll) | none | Error, exit code 2 | The user error of sqlfluff, exit code 2. Default mode: the error of sqlfluff (`User Error: Invalid option ...`, exit code 2). The rule is not put in `rules_not_checked`. | 1 |

Sites that are not a point:

- `sqll_lint/src/lib.rs:LintError`: The variant `Unsupported` of the error type.
- `sqll_lint/src/lib.rs:fmt`: The text of the error (`unsupported: ...`).

The places that read the mode (only these can change the behavior):

- `sqll_cli/src/args.rs:read_with`: A verbosity option: a warning in the default mode.
- `sqll_cli/src/info.rs:rules_command`: The rule selection of `sqll rules`.
- `sqll_cli/src/lint/file.rs:lint_text`: The rule selection of a file, and the lines on stderr.
- `sqll_cli/src/strict.rs:speed_or_verbosity`: A speed or verbosity setting: an error or a warning.
- `sqll_cli/src/strict.rs:mode_of`: The mode from `--strict` and `SQLL_STRICT`.

The points of `sqll_config` (settings and values that it does not read)
pass through the sites of the point `config-setting`. They do not read the
mode, and their tests are in that crate.

Tests:

- `harness/tests/test_r1_fail_closed.py`: the scan of the code finds each
  site (`unsupported(`, `Unsupported`, `not_yet(`, `not_yet_verbosity(`).
  The test fails if the code has a site that the list does not have, if
  the count of a site changes, or if a new place reads the mode. It also
  checks the lines and the keys of item 3 in the record.
- `crates/sqll/tests/cli.rs`,
  `each_case_of_the_fail_closed_list_gives_its_record_in_each_mode`: the
  sqll binary gives the recorded result of each case with `--strict`,
  with `SQLL_STRICT=1`, and in the default mode.
  `the_strict_mode_of_a_c13_scenario_is_the_output_of_main` and
  `each_c13_scenario_in_the_default_mode_is_the_strict_mode_or_its_record`
  do the same for the 144 scenarios of `results/S3b/C13-cli.json`.
