# sqll in the harness

sqll is the tool of this repository (S3 phase B). `scripts/build-sqll`
builds it from the worktree to `out/sqll/bin/sqll` (`SQLL_BIN` sets another
path). `scripts/test` and `scripts/verify` build it before the run. In CI the
`build` job builds it, and each `test` job of sqll uses the binary of the
`build` artifact (`ci/matrix.d/S3.json`).

## Commands

The commands follow the shape of the sqlfluff CLI. Since S3b C13 they are
in the crate `sqll_cli`; the crate `sqll` keeps main, the allocator, the
license text, the version, and the dispatch.

| Command | Result |
|---|---|
| `sqll --version` | `sqll, version <crate version>+tables.<sha256 of crates/sqll_dialects/generated.json>` |
| `sqll --license` | The sqll license (MIT) and the notices of the code in the binary (THIRD_PARTY.md, "sqll") |
| `sqll version [--build]` | The version, or the build record (JSON): version, `tables_sha256`, `source_sha256`, `source_files` |
| `sqll parse [-d D] [-t T] [--config F] [--ignore-local-config] [-f json] [-c] [-m] [--max-parse-depth N] [--timings] [--strict] PATH` | The record of `sqlfluff parse -f json` |
| `sqll lint [OPTIONS] [PATHS]...` | `sqlfluff lint`: formats `human`, `json`, `yaml`, `github-annotation`, `github-annotation-native`, `none` ("Lint and fix" below) |
| `sqll fix [OPTIONS] [PATHS]...` | `sqlfluff fix`: in place, `--check`, `-f`, `-x`, stdin |
| `sqll rules` | `sqlfluff rules`; a selected rule that sqll does not have fails closed |
| `sqll dialects` | `sqlfluff dialects` |

`sqll parse` prints the record of `sqlfluff parse -f json`. Since S3b C11
it reads the sqlfluff config as `sqlfluff parse` does
([config.md](../docs/interfaces/config.md)). `--max-parse-depth` is a sqll
option that overrides the config value `max_parse_depth` (default 600);
`sqlfluff parse` has no such option. `--timings` (a sqll option for the
speed work, S3 T14) adds one JSON line to the end of stderr: the seconds
of each phase (`init`, `setup`, `lex`, `parse`, `record`, `write`, `free`;
`crates/sqll_cli/src/parse/timings.rs`), their sum, and the token count. Since S3
T15, `write` has the stderr error lines and the JSON, which sqll writes
from the tree, and `free` has no work (sqll exits with no drop of the
tree). Since S3b C9, `record` has the conversion of the parser tree to the
syntax tree (the parse interface, `docs/interfaces/parse.md`). The output
and the exit code do not change. The defaults of the other parser limits
are those of sqlfluff (`max_parse_nodes` 100000,
`rust_parser_max_iterations` 3000000); the config can change them. As in
sqlfluff, the config of the file comes from the folders of the path that
`os.path.normpath` gives (thus `t/../a.sql` does not read the config of
`t`), and sqll reads that path. Only the PATH `-` is stdin: `./-` is the
file `-`, as in sqlfluff. Exit codes: 0; 1 for a lex error, a parse error
(also at a parser limit), or an unparsable segment (the error lines go to
stderr; an unparsable segment has no line); 2 for a usage, input, or
output error, or a parse tree that the syntax tree refuses (a sqll bug,
`sqll_syntax::ParseError`; no input of the tests gives it). Only a panic
(a sqll bug) gives another exit code (101). stdout has only the JSON
record: the bytes of the sqlfluff output (Python `json.dumps`) and a new
line. The `filepath` is the path as `os.path.normpath` gives it (`stdin`
for `-`). A file with an extension that is not in `sql_file_exts` of the
config (default `.sql`, `.sql.j2`, `.dml`, `.ddl`, `.pkb`; in any case)
gives `[]` and exit code 0, as in sqlfluff. A file over
`large_file_skip_byte_limit` (default 20000 bytes) gives `[]` and exit
code 0, and one over `large_file_skip_char_limit` gives `"segments": null`
and exit code 0, as in sqlfluff (a warning line on stderr). As in click,
sqll reads all arguments before `-h`: an unknown option or a missing value
is an error also with `-h`.

