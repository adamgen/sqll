# Checks that the harness does not reproduce

These checks of the sqlfluff tests exist only as Python internals, or the CLI
cannot give the same input. See [README.md](README.md), [rules.md](rules.md),
[autofix.md](autofix.md), [templater.md](templater.md), and
[sqlfluff-rs.md](sqlfluff-rs.md). The S7 suites have their own record (see
"S7 test conversion").

## Rule cases

- `is_fix_compatible` in `assert_rule_fail_in_sql`: if the fix changes the
  SQL, one of the rules must have this class attribute. No CLI command shows
  it.
- The test lints a `fail_str` in fix mode. `lint -f json` has no fix mode,
  and `fix` gives no JSON. In fix mode, the fixes of one rule change the SQL
  before the next rule runs, and a fix loop that does not end removes the
  fixes from the violations. Also with one rule, fix mode can give other
  `fixes` and end positions. An example is
  `JJ01/test_fail_templated_segment_contains_leading_literal`. In sqlfluff
  4.4.0, 4 `fail_str` give other violation dicts in fix mode: this JJ01 case,
  `AL02_LT01/test_alias_expression_align_4515_3`,
  `CP02_LT01/test_fail_cp02_fail_lt01`, and
  `CP02_LT01/test_fail_fix_cp02_lt01_with_templating_6678`. Their codes,
  lines, and start positions do not change, and they have no `violations` or
  `line_numbers`. With 2 rules, an `Unexpected exception` of the second rule
  can also occur in only one of the 2 modes. In fix mode, `sqlfluff fix` logs
  it as `CRITICAL`, and the status is `error`. In lint mode only, the status
  is `fail` and the test passes.
- In a templated file with more than one variant, the test puts the lint
  errors of the other variants after those of the root variant at the same
  line and position. `lint -f json` does not show the variant of a
  violation, so the harness puts them in rule code order.
- In a templated file with more than one variant, the test removes the lint
  errors of an other variant with the noqa comments of that variant.
  `lint -f json` also applies the noqa comments of the root variant to them.
  If a SQL string can be templated and a noqa comment has an effect, the
  status is `error`. No 4.4.0 case has this condition.
- The fixes that the test applies when `sqlfluff fix` does not write the
  file. `sqlfluff fix` does not write the file if a TMP or PRS blocks the
  fix, or if no shown violation has fixes. The test also applies the fixes of
  violations that `ignore` or `remove_templated_errors` (a lint error in a
  templated area) removes. If a lint output has a violation with fixes and
  the tool does not write the file, the `fix` check is not known and the
  status is `error`. No 4.4.0 case has this condition.
- The autouse fixture `fail_on_parse_error_after_fix` of `test/conftest.py`
  makes the test fail on conflicting fixes for one anchor. `sqlfluff fix`
  only logs a `CRITICAL` message. If it logs one, the status is `error`.
- The test does not apply `large_file_skip_byte_limit`. `sqlfluff lint` skips
  a larger file and gives no output for it. The status is `error`. No 4.4.0
  SQL string is longer than 1252 bytes.
- A SQL string with an in-file config line. The status is `error`. No 4.4.0
  case has one.
- The test uses `caplog` to show the debug log. It is not a check.

### False passes with mutated fixtures

The T3 reviews found these false passes with fixtures that are not in sqlfluff
4.4.0. They are not fixed and no check fails closed for them:

- `JJ01/test_fail_templated_segment_contains_leading_literal` with
  `violations` from lint mode: the harness gives `pass`, the test fails.
  With `violations` from fix mode, the harness gives `fail` and the test
  passes. 2 real cases have a template tag and `violations`, so the harness
  cannot fail closed.

## Autofix cases

- `sqlfluff fix` does not apply fixes to a file with a TMP or PRS violation,
  also an ignored or noqa-masked one, if `fix_even_unparsable` is not set.
  The test applies them. If `fix` reports this and the test does not stop at
  `non_linting`, the status is `error`. No 4.4.0 case has this condition.
- The test fails on conflicting fixes for one anchor
  (`fail_on_parse_error_after_fix`). A rule exception only gives a lint
  error. `sqlfluff fix` logs both as `CRITICAL`. If it logs one, the status
  is `error`. No 4.4.0 case has this condition.
