//! Tests of the rule ST06 (S5). New sqll code.
//!
//! Each expected result is the output of the pinned sqlfluff 4.4.0 (the
//! tool venv) for the same input: the line, the position, and the fixable
//! state of each violation and the fixed text of
//! `Linter.lint_string(sql, fix=True)`, with the raw templater and the rule
//! ST06. The fix runs through the fix loop of sqll_lint.

use std::str::FromStr;

use sqll_config::{Config, Table, Value};
use sqll_lint::{LintError, LintSettings, LintedFile, Linter, Registry, TemplaterParser};
use sqll_source::TemplaterConfig;
use sqll_syntax::{Dialect, ParseOptions};
use sqll_templater::RawTemplater;

const DESCRIPTION: &str =
    "Select wildcards then simple targets before calculations and aggregates.";

/// A case: the dialect, the SQL, the line, the position, and the fixable
/// state of each violation, and the SQL after the fix.
type Case = (
    &'static str,
    &'static str,
    &'static [(usize, usize, bool)],
    &'static str,
);

/// Lint and fix the SQL with ST06.
fn lint(dialect: &str, sql: &str) -> Result<LintedFile, LintError> {
    let overrides: Table = [
        ("rules".to_string(), Value::str("ST06")),
        ("dialect".to_string(), Value::str(dialect)),
    ]
    .into_iter()
    .collect();
    let config = Config::new(Table::new(), &overrides).expect("a valid config");
    let registry = Registry::new(sqll_rules::rules()).expect("the rules");
    let pack = registry.select(&config).expect("the rule");
    assert_eq!(pack.rules.len(), 1);
    let linter = Linter {
        pack: &pack,
        settings: LintSettings::from_config(&config).unwrap(),
        dialect: Dialect::from_str(dialect).unwrap(),
    };
    let mut parser = TemplaterParser {
        templater: &RawTemplater,
        config: TemplaterConfig::new(),
        fname: "<string>".into(),
        dialect: linter.dialect,
        options: ParseOptions::default(),
    };
    linter.lint(sql, &mut parser, true)
}

/// Lint and fix the SQL with ST06, and compare with the case.
fn check(case: &Case) {
    let (dialect, sql, violations, fixed) = *case;
    let linted = lint(dialect, sql).expect("a lint");
    assert!(linted.parse_errors.is_empty(), "{:?}", linted.parse_errors);
    assert!(linted.warnings.is_empty(), "{:?}", linted.warnings);
    let got: Vec<(usize, usize, bool)> = linted
        .violations
        .iter()
        .map(|v| (v.start.line, v.start.pos, v.fixable()))
        .collect();
    assert_eq!(got, violations, "{dialect}: {sql:?}");
    for v in &linted.violations {
        assert_eq!(v.code, "ST06");
        assert_eq!(v.description, DESCRIPTION);
    }
    assert_eq!(linted.fixed, fixed, "{dialect}: {sql:?}");
}

