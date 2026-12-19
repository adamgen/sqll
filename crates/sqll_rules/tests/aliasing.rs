//! Tests of the rules AL01 and AL02 (S5). New sqll code.
//!
//! Each expected text is the output of the pinned sqlfluff 4.4.0 (the tool
//! venv) for the same SQL, dialect, and setting:
//! `sqlfluff fix --rules <code> --dialect <dialect>`, with the raw
//! templater and `aliasing` in the `[sqlfluff:rules:aliasing.table]` and
//! `[sqlfluff:rules:aliasing.column]` sections of the config file. The fix
//! runs through the fix loop of sqll_lint.
//!
//! The 2 oracle fixtures of the pinned sqlfluff (`AL01.yml`,
//! `test_pass_alias_expression_oracle_tables`; `AL02.yml`,
//! `test_fail_alias_expression_oracle_columns`) have a Jinja tag, thus the
//! harness cannot run them before S11. The oracle tests here use their SQL
//! with a table name in the place of the tag.

use std::str::FromStr;

use sqll_config::{Config, Table, Value};
use sqll_lint::{LintSettings, Linter, Registry, TemplaterParser};
use sqll_source::TemplaterConfig;
use sqll_syntax::{Dialect, ParseOptions};
use sqll_templater::RawTemplater;

fn table(items: &[(&str, Value)]) -> Table {
    items
        .iter()
        .map(|(k, v)| (k.to_string(), v.clone()))
        .collect()
}

/// The number of violations of the rule, and the SQL after its fix.
fn fix(code: &str, dialect: &str, aliasing: &str, sql: &str) -> (usize, String) {
    let section = || Value::Table(table(&[("aliasing", Value::str(aliasing))]));
    let configs = table(&[(
        "rules",
        Value::Table(table(&[
            ("aliasing.table", section()),
            ("aliasing.column", section()),
        ])),
    )]);
    let overrides = table(&[
        ("rules", Value::str(code)),
        ("dialect", Value::str(dialect)),
    ]);
    let config = Config::new(configs, &overrides).expect("a valid config");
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
    for v in &linted.violations {
        assert_eq!(v.code, code);
        assert!(v.fixable(), "{v:?}");
    }
    (linted.violations.len(), linted.fixed)
}

const ORACLE: &str = "SELECT\n    base.id id,\n    base.customer_id cust_id\nFROM customers base\n";

#[test]
fn al01_does_nothing_in_the_oracle_dialect() {
    assert_eq!(
        fix("AL01", "oracle", "explicit", ORACLE),
        (0, ORACLE.to_string())
    );
    // The same SQL in another dialect has the violation.
    assert_eq!(
        fix("AL01", "ansi", "explicit", ORACLE),
        (
            1,
            "SELECT\n    base.id id,\n    base.customer_id cust_id\nFROM customers AS base\n"
                .to_string()
        )
    );
}

#[test]
fn al02_runs_in_the_oracle_dialect() {
    assert_eq!(
        fix("AL02", "oracle", "explicit", ORACLE),
        (
            2,
            "SELECT\n    base.id AS id,\n    base.customer_id AS cust_id\nFROM customers base\n"
                .to_string()
        )
    );
}

#[test]
fn al02_does_not_examine_the_second_alias_form_of_tsql() {
    let sql = "SELECT a = 1, 2 b FROM t u\n";
    assert_eq!(
        fix("AL02", "tsql", "explicit", sql),
        (1, "SELECT a = 1, 2 AS b FROM t u\n".to_string())
    );
    assert_eq!(
        fix("AL01", "tsql", "explicit", sql),
        (1, "SELECT a = 1, 2 b FROM t AS u\n".to_string())
    );
    // Implicit: the `=` is an alias operator, and it stays.
    assert_eq!(
        fix(
            "AL02",
            "tsql",
            "implicit",
            "SELECT a = 1, 2 AS b FROM t AS u\n"
        ),
        (1, "SELECT a = 1, 2 b FROM t AS u\n".to_string())
    );
}

#[test]
fn each_rule_examines_only_its_parent_types() {
    // Implicit: the AS keyword and the first white space child go.
    let sql = "SELECT 1 AS a, 2 AS\n    b FROM t AS u\n";
    assert_eq!(
        fix("AL01", "ansi", "implicit", sql),
        (1, "SELECT 1 AS a, 2 AS\n    b FROM t u\n".to_string())
    );
    assert_eq!(
        fix("AL02", "ansi", "implicit", sql),
        (2, "SELECT 1 a, 2 \nb FROM t AS u\n".to_string())
    );
    // Explicit: no white space before the AS keyword if the sibling before
    // the alias is white space.
    let sql = "SELECT 1 a\nFROM t\n    u\n";
    assert_eq!(
        fix("AL01", "ansi", "explicit", sql),
        (1, "SELECT 1 a\nFROM t\n    AS u\n".to_string())
    );
    assert_eq!(
        fix("AL02", "ansi", "explicit", sql),
        (1, "SELECT 1 AS a\nFROM t\n    u\n".to_string())
    );
}