For the 2306 dialect files, sqll and `sqlfluff parse --templater raw
--ignore-local-config` give the same output and exit code (status/S3.md,
T12), also with `-m` and with `-c -m` (see "Source positions").
Differences from `sqlfluff parse`:

- sqll reads no `noqa` comment. In sqlfluff, a `noqa` comment (for example
  `-- noqa`, `-- noqa: PRS`, or `-- noqa: disable=all`) removes the lex or
  parse error of its lines. Then sqlfluff gives exit code 0 and sqll gives
  exit code 1. The output is the same.
- sqll reads no in-file config line (`-- sqlfluff:...` or
  `--sqlfluff:...`). sqlfluff applies
  them, also with `--ignore-local-config`. A line can change the dialect,
  `max_parse_depth`, or another setting, so the tree and the exit code can
  be different. Only 1 dialect file has such a line, with no effect
  (`harness/not-reproduced.md`).
- The config: a setting that sqll cannot do yet fails closed
  (`unsupported`, exit code 2), and some errors differ. See
  [config.md](../docs/interfaces/config.md), "Differences from sqlfluff".
- `-f` has only `json`, and it is the default.
- Each other option of `sqlfluff parse` (for example `--rules`,
  `--exclude-rules`, `--encoding`, `--ignore`, `--library-path`,
  `--stdin-filename`, `--write-output`, `--nofail`, `-v`, `--nocolor`)
  gives a usage error and exit code 2.
- The parse depth of sqll is at most 10000: `--max-parse-depth 0` (no
  limit in sqlfluff) and each value above 10000 give 10000. A deeper parse
  stops with `PRS: Maximum parse depth exceeded (limit 10000)` and exit
  code 1. The limit keeps the parse and the tree in the stack of the
  command thread (256 MiB): at the limit, the deepest trees that were
  measured need about 10 MiB (33 MiB in a debug build). sqlfluff has no
  such limit, but a deep tree stops it with a `RecursionError` and exit
  code 1 (for example 800 nested brackets with `max_parse_depth = 0`). The
  sqlfluff test gives each dialect file the depth 600, or 2000 for
  `ansi/expression_recursion.sql`.
- The parser of sqll is a port of the sqlfluff Rust parser. It counts the
  parse depth in frames of that parser. A probe sub-parse (for a
  terminator, a delimiter, or an exclusion) starts at the depth of the
  frame that starts it. The sqlfluff Rust parser starts each probe at depth
  0; thus nesting through probes, for example bracketed joins, has no depth
  limit there. The sqlfluff Python parser counts the depth in another way
  and gets to the limit at a smaller nesting. Thus sqll can give the tree
  where sqlfluff stops with `PRS: Maximum parse depth exceeded` and exit
  code 1. The first nesting that stops at depth 600 (sqlfluff / sqll), in
  18 measured forms: brackets after `select` 35/40, after `where` 36/42,
  after `order by` 35/40, after `group by` 35/40, after `from` 125/190;
  function calls 23/28; subqueries 19/24; `case` 31/37; `in` subqueries
  18/20; `exists` 21/27; `cast` 23/28; bracketed `union` 57/72; nested
  CTEs 47/64; bracketed joins 37/47; postgres `array[` 44/58; bigquery
  `struct(` 22/27; brackets in tsql 30/35 and snowflake 35/40. Thus sqll
  stops 2 to 65 levels after sqlfluff, never before it. No dialect file
  shows the difference: sqlfluff gives the tree for each one
  (`harness/not-reproduced.md`).