- If the linter crashes on the file, the test fails (`LintedDir empty`).
  `sqlfluff fix` logs a traceback, and the status is `error`. No 4.4.0 case
  has this condition.
- The text output of `fix` has no warning field. The harness finds a warning
  by the prefix `WARNING: ` of its description. A violation that is not a
  warning and has a description with this prefix is read as a warning. No
  4.4.0 case config sets `warnings`, and the 61 cases show 490 violations
  with no warning.
- The test reads and writes the files with the locale encoding. The harness
  uses UTF-8. All 4.4.0 autofix files are ASCII.
- The harness writes the files in `<tmp>/fix/` and `<tmp>/show/`, the test in
  `<tmp>/`. sqlfluff reads the config files of each parent folder. The
  folder between them has no config file.
- The test sets the `DEBUG` level of 2 loggers with `caplog`. This changes
  only the log.

## Templater cases

- The test finds an unparsable segment by the `type` of each segment
  (`type_set`). The harness finds the record key, which is `get_type()`. For
  a raw segment with instance types, `get_type()` is the first instance
  type. In sqlfluff 4.4.0 only `UnparsableSegment` has the type
  `unparsable`, and its `get_type()` is the same. A raw segment with the
  instance type `unparsable` gives `fail` where the test passes.
- The test uses the home folder of the user, and the harness an empty one.
  A sqlfluff config file in the home folder changes only the test.
- The test always uses the `jinja` templater. The CLI uses the templater of
  the config in home, in the folders after the common path of home and the
  current folder, and in the current folder (the sqlfluff root). If this
  config sets another templater, the status is `error`. The config
  files in the 4.4.0 sqlfluff root have no sqlfluff section.
- The test sets the `DEBUG` level of 2 loggers with `caplog`. This changes
  only the log.

## Dialect cases

- `validate_segment_with_reparse` in `test__dialect__base_file_parse`.
- The `_hash` field of the dialect YAML files. It only makes contributors use
  the generator script. The tree check is sufficient.
- `test__dialect__base_broad_fix`. It has no expected result in data.
- `sqlfluff parse` applies the in-file config lines (`-- sqlfluff:...` or
  `--sqlfluff:...`) of the SQL file. They have priority over `--dialect` and `--ignore-local-config`.
  The test (`parse_example_file`, `lex_and_parse`) does not apply them. A line
  that changes a setting can give a false pass or a false fail. The harness
  does not fail closed for it. In sqlfluff 4.4.0 only
  `clickhouse/create_user.sql` has such a line
  (`-- sqlfluff:dialect:clickhouse`). It sets the dialect of its folder, so it
  has no effect.

`scripts/sqlfluff-dialect-oracle` runs the 2 tests that have the first 2
checks (`test__dialect__base_file_parse`, `test__dialect__base_parse_struct`)
on the same cases. If a test fails on a case that the harness passes, the CI
comparison fails. This also shows a difference that an in-file config line
causes.

## sqlfluff-rs

- No sqlfluff test compares a tree of the Rust parser with a dialect YAML
  file: `test__dialect__base_parse_struct` always uses the Python `Parser`.
  The dialect oracle with `--rust` runs it with `RustParser`, and also runs
  `test__parity__dialect_fixture_corpus` (Python and Rust trees are equal).
- sqlfluff does not log the Rust detection of a rule (`use_rust_rules`: CP01,
  CP03, CP04 in 4.4.0). The harness cannot show that it ran. It finds only
  the warning `falling back to Python` (no Rust parse arena). The oracles set
  the same config.
- The oracles add the 2 keys under the config of the test. The adapter adds
  them over the config files of the case, and gives `error` if the case sets
  one of them. No 4.4.0 case sets them, so the 2 configs are equal.

## sqll