#[test]
fn st06_bands() {
    // The bands: the wildcards, then the simple targets (a reference, a
    // literal, a cast of a simple target), then each other target.
    const CASES: [Case; 19] = [
        (
            "ansi",
            "select a, b + 1 as c, d from t\n",
            &[(1, 1, true)],
            "select a, d, b + 1 as c from t\n",
        ),
        (
            "ansi",
            "select a, * from t\n",
            &[(1, 1, true)],
            "select *, a from t\n",
        ),
        (
            "ansi",
            "select b + 1 as c, a, t.* from t\n",
            &[(1, 1, true)],
            "select t.*, a, b + 1 as c from t\n",
        ),
        (
            "ansi",
            "select *, a, b + 1 as c from t\n",
            &[],
            "select *, a, b + 1 as c from t\n",
        ),
        (
            "ansi",
            "select a + 1 as x, cast(b as int) as y, c::int as z, 1 as one, 'x' as s from t\n",
            &[(1, 1, true)],
            "select cast(b as int) as y, c::int as z, 1 as one, 'x' as s, a + 1 as x from t\n",
        ),
        (
            "ansi",
            "select a + 1, b::int::text as x, (c)::int as z, cast(d as int)::text as w, f(e)::int as v from t\n",
            &[(1, 1, true)],
            "select b::int::text as x, cast(d as int)::text as w, a + 1, (c)::int as z, f(e)::int as v from t\n",
        ),
        (
            "ansi",
            "select a + 1, CAST(b AS int), Cast(c AS int), cast(d + 1 as int), e::int + 1 from t\n",
            &[(1, 1, true)],
            "select CAST(b AS int), Cast(c AS int), cast(d + 1 as int), a + 1, e::int + 1 from t\n",
        ),
        (
            "ansi",
            "select a + 1, null, true, 1.5, 'x', -1, b from t\n",
            &[(1, 1, true)],
            "select null, true, 1.5, 'x', b, a + 1, -1 from t\n",
        ),
        (
            "ansi",
            "select count(*), a, current_date, t.b, \"C\" from t\n",
            &[(1, 1, true)],
            "select a, t.b, \"C\", count(*), current_date from t\n",
        ),
        (
            "ansi",
            "select case when a then 1 end as x, t.a.b, c from t\n",
            &[(1, 1, true)],
            "select t.a.b, c, case when a then 1 end as x from t\n",
        ),
        (
            "ansi",
            "select distinct b + 1 as c, a from t\n",
            &[(1, 1, true)],
            "select distinct a, b + 1 as c from t\n",
        ),
        (
            "ansi",
            "select\n    a\n    + 1 as b,\n    c,\n    max(d)\n        over (partition by e) as f,\n    g\nfrom t\n",
            &[(1, 1, true)],
            "select\n    c,\n    g,\n    a\n    + 1 as b,\n    max(d)\n        over (partition by e) as f\nfrom t\n",
        ),
        (
            "ansi",
            "SELECT (a - b) AS calc, name",
            &[(1, 1, true)],
            "SELECT name, (a - b) AS calc",
        ),
        (
            "ansi",
            "select a + 1 as b, a from t;\nselect 1;\nselect\n  c + 1 as d, c from u;\n",
            &[(1, 1, true), (3, 1, true)],
            "select a, a + 1 as b from t;\nselect 1;\nselect\n  c, c + 1 as d from u;\n",
        ),
        (
            "ansi",
            "select a from (select b + 1 as a, b from t) as s\n",
            &[(1, 16, true)],
            "select a from (select b, b + 1 as a from t) as s\n",
        ),
        (
            "tsql",
            "select top 10 a + 1 as b, c from t\n",
            &[(1, 1, true)],
            "select top 10 c, a + 1 as b from t\n",
        ),
        (
            "postgres",
            "select a::int + 1, b::int, c from t\n",
            &[(1, 1, true)],
            "select b::int, c, a::int + 1 from t\n",
        ),
        (
            "bigquery",
            "select b + 1 as c, * except (a), d from t\n",
            &[(1, 1, true)],
            "select * except (a), d, b + 1 as c from t\n",
        ),
        (
            "snowflake",
            "select a:b::int + 1 as x, a:b::int as y, c from t\n",
            &[(1, 1, true)],
            "select a:b::int as y, c, a:b::int + 1 as x from t\n",
        ),
    ];
    CASES.iter().for_each(check);
}

#[test]
fn st06_statements_that_depend_on_the_order() {
    // A set expression, an insert, and a create table statement above the
    // select clause: no result.
    const CASES: [Case; 4] = [
        (
            "ansi",
            "select a + 1 as b, a from t union all select c, d from u\n",
            &[],
            "select a + 1 as b, a from t union all select c, d from u\n",
        ),
        (
            "ansi",
            "insert into t select a + 1 as b, a from u\n",
            &[],
            "insert into t select a + 1 as b, a from u\n",
        ),
        (
            "ansi",
            "create table t as select a + 1 as b, a from u\n",
            &[],
            "create table t as select a + 1 as b, a from u\n",
        ),
        (
            "ansi",
            "select x from (select a + 1 as b, a from t union select c, d from u) as s\n",
            &[],
            "select x from (select a + 1 as b, a from t union select c, d from u) as s\n",
        ),
    ];
    CASES.iter().for_each(check);
}