- Each sub-parse of sqll (the main parse, and each probe for a terminator
  or a delimiter) has its own count of iterations, with the limit
  `rust_parser_max_iterations` (default 3000000). When a sub-parse
  reaches the limit, the full parse stops with `PRS: Parser exceeded
  maximum iteration limit (<limit>)...` (the limit of the config),
  `"segments": null`, and exit code 1. A probe that reaches
  a parser limit (iterations, depth, or nodes) also stops the full parse:
  the parse does not continue after it. But sqll does not run a terminator
  probe where the simple hint of the terminator cannot match (S3 T17), as
  the sqlfluff Python parser; the sqlfluff Rust parser runs it. Thus where
  such a probe reaches a limit, sqll can give the tree where the sqlfluff
  Rust parser stops. No dialect file or S2 parse input has such a probe
  (`scripts/s3/hint_check.py`, `results/s3/speed/T17-hint-check.json`).
  The sqlfluff Python parser has no iteration limit. A long flat
  expression can reach the limit in a small file. Examples:
  `select a=a=...=a` with 7853 `=a` (15715 bytes; 7852 give the tree)
  reaches it in the main parse, and `select a from t order by a=a=...=a`
  with 7854 `=a` (15735 bytes; 7853 give the tree) reaches it in a
  probe. For the two examples, the sqlfluff Python parser gives the
  tree with exit code 0, and sqlfluff with the Rust parser stops with a
  `PanicException` and exit code 1. No dialect file reaches the limit.
- An argument that is not UTF-8 (for example a file name) gives
  `unsupported: non-UTF-8 argument` and exit code 2. sqlfluff reads it.
- sqll reads UTF-8 only (with or without a byte order mark). sqlfluff also
  detects other encodings. For stdin, sqlfluff uses the encoding of the
  locale; sqll reads UTF-8, and other bytes give `unsupported` and exit
  code 2.
- PATH is one file, or `-` (stdin). A folder gives `unsupported: folder`.

## Source positions

T9 (sqll `parse -f json -m` gives the source position of each leaf, as
sqlfluff does) of S6 (templater parity: sqll passes 100% of the placeholder
and Python format-string templater fixtures that do not need a Python
runtime). With `-m` (`--include-meta`), `sqll parse -f json` gives the
output of `sqlfluff parse -f json -m`:

- Each record has the 6 source position keys (`start_line_no`,
  `start_line_pos`, `start_file_pos`, `end_line_no`, `end_line_pos`,
  `end_file_pos`) before the key of its segment. A line number and a line
  position start at 1. A file position starts at 0. Each value counts code
  points of the source text (the text before the templater), not bytes.
  Only `\n` ends a line, and the `\n` is in the line that it ends.
- The position of a segment is its range in the source text. It comes from
  the source map of the tree
  ([source-map.md](../docs/interfaces/source-map.md)). A segment in a
  templated slice has the source range of the slice. Example: for the
  source `... AND date > :start_date` and the value `'2021-10-01'` of the
  placeholder templater, the leaf `'2021-10-01'` has the file positions 114
  to 125, the range of `:start_date`. A segment with no source text (an
  indent, a dedent, the end of the file) has a start that is equal to its
  end.
- The record shape is that of sqlfluff. The position keys make the keys of
  2 children equal. Thus a segment with 2 or more children has a list of
  records, one for each child, and a segment with 1 child has one record
  with its position keys and the record of the child. Example:
  `ansi/commit.sql` gives `{"file": [{"statement": ...}, {"newline":
  "\n"}, {"end_of_file": ""}]}`, each record with its position keys.
- The value of a placeholder segment (a template tag that gives no text)
  is its source text, for example `{% if true %}`.
- With `-c -m`, the records have only the code segments (no meta segment),
  each with its position keys.
- The output with no `-m` has no position key. It did not change.

`scripts/s6/positions.py check` (CI job `build`, `scripts/verify`) proves
this with the pinned sqlfluff (4.4.0):