See [sqll.md](sqll.md). sqll counts the parse depth in frames of the
sqlfluff Rust parser, and the sqlfluff test uses the Python parser. sqll
can give a tree where the test stops with `Maximum parse depth exceeded`:
in the 18 measured forms, for 2 to 65 more levels of nesting. An example
is `select` and 35 nested brackets around `1` with the depth 600. Thus an
invented dialect fixture with such a nesting and a YAML tree can give a
false pass of sqll in the dialect suite. For the pinned fixtures a check
fails closed for it (S3b C14): the CI dialect oracle (`--passes-of sqll`)
fails if sqll passes a case that the sqlfluff test does not pass. No check
runs sqll on an invented fixture. No 4.4.0 dialect fixture has the
pattern: sqlfluff passes 2306 of 2306 dialect cases and the dialect oracle
agrees, and sqll gives the same tree in 2306 of 2306.

### sqll rules (S3b C12)

The rule fixture test of sqll (`crates/sqll_rules/tests/fixtures.rs`)
compares each CP01, CP03, and CP04 case that it runs with the pinned
sqlfluff (`results/S3b/C12-rules.json`). These differences are known only
from invented inputs ([docs/interfaces/rules.md](../docs/interfaces/rules.md),
"Differences from sqlfluff"):

- CP01 to CP04 do not examine a node with one target leaf child of the
  same text (the child is examined). If sqlfluff has such a node with
  children and it needs a fix, sqlfluff gives an "Unexpected exception"
  violation and sqll gives the fix. Each of the 38 CP01, CP03, and CP04
  cases that sqll runs agrees with sqlfluff, and the sqlfluff test passes
  each of the 44 CP02 cases that sqll passes, so none of them has such a
  node with a fix.
- sqll refuses a fix that changes a block tag or a comment slice of a
  templated file; sqlfluff can apply it. The pinned cases with Jinja are not
  run before S11.
- CV12 (S5 T12c1): a local run compared `sqll lint` (with the fix records
  of the json format) and `sqll fix` with the pinned sqlfluff for `--rules
  CV12` and the raw templater. The violations and the fixed text are equal
  in each file that sqll can lint: 2303 of the 2306 dialect fixtures (1
  CV12 violation), and 2598 of the 2603 SQL texts of the rule fixtures that
  have no Jinja delimiter (45 CV12 violations in 29 texts, 15 texts with
  fixes). sqll cannot lint the other 8: 7 have a `noqa` comment, 1 has an
  in-file config line. 2 differences are known only from invented inputs:
  - A fix in a fixed node: the fix of a join replaces the join clause, and
    the fix of the WHERE clause replaces its expression. If such a node
    has a SELECT statement with a CV12 fix, the source edits overlap and
    sqll applies no fix of the rule (it gives the warning of the overlap);
    sqlfluff applies each fix. The violations are equal
    ([s5-rules.md](../docs/decisions/s5-rules.md), section 7, need 9).
    Examples: `SELECT a.x FROM a JOIN (SELECT b.x FROM b JOIN c WHERE b.i =
    c.i) AS s WHERE a.x = s.x`, and a SELECT statement with a CV12 fix in
    the WHERE clause (the test `cv12_fixes_in_a_fixed_node_are_not_applied`
    of `crates/sqll_rules/tests/convention.rs`).
  - sqlfluff stops the rule with an exception (an "Unexpected exception"
    violation, no fix of the rule) if the new ON expression starts or ends
    with a new line or a comment, or if an alias expression of the FROM
    clause has no identifier (sparksql `JOIN u AS (a, b)`). sqll fails
    closed for the file (`unsupported`). Examples:
    `crates/sqll_rules/tests/convention.rs`.

### sqll in the rule and autofix suites (S3b C14)

The adapter runs `sqll lint` and `sqll fix` as the sqlfluff adapter runs
sqlfluff ([sqll.md](sqll.md), "Adapter"). Thus the limits of the rule and
autofix suites above (for example the fix mode lists and
`is_fix_compatible`) also apply to sqll. For the pinned cases a check fails
closed: the CI rule, autofix, and templater oracles (`--passes-of sqll`)
fail if sqll passes a case that the sqlfluff test does not pass. No check
runs sqll on an invented case. In 4.4.0, each of the 139 rule cases that
sqll passes also passes in the sqlfluff test.