#[test]
fn st06_cte_and_set_expression() {
    // No result for a CTE that a set expression reads with a wildcard. The
    // names are compared with no regard to case, with their quotes.
    const CASES: [Case; 9] = [
        (
            "ansi",
            "with T1 as (select a + 1 as b, a from t) select * from t1 union select * from t2\n",
            &[],
            "with T1 as (select a + 1 as b, a from t) select * from t1 union select * from t2\n",
        ),
        (
            "ansi",
            "with t1 as (select a + 1 as b, a from t) select b, a from t1 union select c, d from t2\n",
            &[(1, 13, true)],
            "with t1 as (select a, a + 1 as b from t) select b, a from t1 union select c, d from t2\n",
        ),
        (
            "ansi",
            "with t1 as (select a + 1 as b, a from t) select * from t1\n",
            &[(1, 13, true)],
            "with t1 as (select a, a + 1 as b from t) select * from t1\n",
        ),
        (
            "ansi",
            "with t1 as (select a + 1 as b, a from t) select b, (select * from u) as c from t1 union select c, d from t2\n",
            &[],
            "with t1 as (select a + 1 as b, a from t) select b, (select * from u) as c from t1 union select c, d from t2\n",
        ),
        (
            "ansi",
            "with t1 as (select a + 1 as b, a from t) select b from (select * from t1) as s union select c from t2\n",
            &[],
            "with t1 as (select a + 1 as b, a from t) select b from (select * from t1) as s union select c from t2\n",
        ),
        (
            "ansi",
            "with t1 as (with t2 as (select a + 1 as b, a from t) select b, a from t2) select * from t1 union select * from t3\n",
            &[],
            "with t1 as (with t2 as (select a + 1 as b, a from t) select b, a from t2) select * from t1 union select * from t3\n",
        ),
        (
            "ansi",
            "with t1 as (with t2 as (select a + 1 as b, a from t) select * from t2 union select * from t4) select b from t1\n",
            &[],
            "with t1 as (with t2 as (select a + 1 as b, a from t) select * from t2 union select * from t4) select b from t1\n",
        ),
        (
            "ansi",
            "with t1 as (select a + 1 as b, a from t), t2 as (select * from s.t1 union select * from u) select 1 from t2\n",
            &[(1, 13, true)],
            "with t1 as (select a, a + 1 as b from t), t2 as (select * from s.t1 union select * from u) select 1 from t2\n",
        ),
        (
            "ansi",
            "with \"t1\" as (select a + 1 as b, a from t) select * from \"T1\" union select * from u\n",
            &[],
            "with \"t1\" as (select a + 1 as b, a from t) select * from \"T1\" union select * from u\n",
        ),
    ];
    CASES.iter().for_each(check);
}

#[test]
fn st06_view() {
    // No result for a view with a column list. A bracketed query with a
    // column reference is read as a column list, as in sqlfluff.
    const CASES: [Case; 9] = [
        (
            "ansi",
            "create view v as select a + 1 as b, a from t\n",
            &[(1, 18, true)],
            "create view v as select a, a + 1 as b from t\n",
        ),
        (
            "ansi",
            "create view v (x, y) as select a + 1 as b, a from t\n",
            &[],
            "create view v (x, y) as select a + 1 as b, a from t\n",
        ),
        (
            "ansi",
            "create view v as (select a + 1 as b, a from t)\n",
            &[],
            "create view v as (select a + 1 as b, a from t)\n",
        ),
        (
            "ansi",
            "create view v as (select 1 + 1 as b, 2 as a)\n",
            &[(1, 19, true)],
            "create view v as (select 2 as a, 1 + 1 as b)\n",
        ),
        (
            "tsql",
            "create view v (x, y) as select a + 1 as b, a from t\n",
            &[],
            "create view v (x, y) as select a + 1 as b, a from t\n",
        ),
        (
            "bigquery",
            "create view v (x, y) as select a + 1 as b, a from t\n",
            &[],
            "create view v (x, y) as select a + 1 as b, a from t\n",
        ),
        (
            "clickhouse",
            "create view v (x, y) as select a + 1 as b, a from t\n",
            &[],
            "create view v (x, y) as select a + 1 as b, a from t\n",
        ),
        (
            "clickhouse",
            "create view v as select a + 1 as b, a from t\n",
            &[(1, 18, true)],
            "create view v as select a, a + 1 as b from t\n",
        ),
        (
            "postgres",
            "create materialized view v as select a + 1 as b, a from t\n",
            &[(1, 31, true)],
            "create materialized view v as select a, a + 1 as b from t\n",
        ),
    ];
    CASES.iter().for_each(check);
}