- The dialect files: sqll runs on each of the 2306 files with `-m` and with
  `-c -m` (`--templater raw --dialect D --ignore-local-config`, and the
  config of the case as a `--config` file). The stdout bytes and the exit
  code must be those of sqlfluff in `results/S6/positions.json` (the exit
  code, and the sha256 and the size of the stdout of each run). The result:
  2306 of 2306 with `-m` and 2306 of 2306 with `-c -m`. A run with another
  output needs its reason in `results/S6/positions-differences.txt`, and a
  reason there needs a difference. The list is empty. The check also runs
  sqlfluff again on 65 of the files (`--sqlfluff all`: on each file).
- The templated files: `results/S6/positions-templated.json` has the
  templated file that sqlfluff makes (the source text, the templated text,
  and the slices) and the sqlfluff output for each of the 48 cases of S6
  that run `parse -f json -m` (the placeholder and python templaters), and
  for 3 invented files with the jinja templater of sqlfluff (placeholder
  segments, a template loop, and text that is not ASCII). The check makes
  the record again. The unit test
  `each_templated_file_gives_the_output_of_sqlfluff` of
  `crates/sqll_cli/src/parse/output.rs` parses each templated file with
  sqll and compares the output, byte for byte. sqll runs no templater in
  this test: the placeholder templater and the python templater are later
  tasks of S6.
- The parse inputs of the dialect benchmarks: the check runs sqll and
  sqlfluff on each of the 84 parse inputs (the `small`, `medium`, and
  `large` input of each of the 28 dialects; [bench.md](bench.md), "Inputs")
  with `-m --templater raw --dialect D --ignore-local-config`. For each
  input, the 6 position values of each leaf of sqll must be those of
  sqlfluff, and also the stdout bytes and the exit code. There is no record:
  each check runs the 2 tools. The result: 84 of 84 inputs (208483 leaves).
- The probe cases of the case runner: the runner of the S6 cases
  (`sqll_harness/s7_tests/runner.py`) runs 4 probe cases for sqlfluff and
  for sqll. 3 are the `slices` case of an S6 node whose templater changes no
  text (`test__templater_raw`, `test__templater_param_style[no_changes]`,
  and `test__templater_python_large_file_check`), with `templater = raw` in
  place of the templater of the node. 1 is an invented case with text that
  is not ASCII. The check `source_slices` (the text and the 2 file positions
  of each leaf) must pass for the 2 tools, and a case with one changed
  position must fail for the 2 tools. The result: sqlfluff 4 of 4, sqll 4 of
  4. Thus the only reason that an S6 node fails for sqll now is its
  templater (`unsupported: templater placeholder` or `unsupported:
  templater python`).
- `scripts/s6/positions.py record` (a long run, with the machine lock)
  writes the 2 records.

## Lint and fix (S3b C13)

`results/S3b/C13-cli.json` (`scripts/s3b/cli_oracle.py`; test
`crates/sqll/tests/cli.rs`) has 144 scenarios of `lint`, `fix`, `rules`,
and `dialects`. In 120 (74 lint, 39 fix, 4 rules, 3 dialects), sqll gives
the stdout, the stderr, the exit code (0, 1, 2), and the changed files of
sqlfluff. 22 fail closed (16 lint, 4 fix, 2 rules; `unsupported`, exit
code 2; sqlfluff runs them). 2 are usage errors (lint; exit code 2 for
both, the texts differ). These numbers are those of the strict mode
("Strict mode" below), which each run of the harness uses. In the default
mode, 8 of the 22 do not fail closed ("Default mode" below). The time values of a json or yaml record
are those of sqll. PATHS are files, folders, or `-` (stdin); no path is the
working folder. The config is that of `sqll parse` (C11), with the rule
settings, `ignore`, and `warnings`.