The jinja templater: the adapter runs sqll only for a text of
`results/S3b/C14-jinja-raw.json`, and only with no templater setting and no
`core.library_path`. The record has the texts for which the pinned
sqlfluff gives the file of the raw templater, with the config of each
pinned input that has the text. The record does not prove a text with
another config. JinjaTemplater.process of sqlfluff 4.4.0 reads only the
templater settings and `library_path` before it gives the raw file for a
text with no Jinja delimiter. No check runs sqll on an invented case.

## sqruff

No sqlfluff test runs sqruff, so the harness compares the sqruff output with
the data of the fixture. See [sqruff.md](sqruff.md). Limits:

- The code-only filter decides "code" by the segment type. The `code_only`
  suite proves it on the sqlfluff trees of all 2306 dialect cases. A sqruff
  segment that is code but has the type of a sqlfluff non-code segment (for
  example `comment`) is removed. A sqruff segment that is not code and has
  another type stays, and the tree differs. No 4.4.0 case shows this.
- The lint output of sqruff has no `fixes` field. Thus in the rule suite,
  `fix_not_shown` thinks that each violation can have fixes. With no
  `fix_even_unparsable`, a TMP or PRS in a lint output (also one that a
  noqa comment hides) gives `error` for the `fix` check: `sqruff fix` does
  not write the file (`has_parse_or_templating_errors` is set before the
  noqa mask), but the test applies the fixes. A case where no rule gives
  fixes then also gives `error`. If sqruff shows no violation and a lint
  with less filter shows one, the `fix` check also gives `error`: sqruff
  writes the file only if it shows a violation that is not a warning
  (`commands_fix.rs`). Else the `fix` check compares the file that
  `sqruff fix` wrote. In 4.4.0, 7 rule cases have the TMP or PRS and 9
  have only hidden violations; all 16 fail at `fail_str`.
- In `fix_file`, the harness finds that sqruff does not write the file (no
  `fix_even_unparsable`) from a TMP or PRS in the `fix -f json` output, or
  from `sqruff parse` of the file before the fix: no tree, an `unparsable`
  segment, or exit code 1. It does this in each of the 2 autofix runs. A
  noqa-masked TMP in a file that has a tree is not found. Then the `fix`
  check compares the file. No 4.4.0 autofix case has a noqa-masked TMP.
- sqruff 0.41.0 reads only the `core.ignore` value `templating`. Each other
  value gives `unsupported: setting core.ignore=<value>`.
- "unsupported" follows the sqruff documentation and the sqruff 0.41.0
  source. sqruff 0.41.0 reads some settings that its documentation does not
  have (these cases fail with `unsupported: setting`). The documented
  settings that the source does not read also give `unsupported: setting`
  (see [sqruff.md](sqruff.md)). The harness found them with a search of the
  source for each setting name. It does not run a check that sqruff uses
  each setting.
- sqruff and sqlfluff convert an INI value in the same way (int, float,
  bool, none, else text). A YAML string such as `"5"` becomes the int 5,
  and the YAML string `none` or `None` becomes None. For 5 rule cases sqruff
  then panics (`error`).
  A list in the template variables is written as Python text; the templater
  reads it with `ast.literal_eval`. sqruff cuts an INI line at `#` or `;`,
  so a value with one of them gives `unsupported: comment character`.
- sqruff has no dialect oracle. Thus no check shows a difference that an
  in-file config line causes in a dialect case. In 4.4.0 only
  `clickhouse/create_user.sql` has one, and it has no effect.

## S7 test conversion

S7 (CLI and config parity: the sqlfluff CLI, config, and Python rule tests
as black-box cases), track S7-tests. The asserts of the converted sqlfluff
tests that no S7 case reproduces are in
[s7-tests-not-reproduced.md](../docs/decisions/s7-tests-not-reproduced.md).
That record is a part of this record (PROCESS.md, rule 7; decision 4 of
[s7-tests-design.md](../docs/decisions/s7-tests-design.md)).

- Each assert of the source test of a converted node has a check of a case
  that cites it, or a row in that record. `sqll-harness s7 run` (exit code
  2) and the S7 trace oracle (`scripts/s7-tests/oracle`) fail closed if an
  assert has neither, if a row is of a node that is not converted, or if a
  row is also cited.
- The limits of the S7 cases and of the trace oracle are in
  [s7-tests-design.md](../docs/decisions/s7-tests-design.md), "Limits of the
  oracle".