#[test]
fn st06_column_numbers() {
    // A column number in GROUP BY or ORDER BY below the parent of the select
    // clause, but not in a window: a result with no fix.
    const CASES: [Case; 8] = [
        (
            "ansi",
            "select a + 1 as b, a from t group by 1, 2\n",
            &[(1, 1, false)],
            "select a + 1 as b, a from t group by 1, 2\n",
        ),
        (
            "ansi",
            "select a + 1 as b, a from t order by 2 desc\n",
            &[(1, 1, false)],
            "select a + 1 as b, a from t order by 2 desc\n",
        ),
        (
            "ansi",
            "select a + 1 as b, a from t order by a, b\n",
            &[(1, 1, true)],
            "select a, a + 1 as b from t order by a, b\n",
        ),
        (
            "ansi",
            "select sum(a) over (order by 1) as b, a from t\n",
            &[(1, 1, true)],
            "select a, sum(a) over (order by 1) as b from t\n",
        ),
        (
            "ansi",
            "select a + 1 as b, a from (select c from u order by 1) as t\n",
            &[(1, 1, false)],
            "select a + 1 as b, a from (select c from u order by 1) as t\n",
        ),
        (
            "ansi",
            "select a + 1 as b, a from t where a in (select c from u group by 1)\n",
            &[(1, 1, false)],
            "select a + 1 as b, a from t where a in (select c from u group by 1)\n",
        ),
        (
            "ansi",
            "select a from (select b + 1 as a, b from t) as s order by 1\n",
            &[(1, 16, true)],
            "select a from (select b, b + 1 as a from t) as s order by 1\n",
        ),
        (
            "ansi",
            "select a + 1 as b, a from t order by a limit 1\n",
            &[(1, 1, true)],
            "select a, a + 1 as b from t order by a limit 1\n",
        ),
    ];
    CASES.iter().for_each(check);
}

