//! Tests of the rule CV12 (S5). New sqll code.
//!
//! Each expected result (the line and the position of each violation, if
//! it has a fix, and the fixed text) is the output of the pinned sqlfluff
//! 4.4.0 (the tool venv) for the same SQL, dialect, and rule, with the raw
//! templater: `Linter.lint_string(sql, fix=True)`. The fix runs through the
//! fix loop of sqll_lint.

use std::str::FromStr;

use sqll_config::{Config, Table, Value};
use sqll_lint::{LintError, LintSettings, LintedFile, Linter, Registry, TemplaterParser};
use sqll_source::TemplaterConfig;
use sqll_syntax::{Dialect, ParseOptions};
use sqll_templater::RawTemplater;

const DESCRIPTION: &str = "Use `JOIN ... ON ...` instead of `WHERE ...` for join conditions.";

/// A case: the dialect, the SQL, the line, the position, and the fixable
/// flag of each violation, and the SQL after the fix.
type Case = (
    &'static str,
    &'static str,
    &'static [(usize, usize, bool)],
    &'static str,
);

/// Lint the SQL with CV12, and fix it if `fix` is true.
fn lint(dialect: &str, sql: &str, fix: bool) -> Result<LintedFile, LintError> {
    let overrides: Table = [
        ("rules".to_string(), Value::str("CV12")),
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
    let linted = linter.lint(sql, &mut parser, fix)?;
    assert!(linted.parse_errors.is_empty(), "{:?}", linted.parse_errors);
    for v in &linted.violations {
        assert_eq!(v.code, "CV12");
        assert_eq!(v.description, DESCRIPTION);
    }
    Ok(linted)
}

fn violations(linted: &LintedFile) -> Vec<(usize, usize, bool)> {
    linted
        .violations
        .iter()
        .map(|v| (v.start.line, v.start.pos, v.fixable()))
        .collect()
}

fn check(cases: &[Case]) {
    for &(dialect, sql, expected, fixed) in cases {
        let linted = lint(dialect, sql, true).expect("a lint");
        assert!(linted.warnings.is_empty(), "{:?}", linted.warnings);
        assert_eq!(violations(&linted), expected, "{dialect}: {sql:?}");
        assert_eq!(linted.fixed, fixed, "{dialect}: {sql:?}");
        // The fixed text has no violation with a fix.
        let again = lint(dialect, fixed, true).expect("a lint");
        assert_eq!(again.fixed, fixed, "{dialect}: {fixed:?}");
    }
}

#[test]
fn cv12_moves_the_conditions_of_a_join() {
    check(&[
        // The alias of a table, with no regard to case.
        (
            "ansi",
            "SELECT f.a FROM foo AS f JOIN bar b WHERE F.x = B.y AND f.c = 1\n",
            &[(1, 26, true), (1, 43, true)],
            "SELECT f.a FROM foo AS f JOIN bar b ON F.x = B.y WHERE f.c = 1\n",
        ),
        // Each condition goes to the join of its own table.
        (
            "ansi",
            "SELECT a.x FROM a JOIN b JOIN c WHERE a.x = c.x AND a.y = b.y\n",
            &[(1, 19, true), (1, 26, true), (1, 33, true)],
            "SELECT a.x FROM a JOIN b ON a.y = b.y JOIN c ON a.x = c.x\n",
        ),
        // A condition with a table of a later join does not go to the
        // first join.
        (
            "ansi",
            "SELECT a.x FROM a JOIN b JOIN c WHERE b.x = c.x AND c.z = a.z\n",
            &[(1, 19, false), (1, 26, true), (1, 33, true)],
            "SELECT a.x FROM a JOIN b JOIN c ON b.x = c.x AND c.z = a.z\n",
        ),
        // A condition goes only to the join of one of its tables: the
        // condition of the NATURAL JOIN stays.
        (
            "ansi",
            "SELECT * FROM a NATURAL JOIN b JOIN c WHERE a.k = b.k AND a.m = c.m\n",
            &[(1, 32, true), (1, 45, true)],
            "SELECT * FROM a NATURAL JOIN b JOIN c ON a.m = c.m WHERE a.k = b.k\n",
        ),
        // The new operator between 2 conditions is `AND` in upper case.
        (
            "ansi",
            "SELECT foo.a FROM foo JOIN bar WHERE foo.y = 1 and foo.x = bar.x and foo.z = 2\n",
            &[(1, 23, true), (1, 38, true)],
            "SELECT foo.a FROM foo JOIN bar ON foo.x = bar.x WHERE foo.y = 1 AND foo.z = 2\n",
        ),
        (
            "ansi",
            "select foo.a from foo join bar where foo.x = bar.x\nand foo.y = bar.y\n",
            &[(1, 23, true), (1, 32, true)],
            "select foo.a from foo join bar ON foo.x = bar.x\nAND foo.y = bar.y\n",
        ),
        // The alias of a table hides its name.
        (
            "ansi",
            "SELECT a.x FROM a JOIN b AS a2 WHERE a.x = a2.x AND a.y = b.y\n",
            &[(1, 19, true), (1, 38, true)],
            "SELECT a.x FROM a JOIN b AS a2 ON a.x = a2.x WHERE a.y = b.y\n",
        ),
        // A table name is not a prefix of another table name.
        (
            "ansi",
            "SELECT a.x FROM a JOIN b WHERE a.x = b.x AND a.y = ab.y\n",
            &[(1, 19, true), (1, 32, true)],
            "SELECT a.x FROM a JOIN b ON a.x = b.x WHERE a.y = ab.y\n",
        ),
        (
            "ansi",
            "SELECT a.x FROM a JOIN b WHERE ab.x = b.x\n",
            &[(1, 19, false)],
            "SELECT a.x FROM a JOIN b WHERE ab.x = b.x\n",
        ),
        // 2 tables in the FROM clause.
        (
            "ansi",
            "SELECT a.x FROM a, b JOIN c WHERE a.x = c.x AND b.y = c.y AND a.z = b.z\n",
            &[(1, 22, true), (1, 35, true)],
            "SELECT a.x FROM a, b JOIN c ON a.x = c.x AND b.y = c.y WHERE a.z = b.z\n",
        ),
        // The AND of BETWEEN is no binary operator.
        (
            "ansi",
            "SELECT a.x FROM a JOIN b WHERE a.x = b.x AND a.y BETWEEN b.lo AND b.hi\n",
            &[(1, 19, true), (1, 26, true)],
            "SELECT a.x FROM a JOIN b ON a.x = b.x AND a.y BETWEEN b.lo AND b.hi\n",
        ),
        (
            "ansi",
            "SELECT a.x FROM a JOIN b WHERE NOT a.x = b.x\n",
            &[(1, 19, true), (1, 26, true)],
            "SELECT a.x FROM a JOIN b ON NOT a.x = b.x\n",
        ),
        (
            "ansi",
            "SELECT a.x FROM s.a JOIN s.b WHERE s.a.x = s.b.x\n",
            &[(1, 21, true), (1, 30, true)],
            "SELECT a.x FROM s.a JOIN s.b ON s.a.x = s.b.x\n",
        ),
        (
            "ansi",
            "SELECT \"Foo\".a FROM \"Foo\" JOIN bar WHERE \"Foo\".x = bar.y\n",
            &[(1, 27, true), (1, 36, true)],
            "SELECT \"Foo\".a FROM \"Foo\" JOIN bar ON \"Foo\".x = bar.y\n",
        ),
        // A join in a bracketed join: the outer join has no fix.
        (
            "ansi",
            "SELECT a.x FROM a JOIN (b JOIN c) WHERE a.x = c.x\n",
            &[(1, 19, false), (1, 27, true), (1, 35, true)],
            "SELECT a.x FROM a JOIN (b JOIN c ON a.x = c.x)\n",
        ),
        // Each SELECT statement is examined: a CTE and a set expression.
        (
            "ansi",
            "WITH q AS (SELECT a.x FROM a JOIN b WHERE a.x = b.x) \
             SELECT q.x FROM q INNER JOIN r WHERE q.x = r.x;\n",
            &[(1, 30, true), (1, 37, true), (1, 72, true), (1, 85, true)],
            "WITH q AS (SELECT a.x FROM a JOIN b ON a.x = b.x) \
             SELECT q.x FROM q INNER JOIN r ON q.x = r.x;\n",
        ),
        (
            "ansi",
            "SELECT a.x FROM a JOIN b WHERE a.x = b.x UNION ALL \
             SELECT c.x FROM c JOIN d WHERE c.x = d.x\n",
            &[(1, 19, true), (1, 26, true), (1, 70, true), (1, 77, true)],
            "SELECT a.x FROM a JOIN b ON a.x = b.x UNION ALL \
             SELECT c.x FROM c JOIN d ON c.x = d.x\n",
        ),
    ]);
}

#[test]
fn cv12_keeps_the_white_space_and_the_comments_of_sqlfluff() {
    check(&[
        // The new line after the condition that stays is in its
        // subexpression.
        (
            "ansi",
            "SELECT foo.a FROM foo JOIN bar\nWHERE\n    foo.z = 1\n    AND foo.x = bar.y\n",
            &[(1, 23, true), (3, 5, true)],
            "SELECT foo.a FROM foo JOIN bar ON foo.x = bar.y\nWHERE\n    foo.z = 1\n\n",
        ),
        (
            "ansi",
            "SELECT a.x FROM a JOIN b WHERE a.x = b.x AND\n    a.y = 1\n",
            &[(1, 19, true), (1, 32, true)],
            "SELECT a.x FROM a JOIN b ON a.x = b.x WHERE \n    a.y = 1\n",
        ),
        (
            "ansi",
            "SELECT a.x FROM a JOIN b WHERE a.y = 2 -- c1\n    AND a.x = b.x -- c2\n",
            &[(1, 19, true), (1, 32, true)],
            "SELECT a.x FROM a JOIN b ON a.x = b.x WHERE a.y = 2 -- c1\n -- c2\n",
        ),
        // The delete of the WHERE clause also deletes the white space
        // before it, and not the new line before that.
        (
            "ansi",
            "SELECT a.x FROM a JOIN b\n    WHERE a.x = b.x\n",
            &[(1, 19, true), (2, 5, true)],
            "SELECT a.x FROM a JOIN b ON a.x = b.x\n\n",
        ),
        // It also deletes a new line before it.
        (
            "ansi",
            "SELECT foo.a FROM foo JOIN bar\nWHERE foo.x = bar.x\n",
            &[(1, 23, true), (2, 1, true)],
            "SELECT foo.a FROM foo JOIN bar ON foo.x = bar.x\n",
        ),
        (
            "ansi",
            "SELECT foo.a FROM foo JOIN bar WHERE foo.x = bar.y GROUP BY foo.a\n",
            &[(1, 23, true), (1, 32, true)],
            "SELECT foo.a FROM foo JOIN bar ON foo.x = bar.y GROUP BY foo.a\n",
        ),
    ]);
}

#[test]
fn cv12_gives_no_fix() {
    check(&[
        (
            "ansi",
            "SELECT a.x FROM a JOIN b WHERE a.x = b.x OR a.y = b.y\n",
            &[(1, 19, false)],
            "SELECT a.x FROM a JOIN b WHERE a.x = b.x OR a.y = b.y\n",
        ),
        (
            "ansi",
            "SELECT a.x FROM a JOIN b WHERE a.x = b.x + 1\n",
            &[(1, 19, false)],
            "SELECT a.x FROM a JOIN b WHERE a.x = b.x + 1\n",
        ),
        // The expression is in a bracket: the WHERE clause has no
        // expression child.
        (
            "ansi",
            "SELECT a.x FROM a JOIN b WHERE (a.x = b.x)\n",
            &[(1, 19, false)],
            "SELECT a.x FROM a JOIN b WHERE (a.x = b.x)\n",
        ),
        // A binary operator in a subquery of the WHERE clause.
        (
            "ansi",
            "SELECT a.x FROM a JOIN b WHERE a.x = b.x \
             AND EXISTS (SELECT 1 FROM c WHERE c.i = a.i OR c.j = 1)\n",
            &[(1, 19, false)],
            "SELECT a.x FROM a JOIN b WHERE a.x = b.x \
             AND EXISTS (SELECT 1 FROM c WHERE c.i = a.i OR c.j = 1)\n",
        ),
        // A condition with one qualified column is no join condition. The
        // columns of a subquery do not count.
        (
            "ansi",
            "SELECT foo.a FROM foo JOIN bar WHERE bar.x > 3\n",
            &[(1, 23, false)],
            "SELECT foo.a FROM foo JOIN bar WHERE bar.x > 3\n",
        ),
        (
            "ansi",
            "SELECT a.x FROM a JOIN b WHERE b.y IN (SELECT a.z FROM t)\n",
            &[(1, 19, false)],
            "SELECT a.x FROM a JOIN b WHERE b.y IN (SELECT a.z FROM t)\n",
        ),
        (
            "ansi",
            "SELECT a.x FROM a LEFT OUTER JOIN b WHERE a.x = b.x\n",
            &[(1, 19, false)],
            "SELECT a.x FROM a LEFT OUTER JOIN b WHERE a.x = b.x\n",
        ),
    ]);
}

#[test]
fn cv12_does_not_examine_some_joins() {
    check(&[
        // A join with the function UNNEST, also in lower case.
        (
            "ansi",
            "SELECT t.user_id FROM t JOIN UNNEST(t.purchases) AS u JOIN v \
             WHERE t.x = v.x AND u.y = v.y\n",
            &[(1, 55, true), (1, 68, true)],
            "SELECT t.user_id FROM t JOIN UNNEST(t.purchases) AS u JOIN v \
             ON t.x = v.x WHERE u.y = v.y\n",
        ),
        (
            "bigquery",
            "SELECT t.user_id FROM t JOIN unnest(t.purchases) AS u JOIN v WHERE t.x = v.x\n",
            &[(1, 55, true), (1, 62, true)],
            "SELECT t.user_id FROM t JOIN unnest(t.purchases) AS u JOIN v ON t.x = v.x\n",
        ),
        // CROSS, USING, and APPLY. The table of such a join is known to
        // the later joins.
        (
            "ansi",
            "SELECT foo.a FROM foo CROSS JOIN bar JOIN baz WHERE bar.x = baz.x\n",
            &[(1, 38, true), (1, 47, true)],
            "SELECT foo.a FROM foo CROSS JOIN bar JOIN baz ON bar.x = baz.x\n",
        ),
        (
            "snowflake",
            "SELECT foo.id FROM foo JOIN bar USING (id) JOIN baz WHERE foo.id = baz.id\n",
            &[(1, 44, true), (1, 53, true)],
            "SELECT foo.id FROM foo JOIN bar USING (id) JOIN baz ON foo.id = baz.id\n",
        ),
        (
            "tsql",
            "SELECT foo.a FROM foo OUTER APPLY bar(foo.a) AS bar JOIN baz \
             WHERE bar.x = baz.x;\n",
            &[(1, 53, true), (1, 62, true)],
            "SELECT foo.a FROM foo OUTER APPLY bar(foo.a) AS bar JOIN baz \
             ON bar.x = baz.x;\n",
        ),
        // A join with a condition.
        (
            "ansi",
            "SELECT a.x FROM a INNER JOIN b LEFT JOIN c ON b.i = c.i WHERE a.x = b.x\n",
            &[(1, 19, true), (1, 57, true)],
            "SELECT a.x FROM a INNER JOIN b ON a.x = b.x LEFT JOIN c ON b.i = c.i\n",
        ),
    ]);
}

#[test]
fn cv12_in_other_dialects() {
    check(&[
        (
            "tsql",
            "SELECT a.x FROM a JOIN b AS [b c] WHERE a.x = [b c].x;\n",
            &[(1, 19, true), (1, 35, true)],
            "SELECT a.x FROM a JOIN b AS [b c] ON a.x = [b c].x;\n",
        ),
        (
            "bigquery",
            "SELECT a.x FROM a JOIN b WHERE a.x = b.x \
             QUALIFY ROW_NUMBER() OVER (PARTITION BY a.x ORDER BY a.y) = 1\n",
            &[(1, 19, true), (1, 26, true)],
            "SELECT a.x FROM a JOIN b ON a.x = b.x \
             QUALIFY ROW_NUMBER() OVER (PARTITION BY a.x ORDER BY a.y) = 1\n",
        ),
        (
            "postgres",
            "SELECT a.x FROM a JOIN LATERAL (SELECT b.x FROM b) AS l \
             WHERE a.x = l.x AND a.y::int = 1\n",
            &[(1, 19, true), (1, 63, true)],
            "SELECT a.x FROM a JOIN LATERAL (SELECT b.x FROM b) AS l \
             ON a.x = l.x WHERE a.y::int = 1\n",
        ),
        (
            "snowflake",
            "SELECT a.x FROM a INNER JOIN b WHERE a.x = b.x AND a.v:k::string = 'x'\n",
            &[(1, 19, true), (1, 38, true)],
            "SELECT a.x FROM a INNER JOIN b ON a.x = b.x WHERE a.v:k::string = 'x'\n",
        ),
        (
            "sparksql",
            "SELECT a.x FROM a LEFT SEMI JOIN b WHERE a.x = b.x AND a.y = 1\n",
            &[(1, 19, true), (1, 42, true)],
            "SELECT a.x FROM a LEFT SEMI JOIN b ON a.x = b.x WHERE a.y = 1\n",
        ),
        (
            "duckdb",
            "SELECT a.x FROM a ASOF JOIN b WHERE a.x = b.x\n",
            &[(1, 19, true), (1, 31, true)],
            "SELECT a.x FROM a ASOF JOIN b ON a.x = b.x\n",
        ),
        (
            "clickhouse",
            "SELECT a.x FROM a ANY INNER JOIN b WHERE a.x = b.x\n",
            &[(1, 19, true), (1, 36, true)],
            "SELECT a.x FROM a ANY INNER JOIN b ON a.x = b.x\n",
        ),
        (
            "oracle",
            "SELECT a.x FROM a JOIN b WHERE a.x = b.x(+)\n",
            &[(1, 19, true), (1, 26, true)],
            "SELECT a.x FROM a JOIN b ON a.x = b.x(+)\n",
        ),
    ]);
}

/// sqlfluff makes an expression segment of the conditions of the new ON
/// clause. If they start or end with a new line or a comment, sqlfluff
/// raises an exception and gives an "Unexpected exception" violation with
/// no fix. sqll fails closed (docs/interfaces/rules.md, "Fail closed").
#[test]
fn cv12_fails_closed_where_sqlfluff_raises_an_exception() {
    for sql in [
        "SELECT foo.a FROM foo JOIN bar\nWHERE\n    foo.x = bar.y\n    AND foo.z = 1\n",
        "SELECT a.x FROM a JOIN b WHERE a.x = b.x -- c1\n    AND a.y = 2 -- c2\n",
        "SELECT a.x FROM a JOIN b WHERE a.x=b.x\nAND\n\ta.y=1\nORDER BY a.x\n",
        "SELECT a.x FROM a JOIN b WHERE a.x = b.x\n    AND a.y = b.y\n    AND a.z = 3\n",
    ] {
        for fix in [false, true] {
            match lint("ansi", sql, fix) {
                Err(LintError::Unsupported(m)) => assert!(
                    m.starts_with("CV12: the new ON expression starts or ends with")
                        && m.ends_with("(sqlfluff stops the rule with an exception)"),
                    "{m}"
                ),
                other => panic!("{sql:?}: {other:?}"),
            }
        }
    }
}

/// An alias with no identifier (sparksql: only a column list): sqlfluff
/// raises an exception (an assertion); sqll fails closed.
#[test]
fn cv12_fails_closed_on_an_alias_with_no_identifier() {
    let sql = "SELECT t.a FROM t JOIN u AS (a, b) WHERE t.a = 1\n";
    match lint("sparksql", sql, false) {
        Err(LintError::Unsupported(m)) => assert_eq!(
            m,
            "CV12: an alias expression with no identifier child: \"AS (a, b)\" \
             (sqlfluff stops the rule with an exception)"
        ),
        other => panic!("{other:?}"),
    }
    // With no WHERE clause, the rule does not read the alias.
    let linted = lint("sparksql", "SELECT t.a FROM t JOIN u AS (a, b)\n", true).expect("a lint");
    assert!(linted.violations.is_empty());
}

/// A known difference from sqlfluff (docs/decisions/s5-rules.md, section 7,
/// need 9; harness/not-reproduced.md). A fix of CV12 replaces a join clause
/// or a WHERE expression. If a SELECT statement in that node also has a fix
/// of CV12, the source edits overlap, and the fix loop of sqll_lint applies
/// no fix of the rule. sqlfluff applies each fix: it changes the tree.
#[test]
fn cv12_fixes_in_a_fixed_node_are_not_applied() {
    // (the SQL, the violations of sqlfluff, the fixed text of sqlfluff)
    let cases: [(&str, &[(usize, usize, bool)], &str); 2] = [
        (
            "SELECT a.x FROM a JOIN (SELECT b.x FROM b JOIN c WHERE b.i = c.i) AS s \
             WHERE a.x = s.x\n",
            &[(1, 19, true), (1, 43, true), (1, 50, true), (1, 72, true)],
            "SELECT a.x FROM a JOIN (SELECT b.x FROM b JOIN c ON b.i = c.i) AS s ON a.x = s.x\n",
        ),
        (
            "SELECT a.x FROM a JOIN b WHERE a.x IN \
             (SELECT c.x FROM c JOIN d WHERE c.i = d.i AND c.j = 1) AND a.k = b.k\n",
            &[(1, 19, true), (1, 32, true), (1, 58, true), (1, 71, true)],
            "SELECT a.x FROM a JOIN b ON a.k = b.k WHERE a.x IN \
             (SELECT c.x FROM c JOIN d ON c.i = d.i WHERE c.j = 1)\n",
        ),
    ];
    for (sql, expected, sqlfluff_fixed) in cases {
        // The violations of a lint are those of sqlfluff.
        let linted = lint("ansi", sql, false).expect("a lint");
        assert_eq!(violations(&linted), expected, "{sql:?}");
        // The fix: sqll applies no fix.
        let linted = lint("ansi", sql, true).expect("a lint");
        assert_eq!(
            linted.warnings,
            ["Rule CV12 returned fixes that overlap. The fixes are not applied."]
        );
        assert_eq!(linted.fixed, sql);
        assert_ne!(linted.fixed, sqlfluff_fixed);
    }
}