Options: `-d`, `-t`, `-r/--rules`, `-e/--exclude-rules`, `--config`,
`--ignore-local-config`, `--encoding`, `-i/--ignore`, `--disable-noqa`,
`--disable-noqa-except`, `-n/--nocolor`, `--color`, `-q`, `-p` (1 only
in the strict mode),
`--disable-progress-bar` (no effect), `--warn-unused-ignores`,
`--disregard-sqlfluffignores`, `--strict` (a sqll option; "Strict mode"
below); lint: `-f`, `--write-output`, `--annotation-level`, `--nofail`;
fix: `-f/--force`, `--check`, `-x/--fixed-suffix`.

Fail closed (`unsupported`, exit code 2), never a silent skip. This is the
strict mode; the default mode changes the first point, `-v`, more than one
process, and `verbose` ("Default mode" below):

- a rule that the config selects and sqll does not have, also in `sqll
  rules`: the default `rules = all` selects the 79 rules of sqlfluff, so
  `--rules` (or the config) must select only rules that sqll has (`sqll
  rules`; the table below gives the rule files that pass);
- each other sqlfluff option (for example `-v`, `--bench`,
  `--stdin-filename`, `--library-path`, `--persist-timing`,
  `--show-lint-violations`, `--FIX-EVEN-UNPARSABLE`), the formats `sarif`
  and `gitlab`, and more than one process for more than one file;
- a `noqa` comment (C12), an in-file config line (`-- sqlfluff` or
  `--sqlfluff` at the start of a line), an
  ignore file (`.sqlfluffignore`, `ignore_paths`), a Jinja tag,
  `large_file_skip_char_limit`, and `verbose` other than 0;
- a parse error with no position in sqll (a parser stop, for example an
  unclosed bracket): sqlfluff gives it a position and no tree.

sqll does these checks for each file in turn. Thus a file that fails closed
stops the command after the earlier files: `lint` has printed their
results, and `fix` has written their fixes (as sqlfluff, `fix` writes each
file when its lint ends). Test: `crates/sqll/tests/cli.rs`,
`a_file_that_fails_closed_stops_the_fix_after_the_earlier_files`.

Other differences from sqlfluff:

- A usage error (an unknown option or value) has another text; the exit
  code is 2, as in sqlfluff.
- `fix --check` reads the key from the terminal as click does. If there is
  no terminal, sqll gives exit code 2 (sqlfluff stops with a Python error).
- The rule section warning with more than one match lists the codes in
  order; sqlfluff writes a Python set (its order changes from run to run).
- The warning texts of the fix loop are those of C12 (some are sqll only).
- In a lex or parse error text, sqll writes a character of the
  categories Cf, Co, and Cn (Python `str.isprintable()` is false; for
  example U+00AD, U+200B, or a byte order mark on stdin) as it is.
  sqlfluff writes an escape (`\u200b`) in all formats. The line wrap of the
  human format, and the quote style, the line folds, and the escapes of all
  of that text in the yaml format, can then also change. One pinned fixture
  has one: `test/fixtures/linter/parse_lex_error.sql` (U+200D in the
  unlexable text). sqll fails closed on it: its parse error has no position
  in sqll, so `lint` and `fix` give `unsupported: the parse error ...` and
  exit code 2, and change no file.

Memory: the peak RSS of `lint` (human format) and `fix` does not grow with
the number of files: 26.1 and 27.0 MiB (lint), 27.5 and 28.5 MiB (fix)
for 3 and 3000 files (`results/S3b/C13-memory.json`). The `json` and
`yaml` formats keep the output text of each file until the end, as
sqlfluff keeps the records: 214 MiB for 3000 files with 131 MB of output
(`stdout_bytes` of the record).

## Strict mode

R1 T2 (goal of the task: the strict option exists, the strict mode gives
the output of main byte for byte, and each harness run of sqll uses it; the
harness results and `known_failures/sqll.txt` do not change) of R1 (first
usable release: a released, installable sqll binary that the human owner
can run on real SQL projects now, and a release process for each later
version). Design record: `docs/decisions/r1-release.md`, item 1.