#[test]
fn st06_comments() {
    // A comment next to a target that moves: a result with no fix.
    const CASES: [Case; 24] = [
        (
            "ansi",
            "select\n    a + 1 as b, -- one\n    a\nfrom t\n",
            &[(1, 1, false)],
            "select\n    a + 1 as b, -- one\n    a\nfrom t\n",
        ),
        (
            "ansi",
            "select\n    a + 1 as b,\n    a -- two\nfrom t\n",
            &[(1, 1, false)],
            "select\n    a + 1 as b,\n    a -- two\nfrom t\n",
        ),
        (
            "ansi",
            "select\n    a, -- one\n    b + 1 as c,\n    d\nfrom t\n",
            &[(1, 1, true)],
            "select\n    a, -- one\n    d,\n    b + 1 as c\nfrom t\n",
        ),
        (
            "ansi",
            "select\n    a,\n    -- one\n    b + 1 as c,\n    d\nfrom t\n",
            &[(1, 1, false)],
            "select\n    a,\n    -- one\n    b + 1 as c,\n    d\nfrom t\n",
        ),
        (
            "ansi",
            "select\n    -- one\n    a,\n    b + 1 as c,\n    d\nfrom t\n",
            &[(1, 1, true)],
            "select\n    -- one\n    a,\n    d,\n    b + 1 as c\nfrom t\n",
        ),
        (
            "ansi",
            "select\n    a, /* x\n    y */ b + 1 as c,\n    d\nfrom t\n",
            &[(1, 1, false)],
            "select\n    a, /* x\n    y */ b + 1 as c,\n    d\nfrom t\n",
        ),
        (
            "ansi",
            "select\n    a, /* x\n    y */\n    b + 1 as c,\n    d\nfrom t\n",
            &[(1, 1, false)],
            "select\n    a, /* x\n    y */\n    b + 1 as c,\n    d\nfrom t\n",
        ),
        (
            "ansi",
            "select\n    a /* x */,\n    b + 1 as c,\n    d\nfrom t\n",
            &[(1, 1, true)],
            "select\n    a /* x */,\n    d,\n    b + 1 as c\nfrom t\n",
        ),
        (
            "ansi",
            "select a, /* x */ b + 1 as c, d from t\n",
            &[(1, 1, false)],
            "select a, /* x */ b + 1 as c, d from t\n",
        ),
        (
            "ansi",
            "select /* x */ a, b + 1 as c, d from t\n",
            &[(1, 1, true)],
            "select /* x */ a, d, b + 1 as c from t\n",
        ),
        (
            "ansi",
            "select a, b + 1 as c, d /* x */ from t\n",
            &[(1, 1, false)],
            "select a, b + 1 as c, d /* x */ from t\n",
        ),
        (
            "ansi",
            "select a, b + 1 as c, d from t /* x */\n",
            &[(1, 1, true)],
            "select a, d, b + 1 as c from t /* x */\n",
        ),
        (
            "ansi",
            "select a, b + 1 as c, d\n-- x\nfrom t\n",
            &[(1, 1, true)],
            "select a, d, b + 1 as c\n-- x\nfrom t\n",
        ),
        (
            "ansi",
            "select a, b + 1 as c, d -- x\n",
            &[(1, 1, false)],
            "select a, b + 1 as c, d -- x\n",
        ),
        (
            "ansi",
            "select a, b + 1 as c, d -- x",
            &[(1, 1, false)],
            "select a, b + 1 as c, d -- x",
        ),
        (
            "ansi",
            "select a, b + /* in */ 1 as c, d from t\n",
            &[(1, 1, true)],
            "select a, d, b + /* in */ 1 as c from t\n",
        ),
        (
            "ansi",
            "select x from (select a, b + 1 as c, d) as s -- x\n",
            &[(1, 16, true)],
            "select x from (select a, d, b + 1 as c) as s -- x\n",
        ),
        (
            "ansi",
            "select x from (select a, b + 1 as c, d -- x\n) as s\n",
            &[(1, 16, false)],
            "select x from (select a, b + 1 as c, d -- x\n) as s\n",
        ),
        (
            "ansi",
            "select x from (select a, b + 1 as c, d /* x */) as s\n",
            &[(1, 16, false)],
            "select x from (select a, b + 1 as c, d /* x */) as s\n",
        ),
        (
            "ansi",
            "with c as (\n    select a, b + 1 as c, d /* x */\n)\nselect * from c\n",
            &[(2, 5, false)],
            "with c as (\n    select a, b + 1 as c, d /* x */\n)\nselect * from c\n",
        ),
        (
            "ansi",
            "with c as (\n    select a, b + 1 as c, d\n) -- x\nselect * from c\n",
            &[(2, 5, true)],
            "with c as (\n    select a, d, b + 1 as c\n) -- x\nselect * from c\n",
        ),
        (
            "ansi",
            "select\n    b + 1 as c,\n    a\n    -- x\n    ,\nfrom t\n",
            &[(1, 1, false)],
            "select\n    b + 1 as c,\n    a\n    -- x\n    ,\nfrom t\n",
        ),
        (
            "ansi",
            "select\n    a,\n    b + 1 as c,\n\n    -- x\n\n    d,\n    e\nfrom t\n",
            &[(1, 1, false)],
            "select\n    a,\n    b + 1 as c,\n\n    -- x\n\n    d,\n    e\nfrom t\n",
        ),
        (
            "ansi",
            "select\n    a,\n    b + 1 as c, -- x\n    d,\n    e + 1,\n    f\nfrom t\n",
            &[(1, 1, false)],
            "select\n    a,\n    b + 1 as c, -- x\n    d,\n    e + 1,\n    f\nfrom t\n",
        ),
    ];
    CASES.iter().for_each(check);
}

