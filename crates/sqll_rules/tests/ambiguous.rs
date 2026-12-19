//! Tests of the rules AM01, AM02, and AM03 (S5). New sqll code.
//!
//! Each expected result (the line and the position of each violation, the
//! description, and the fixed text) is the output of the pinned sqlfluff
//! 4.4.0 (the tool venv) for the same SQL, dialect, and rule, with the raw
//! templater: `Linter.lint_string(sql, fix=True)`. The fix runs through the
//! fix loop of sqll_lint.

use std::str::FromStr;

use sqll_config::{Config, Table, Value};
use sqll_lint::{LintSettings, Linter, Registry, TemplaterParser};
use sqll_source::TemplaterConfig;
use sqll_syntax::{Dialect, ParseOptions};
use sqll_templater::RawTemplater;

/// A case: the dialect, the SQL, the line and the position of each
/// violation, and the SQL after the fix.
type Case = (
    &'static str,
    &'static str,
    &'static [(usize, usize)],
    &'static str,
);

/// Lint and fix the SQL with one rule, and compare with the case.
fn check(code: &str, description: &str, fixable: bool, case: &Case) {
    let (dialect, sql, positions, fixed) = *case;
    let overrides: Table = [
        ("rules".to_string(), Value::str(code)),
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
    let linted = linter.lint(sql, &mut parser, true).expect("a lint");
    assert!(linted.parse_errors.is_empty(), "{:?}", linted.parse_errors);
    assert!(linted.warnings.is_empty(), "{:?}", linted.warnings);
    let got: Vec<(usize, usize)> = linted
        .violations
        .iter()
        .map(|v| (v.start.line, v.start.pos))
        .collect();
    assert_eq!(got, positions, "{code} {dialect}: {sql:?}");
    for v in &linted.violations {
        assert_eq!(v.code, code);
        assert_eq!(v.description, description);
        assert_eq!(v.fixable(), fixable, "{v:?}");
    }
    assert_eq!(linted.fixed, fixed, "{code} {dialect}: {sql:?}");
}

#[test]
fn am01_distinct_with_group_by() {
    // The DISTINCT keyword and the GROUP BY clause must be of the same
    // SELECT statement. AM01 has no fix.
    const CASES: [Case; 9] = [
        (
            "ansi",
            "select distinct a from b group by a\n",
            &[(1, 8)],
            "select distinct a from b group by a\n",
        ),
        (
            "ansi",
            "select a, count(distinct b) as c from t group by a\n",
            &[],
            "select a, count(distinct b) as c from t group by a\n",
        ),
        (
            "ansi",
            "select distinct a from t where b in (select b from u group by b)\n",
            &[],
            "select distinct a from t where b in (select b from u group by b)\n",
        ),
        (
            "ansi",
            "SELECT DISTINCT a FROM (SELECT DISTINCT b AS a FROM c GROUP BY b) AS d GROUP BY a\n",
            &[(1, 8), (1, 32)],
            "SELECT DISTINCT a FROM (SELECT DISTINCT b AS a FROM c GROUP BY b) AS d GROUP BY a\n",
        ),
        (
            "ansi",
            "select distinct a from (select b as a from c group by b) as d\n",
            &[],
            "select distinct a from (select b as a from c group by b) as d\n",
        ),
        (
            "ansi",
            "select a from b group by a having count(distinct c) > 1\n",
            &[],
            "select a from b group by a having count(distinct c) > 1\n",
        ),
        (
            "ansi",
            "SELECT ALL a FROM t GROUP BY a\n",
            &[],
            "SELECT ALL a FROM t GROUP BY a\n",
        ),
        (
            "ansi",
            "select a from b where c in (select distinct c from d) group by a\n",
            &[],
            "select a from b where c in (select distinct c from d) group by a\n",
        ),
        (
            "postgres",
            "SELECT DISTINCT ON (a) a, b FROM t GROUP BY a, b\n",
            &[(1, 8)],
            "SELECT DISTINCT ON (a) a, b FROM t GROUP BY a, b\n",
        ),
    ];
    for case in &CASES {
        check(
            "AM01",
            "Ambiguous use of 'DISTINCT' in a 'SELECT' statement with 'GROUP BY'.",
            false,
            case,
        );
    }
}

const AM02: &str = "'UNION [DISTINCT|ALL]' is preferred over just 'UNION'.";

#[test]
fn am02_runs_only_for_the_dialects_of_its_list() {
    const SQL: &str = "SELECT a FROM t\nUNION\nSELECT a FROM u\n";
    const FIXED: &str = "SELECT a FROM t\nUNION DISTINCT\nSELECT a FROM u\n";
    // bigquery is in the list of the rule, but its parser refuses a UNION
    // with no DISTINCT or ALL (sqlfluff: an unparsable section).
    const WITH_RULE: [&str; 9] = [
        "ansi",
        "clickhouse",
        "databricks",
        "db2",
        "hive",
        "mysql",
        "redshift",
        "snowflake",
        "trino",
    ];
    const NO_RULE: [&str; 18] = [
        "athena",
        "doris",
        "duckdb",
        "exasol",
        "flink",
        "greenplum",
        "impala",
        "mariadb",
        "materialize",
        "oracle",
        "postgres",
        "soql",
        "sparksql",
        "sqlite",
        "starrocks",
        "teradata",
        "tsql",
        "vertica",
    ];
    for dialect in WITH_RULE {
        check("AM02", AM02, true, &(dialect, SQL, &[(2, 1)], FIXED));
    }
    for dialect in NO_RULE {
        check("AM02", AM02, true, &(dialect, SQL, &[], SQL));
    }
}

#[test]
fn am02_union() {
    // The new keyword is in upper case only if the UNION keyword is all in
    // upper case. A set operator with ALL or DISTINCT in its text, or with
    // no UNION, has no violation.
    const CASES: [Case; 8] = [
        (
            "ansi",
            "select a from t union select a from u union all select a from v Union select a from w\n",
            &[(1, 17), (1, 65)],
            "select a from t union distinct select a from u union all select a from v Union distinct select a from w\n",
        ),
        (
            "ansi",
            "SELECT a FROM t UNION\nALL SELECT a FROM u\n",
            &[],
            "SELECT a FROM t UNION\nALL SELECT a FROM u\n",
        ),
        (
            "ansi",
            "SELECT a FROM t UNION /* c */ DISTINCT SELECT a FROM u\n",
            &[],
            "SELECT a FROM t UNION /* c */ DISTINCT SELECT a FROM u\n",
        ),
        (
            "ansi",
            "SELECT a FROM t INTERSECT SELECT a FROM u EXCEPT SELECT a FROM v\n",
            &[],
            "SELECT a FROM t INTERSECT SELECT a FROM u EXCEPT SELECT a FROM v\n",
        ),
        (
            "ansi",
            "SELECT a FROM t UNION (SELECT a FROM u UNION SELECT a FROM v)\n",
            &[(1, 17), (1, 40)],
            "SELECT a FROM t UNION DISTINCT (SELECT a FROM u UNION DISTINCT SELECT a FROM v)\n",
        ),
        (
            "ansi",
            "SELECT a FROM t uNION SELECT a FROM u\n",
            &[(1, 17)],
            "SELECT a FROM t uNION distinct SELECT a FROM u\n",
        ),
        (
            "bigquery",
            "SELECT a FROM t UNION ALL BY NAME SELECT a FROM u\n",
            &[],
            "SELECT a FROM t UNION ALL BY NAME SELECT a FROM u\n",
        ),
        (
            "bigquery",
            "SELECT a FROM t UNION DISTINCT BY NAME SELECT a FROM u\n",
            &[],
            "SELECT a FROM t UNION DISTINCT BY NAME SELECT a FROM u\n",
        ),
    ];
    for case in &CASES {
        check("AM02", AM02, true, case);
    }
}

#[test]
fn am03_order_by() {
    // As in sqlfluff: only a column reference is a column of the rule, and
    // a comma with no column reference before it does not reset the order
    // (`ORDER BY 1 DESC, a`: the column `a` has the order DESC).
    const CASES: [Case; 11] = [
        ("ansi", "SELECT * FROM t ORDER BY 1 DESC, a\n", &[], "SELECT * FROM t ORDER BY 1 DESC, a\n"),
        (
            "ansi",
            "SELECT * FROM t ORDER BY 1 DESC, a, b\n",
            &[(1, 17)],
            "SELECT * FROM t ORDER BY 1 DESC, a, b ASC\n",
        ),
        (
            "ansi",
            "SELECT * FROM t ORDER BY a, b DESC, c\n",
            &[(1, 17)],
            "SELECT * FROM t ORDER BY a ASC, b DESC, c ASC\n",
        ),
        (
            "ansi",
            "select * from t order by a desc, b\n",
            &[(1, 17)],
            "select * from t order by a desc, b ASC\n",
        ),
        (
            "ansi",
            "SELECT a, ROW_NUMBER() OVER (ORDER BY b, c DESC) AS r FROM t ORDER BY a DESC, b\n",
            &[(1, 30), (1, 62)],
            "SELECT a, ROW_NUMBER() OVER (ORDER BY b ASC, c DESC) AS r FROM t ORDER BY a DESC, b ASC\n",
        ),
        (
            "ansi",
            "SELECT * FROM t ORDER BY a + 1 DESC, b\n",
            &[],
            "SELECT * FROM t ORDER BY a + 1 DESC, b\n",
        ),
        (
            "ansi",
            "SELECT * FROM t ORDER BY a, b + 1 DESC\n",
            &[],
            "SELECT * FROM t ORDER BY a, b + 1 DESC\n",
        ),
        (
            "ansi",
            "SELECT * FROM t ORDER BY a NULLS FIRST, b DESC\n",
            &[(1, 17)],
            "SELECT * FROM t ORDER BY a ASC NULLS FIRST, b DESC\n",
        ),
        (
            "ansi",
            "SELECT * FROM t ORDER BY a /* c */, b DESC\n",
            &[(1, 17)],
            "SELECT * FROM t ORDER BY a ASC /* c */, b DESC\n",
        ),
        (
            "ansi",
            "SELECT * FROM t ORDER BY a, b Desc, t.c\n",
            &[(1, 17)],
            "SELECT * FROM t ORDER BY a ASC, b Desc, t.c ASC\n",
        ),
        (
            "ansi",
            "SELECT * FROM t ORDER BY a ASC, b + 1, c\n",
            &[(1, 17)],
            "SELECT * FROM t ORDER BY a ASC, b + 1, c ASC\n",
        ),
    ];
    for case in &CASES {
        check(
            "AM03",
            "Ambiguous order by clause. Order by clauses should specify order direction for \
             ALL columns or NO columns.",
            true,
            case,
        );
    }
}