- `--strict` on `parse`, `lint`, `fix`, `rules`, and `dialects`, or the
  environment variable `SQLL_STRICT=1`, gives the strict mode: the
  fail-closed behavior of "Lint and fix" above. `SQLL_STRICT` not set,
  empty, or `0` gives the default mode. Each other value gives exit code 2
  and `Error: SQLL_STRICT must be 1 or 0, not '<value>'.` (also with
  `--strict`). `dialects` has no fail-closed point: the option has no
  effect there.
- The strict mode gives the output of main before the default mode
  became lenient (main `c652430`), byte for byte: the record
  `results/R1/fail-closed.json` has the output of that binary for each
  case of the list of the fail-closed points and for each C13 scenario
  that is not the sqlfluff result. One difference: the codes of the rules
  that sqll has after that binary (`rules_after_base` in the record) are
  not in a list of the rules that sqll does not have (tests
  `the_strict_mode_of_a_c13_scenario_is_the_output_of_main`,
  `each_case_of_the_fail_closed_list_gives_its_record_in_each_mode`,
  `the_strict_mode_keeps_each_fail_closed_point_of_the_start_data`, and
  `the_strict_variable_has_only_the_values_1_and_0` of
  `crates/sqll/tests/cli.rs`). Only the help text of `--strict` and `-p`
  changed; a usage error prints the help of its command.
- The harness sets `SQLL_STRICT=1` in one place: `isolated_env` of
  `sqll_harness/adapters/base.py` (`STRICT_ENV`). Each run of sqll by the
  harness gets its environment from it: the adapter (the S1 suites), the
  tool check, the benchmarks (also the S5 speed script and the speed
  check), the S9 corpus runner, and the case runner of S6 and S7. Thus a
  skip of the lenient mode can never be a pass of the harness.
  `harness/tests/test_r1_strict.py` runs each of these runners with a guard
  binary that records the mode of each run, and lists each process start of
  the harness and of the scripts of the runners with its environment.
  sqlfluff and sqruff do not read the variable. The speed scripts give the
  container no strict option: a base binary from before the option gets the
  same environment, and ignores the variable.

## Default mode

R1 T3 (goal of the task: in the default mode, the default config `rules =
all` lints with the rules that sqll has and names each other selected
rule; the strict mode does not change) of R1 (goal in "Strict mode"
above). Design record: `docs/decisions/r1-release.md`, items 1, 3, and 4,
and its section "The fail-closed points and the 2 modes", which lists each
fail-closed point with its behavior in each mode. The default mode is the
mode of a user. No run of the harness uses it.

- Rule selection (`lint`, `fix`, and `rules`): sqll uses each selected
  rule that it has. It does not check a selected rule that it does not
  have, or a rule that it cannot run with its config (for example
  `ignore_words_regex`), and it names each such rule: one line on stderr
  for each run (`sqll: not checked: 71 of 79 selected rules (sqll does not
  have them yet): AL01, ... Use --strict to stop instead.`; `sqll: not
  checked: CP01 (<why>).`), the sorted key `rules_not_checked` of each file
  record of the json and yaml formats (only if it is not empty; the last
  key; no sqlfluff key changes), and the last line `::notice title=sqll
  rules not checked::<codes>` of github-annotation-native. The exit code
  is that of the rules that ran (0 or 1). A rule code, a selector, or a
  setting value that sqlfluff itself refuses keeps the sqlfluff behavior.
- A setting that changes only speed or verbosity gives one line `sqll:
  warning: <item>. <why>. Use --strict to stop instead.` on stderr, and
  sqll continues: more than one process for more than one file
  (`core:processes`, `-p`), `-v`/`--verbose`, and `core:verbose` of `lint`
  and `fix`.
- Each other fail-closed point stays an error with exit code 2 in the 2
  modes. The per-file points (a Jinja tag, a `noqa` comment, an in-file
  config line, a templater that sqll does not have) become skips of the
  file in R1 T4 (goal of the task: in the default mode, each file with a
  skip reason is skipped with its message on stderr and its record in the
  machine-readable fields, each other file is linted, and the exit code
  follows item 4 of the design record; the strict mode does not change; the
  goal of its stone is that of R1).