/// A select clause in a select target. The violations, their fixable
/// state, and the fixed text are those of sqlfluff. sqlfluff gives each
/// violation with its own fixes. If another result moves the target of the
/// select clause, the edits overlap. Then sqll gives the violation with the
/// fix that moves the target, and a later loop gives its own fixes.
#[test]
fn st06_select_clause_in_a_select_target() {
    const CASES: [Case; 4] = [
        // No result moves the target of the select clause.
        (
            "ansi",
            "select a + 1, b, (select d + 1 as y, d from u) as z from t\n",
            &[(1, 1, true), (1, 19, true)],
            "select b, a + 1, (select d, d + 1 as y from u) as z from t\n",
        ),
        (
            "ansi",
            "select b + 1 as x, (select d + 1 as y, d from u) as z, a from t\n",
            &[(1, 1, true), (1, 21, true)],
            "select a, b + 1 as x, (select d, d + 1 as y from u) as z from t\n",
        ),
        // 3 levels: the fix needs 3 loops.
        (
            "ansi",
            "select (select (select f + 1, f from w) as g, e from v) as z, a from t\n",
            &[(1, 1, true), (1, 9, true), (1, 17, true)],
            "select a, (select e, (select f, f + 1 from w) as g from v) as z from t\n",
        ),
        (
            "ansi",
            "select (select d + 1 as y, d from u) as z, cast((select f + 1, f from w) as int) as g from t\n",
            &[(1, 1, true), (1, 9, true), (1, 50, true)],
            "select cast((select f, f + 1 from w) as int) as g, (select d, d + 1 as y from u) as z from t\n",
        ),
    ];
    CASES.iter().for_each(check);

    // The edits of each violation. Case 1: each violation has its own
    // edits, as in sqlfluff. Case 2: the second violation has the edit of
    // the first one that moves its target (sqlfluff: "d" at 27..37 and
    // "d + 1 as y" at 39..40).
    let edits = |sql: &str| -> Vec<Vec<(std::ops::Range<usize>, String)>> {
        lint("ansi", sql)
            .expect("a lint")
            .violations
            .iter()
            .map(|v| {
                v.fixes
                    .iter()
                    .map(|e| (e.range.clone(), e.text.clone()))
                    .collect()
            })
            .collect()
    };
    assert_eq!(
        edits(CASES[0].1),
        [
            vec![(7..12, "b".to_string()), (14..15, "a + 1".to_string())],
            vec![
                (25..35, "d".to_string()),
                (37..38, "d + 1 as y".to_string())
            ],
        ]
    );
    let target = "(select d + 1 as y, d from u) as z".to_string();
    assert_eq!(
        edits(CASES[1].1),
        [
            vec![
                (7..17, "a".to_string()),
                (19..53, "b + 1 as x".to_string()),
                (55..56, target.clone()),
            ],
            vec![(55..56, target)],
        ]
    );
}

/// sqlfluff asserts that a CTE has an identifier child. The snowflake CTE
/// `IDENTIFIER('x')` has none: sqlfluff gives an "Unexpected exception"
/// violation of ST06 (an `AssertionError`), and sqll fails closed.
#[test]
fn st06_fails_closed_for_a_cte_with_no_identifier_child() {
    let sql = "WITH IDENTIFIER('x') AS (SELECT a + 1 AS b, a FROM t)\nSELECT 1 FROM x\n";
    assert_eq!(
        lint("snowflake", sql).err(),
        Some(LintError::Unsupported(
            "rule ST06: a common table expression with no identifier child (sqlfluff raises an \
             exception)"
                .into()
        ))
    );
    // The same CTE with an identifier.
    check(&(
        "snowflake",
        "WITH x AS (SELECT a + 1 AS b, a FROM t)\nSELECT 1 FROM x\n",
        &[(1, 12, true)],
        "WITH x AS (SELECT a, a + 1 AS b FROM t)\nSELECT 1 FROM x\n",
    ));
}