- Tests: `harness/tests/test_r1_fail_closed.py` (the list against the
  code: a new `unsupported` point that the list does not have fails the
  test; the lines and the keys), `crates/sqll/tests/cli.rs` (each case of
  `results/R1/fail-closed.json` in the 2 modes;
  `each_c13_scenario_in_the_default_mode_is_the_strict_mode_or_its_record`),
  and `crates/sqll_interfaces/tests/rules.rs`
  (`the_lenient_selection_names_each_rule_that_is_not_checked`).
- Speed: `scripts/release/mode_speed.py` compares the 2 modes on the lint
  and fix benchmark inputs (`results/R1/t3-mode-speed.json`).

## Adapter

`sqll_harness/adapters/sqll.py` runs sqll as the sqlfluff adapter runs
sqlfluff (S3b C14):

- `parse()` (dialects suite): `sqll parse -f json` with `-c` and `-m` as
  asked, `--templater raw --dialect D --ignore-local-config`, and the extra
  config of the case as a `--config` file (`pyproject.toml`).
- `lint()` and `fix()` (rules suite): `sqll lint -f json --nofail` and
  `sqll fix`, with `--ignore-local-config --encoding utf-8 --rules R`, and
  `--dialect D` or the case config as a `--config` file.
- `parse_file()` and `fix_file()` (autofix and templater suites): `sqll
  parse -f json` (with `-c` and `-m` as asked) and `sqll fix --nocolor
  --dialect D [--rules R]` in the working folder, with the config files of
  the user.

Before a run, the adapter fails closed (`unsupported: <item>`, status
`fail`) if one of these is not true:

| Item | Check |
|---|---|
| `rule` | Each rule of the case is in the sqll registry. The adapter reads it from `sqll rules`: with no config it fails closed and names the rules that sqll does not have; a second run with these in `exclude_rules` gives the table of the rules that sqll has. A rule case with no SQL string (2 CV06 cases) also needs its rule (`check_case_rules`). |
| `templater` | The templater is `raw`, or `jinja` (the sqlfluff default) with no templater setting and no `core.library_path`, and each SQL file is a text of `results/S3b/C14-jinja-raw.json`. In a run as a user: the templater of the working folder, and the config of the file sets no other one. Each other templater is unsupported. |
| `in-file config line` | No line of a SQL file starts with `-- sqlfluff` or `--sqlfluff`. |
| `output field` | `fix_file` with the violations of the fix (`sqll fix` has no `--show-lint-violations`). |
| `setting` | A config file that the harness does not read (`[tool.sqlfluff]` in `pyproject.toml`) in a run as a user. |

sqll checks each other setting, option, and input itself: if it cannot do
it, it exits with code 2 and `unsupported: <item>` (C11, C13), and the
adapter raises `Unsupported(<item>)`. Another exit code that is not 0 or 1
gives `error`. Thus a run never ignores a setting.

The jinja as raw record: `scripts/s3b/jinja_raw_oracle.py` (`check` in the
CI job build) runs the Jinja and the raw templater of the pinned sqlfluff
(`process_with_variants`, after the newline change of
`Linter.render_string`) on each SQL input of the rule and autofix suites
whose templater is jinja, with the config of the input. An input is equal
if both give one variant, no error, and the same text, sliced file, and
raw slices. The record has the sha256 of each equal text: 3422 inputs,
3178 equal (2522 texts). The 244 inputs with a Jinja delimiter are not
equal; each other input is equal.

Results in 4.4.0 (`known_failures/sqll.txt` lists the 2506 cases that do
not pass, each `unsupported`):

| Suite | Cases | Pass | Unsupported |
|---|---|---|---|
| `dialects` | 2306 | 2306 | 0 |
| `rules` | 2527 | 125 (AM01 to AM03, CP01 to CP05) | 2402: `rule` 2385, `setting` 7 (`ignore_words_regex`), `templater` 10 (6: a Jinja tag; 4: the placeholder templater) |
| `autofix` | 61 | 0 | 61: `rule` 35 (3 of them: sqll refuses the default rule set), `output field` 1 (`ansi/013_order_by_explicit`: sqll has its rule, AM03; `sqll fix` has no `--show-lint-violations`), `setting` 4, `templater` 21 |
| `templater` | 43 | 0 | 43: `templater` |

The CI oracles (`--passes-of sqll`; [rules.md](rules.md), "Agreement with
the sqlfluff test") check that the sqlfluff test passes each case that
sqll passes.

## Benchmark adapter

`sqll_harness/bench/sqll.py` (S2 benchmarks, [bench.md](bench.md), "Add a
tool"). The commands are those of the sqlfluff adapter: `sqll parse -f
json`, `lint -f json`, or `fix`, then `--ignore-local-config --config
config/pyproject.toml input.sql`, with the settings of the benchmark in the
config file (S3b C11). `lint` and `fix` run only if sqll has each rule that
the settings of the benchmark select (`sqll rules`, S3b C14). The S2
settings select all rules (`rules = all`), so `lint` and `fix` give
`unsupported: rule ...` with no run, and the statuses of
`results/s2/baseline.json` do not change. The S9 corpus does not run sqll
by default until its corpus results after S3b (`LATER` in
`sqll_harness/corpus/run.py`).

## Tree guard

`scripts/s3/tree_guard.py check` (S3 T14; CI job `build`, `scripts/verify`)
runs sqll on each of the 84 S2 parse inputs, with no option and with `-m`.
The stdout (sha256 and size), the stderr, and the exit code must be those of
`results/s3/tree-guard.json`. For the runs with no option, the record is the
output of main at `1a2219c` (the T11 port with the T12 limit changes, before
any speed change). For the runs with `-m`, the record is the output of the
build of S6 T9 (`meta_reference` in the record): from that task, `-m` gives
the source positions, so the `-m` output of each earlier build is different
(`tree_guard.py record --runs meta` changes only the `-m` records, and it
fails if the output with no option is not that of the record). For each of
the 84 inputs, with no option and with `-m`, the record is also the stdout
and the exit code of sqlfluff 4.4.0. Thus a speed change cannot change a
tree, a meta segment, or a source position. A new record (`tree_guard.py
record`) needs a reason in the pull request.

## Tool check

`sqll-harness tools --tool sqll` and each `sqll-harness run` with sqll
check the binary (`tools.check_sqll`). The check fails if:

- the binary does not exist;
- its version is not that of the worktree (`expected_version`);
- its source hash is not that of the worktree (a stale build). The hash is
  the sha256 of `Cargo.toml`, `Cargo.lock`, `rust-toolchain.toml`,
  `LICENSE`, and each file under `crates/`: for each file, sorted by path, the path, a NUL byte,
  the size, a NUL byte, and the bytes. `crates/sqll/build.rs` and
  `source_hash` compute it the same way;
- `readelf -d` cannot read it, or it needs `libpython`;
- `sqll parse` of `select 1` gives no tree.

The details in the report (`preflight`) are `fresh_build`,
`needs_libpython`, and `parse`. They and the version are the same for each
commit with the same tables, so `results/s1/summary.json` does not change
for each commit.

`SQLL_SOURCE_DIR` sets the source folder of the check (default: the
worktree). The tool `sqll-base` is the base binary of a speed check
(`scripts/speed-check`; [bench.md](bench.md), "Speed check of a change"):
the binary `SQLL_BASE_BIN` and the source folder `SQLL_BASE_SOURCE_DIR`,
with the same checks, adapter, and settings as sqll. A check or a run of
all tools does not include it.

The lint job checks only the tools of `scripts/setup` (`--tool sqlfluff
--tool sqlfluff-rs --tool sqruff`), because it has no sqll build.
