//! Tests of the rules CP01 to CP05 (CP01, CP03, CP04: S3 T18; since S3b
//! C12 on the rule interface of sqll_lint; CP02, CP05: S5). New sqll code:
//! the base has no tests of these rules in Rust.
//!
//! Each expected text is the output of the pinned sqlfluff 4.4.0 (the tool
//! venv) for the same SQL and settings:
//! `sqlfluff fix --rules <code> --dialect <dialect>`, with the settings in
//! the `[sqlfluff:rules:capitalisation.keywords]`, `.identifiers`,
//! `.functions`, `.literals`, or `.types` section of the config file. The
//! fix runs through the fix loop of sqll_lint, with the raw templater and
//! the parse interface.

use std::str::FromStr;

use sqll_config::{Config, Table, Value};
use sqll_lint::{LintError, LintSettings, Linter, Registry, TemplaterParser};
use sqll_source::TemplaterConfig;
use sqll_syntax::{Dialect, ParseOptions};
use sqll_templater::RawTemplater;

fn table(items: &[(&str, Value)]) -> Table {
    items
        .iter()
        .map(|(k, v)| (k.to_string(), v.clone()))
        .collect()
}

/// The SQL after the fix of the rule, with this policy and these ignore
/// words in the config section of the rule.
fn fix(code: &str, policy: &str, ignore: &[&str], sql: &str) -> String {
    try_fix(code, "ansi", policy, ignore, sql).expect("a lint")
}

fn try_fix(
    code: &str,
    dialect: &str,
    policy: &str,
    ignore: &[&str],
    sql: &str,
) -> Result<String, LintError> {
    let key = match code {
        "CP01" | "CP04" => "capitalisation_policy",
        _ => "extended_capitalisation_policy",
    };
    let ignore = ignore.join(",");
    let mut settings = vec![(key, policy)];
    if !ignore.is_empty() {
        settings.push(("ignore_words", &ignore));
    }
    fix_with(code, dialect, &settings, sql)
}

/// The SQL after the fix of the rule, with these settings in the config
/// section of the rule.
fn fix_with(
    code: &str,
    dialect: &str,
    settings: &[(&str, &str)],
    sql: &str,
) -> Result<String, LintError> {
    let name = match code {
        "CP01" => "capitalisation.keywords",
        "CP02" => "capitalisation.identifiers",
        "CP03" => "capitalisation.functions",
        "CP04" => "capitalisation.literals",
        "CP05" => "capitalisation.types",
        _ => panic!("{code}"),
    };
    let section: Table = settings
        .iter()
        .map(|(k, v)| (k.to_string(), Value::str(v)))
        .collect();
    let configs = table(&[(
        "rules",
        Value::Table(table(&[(name, Value::Table(section))])),
    )]);
    let overrides = table(&[("rules", Value::str(code)), ("dialect", Value::str(dialect))]);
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
    let linted = linter.lint(sql, &mut parser, true)?;
    assert!(linted.parse_errors.is_empty(), "{:?}", linted.parse_errors);
    assert!(linted.warnings.is_empty(), "{:?}", linted.warnings);
    for v in &linted.violations {
        assert_eq!(v.code, code);
        assert!(v.fixable(), "{v:?}");
        for e in &v.fixes {
            assert_ne!(&sql[e.range.clone()], e.text, "a fix must change the text");
        }
    }
    assert_eq!(linted.violations.is_empty(), linted.fixed == sql);
    Ok(linted.fixed)
}

#[test]
fn cp01_keywords() {
    let cases: [(&str, &[&str], &str, &str); 7] = [
        ("consistent", &[], "SELECT a from t\n", "SELECT a FROM t\n"),
        ("consistent", &[], "select a FROM t\n", "select a from t\n"),
        ("consistent", &[], "SELECT a FROM t\n", "SELECT a FROM t\n"),
        (
            "lower",
            &[],
            "SELECT a FROM t WHERE a = 1 AND b = 2\n",
            "select a from t where a = 1 and b = 2\n",
        ),
        ("capitalise", &[], "select a from t\n", "Select a From t\n"),
        ("upper", &["from"], "select a from t\n", "SELECT a from t\n"),
        // The data type keyword "int" is not a target (parent data_type).
        (
            "upper",
            &[],
            "select cast(a as int) from t\n",
            "SELECT cast(a AS int) FROM t\n",
        ),
    ];
    for (policy, ignore, sql, want) in cases {
        assert_eq!(fix("CP01", policy, ignore, sql), want, "{policy} {sql:?}");
    }
}

#[test]
fn cp03_functions() {
    let cases: [(&str, &str, &str); 3] = [
        (
            "consistent",
            "SELECT MAX(a), min(b) FROM t\n",
            "SELECT MAX(a), MIN(b) FROM t\n",
        ),
        (
            "lower",
            "SELECT MAX(a), COUNT(*) FROM t\n",
            "SELECT max(a), count(*) FROM t\n",
        ),
        ("pascal", "SELECT max(a) FROM t\n", "SELECT Max(a) FROM t\n"),
    ];
    for (policy, sql, want) in cases {
        assert_eq!(fix("CP03", policy, &[], sql), want, "{policy} {sql:?}");
    }
}

#[test]
fn cp04_literals() {
    let cases: [(&str, &str, &str); 2] = [
        (
            "consistent",
            "SELECT NULL, true FROM t\n",
            "SELECT NULL, TRUE FROM t\n",
        ),
        (
            "lower",
            "SELECT NULL, TRUE, False FROM t\n",
            "SELECT null, true, false FROM t\n",
        ),
    ];
    for (policy, sql, want) in cases {
        assert_eq!(fix("CP04", policy, &[], sql), want, "{policy} {sql:?}");
    }
}

/// A target with children changes the memory, as in sqlfluff (S3b C12).
/// The expected texts are the output of the pinned sqlfluff 4.4.0.
#[test]
fn a_target_with_children() {
    // The ansi ConcatSegment "||" (two pipe symbols) refutes "lower".
    assert_eq!(
        fix("CP01", "consistent", &["select"], "select a || b from t\n"),
        "select a || b FROM t\n"
    );
    // The sparksql DivBinaryOperatorSegment is a raw segment in sqlfluff; in
    // the tree of sqll it has one keyword child, which the rule fixes.
    assert_eq!(
        try_fix("CP01", "sparksql", "upper", &[], "SELECT 3 div 2\n").unwrap(),
        "SELECT 3 DIV 2\n"
    );
    // The oracle "MULTISET union" operator needs a fix: sqlfluff stops the
    // rule with an exception ("Unexpected exception"); sqll fails closed.
    let err = try_fix("CP01", "oracle", "consistent", &[], "SELECT a MULTISET union b FROM t\n");
    assert!(
        matches!(&err, Err(LintError::Unsupported(m)) if m.contains("binary_operator")),
        "{err:?}"
    );
}

const POLICY: &str = "extended_capitalisation_policy";
const UNQUOTED: &str = "unquoted_identifiers_policy";

#[test]
fn cp02_identifiers() {
    let cases: [(&str, &[(&str, &str)], &str, &str); 12] = [
        (
            "ansi",
            &[],
            "SELECT a, B AS C FROM FOO AS BAR\n",
            "SELECT a, b AS c FROM foo AS bar\n",
        ),
        (
            "ansi",
            &[(POLICY, "snake")],
            "SELECT testColumn3, TESTCOLUMN5, test1 FROM t\n",
            "SELECT test_column_3, testcolumn_5, test_1 FROM t\n",
        ),
        (
            "ansi",
            &[(POLICY, "upper"), ("ignore_words", "b,Foo")],
            "SELECT a, b FROM foo\n",
            "SELECT A, b FROM foo\n",
        ),
        // A quoted identifier is not a target.
        (
            "ansi",
            &[(POLICY, "upper")],
            "SELECT \"a\", b, c.\"d\" FROM e\n",
            "SELECT \"a\", B, C.\"d\" FROM E\n",
        ),
        // The exclusions of CP01: an identifier in a data type, and in a
        // function name with more than one part.
        (
            "ansi",
            &[(POLICY, "upper")],
            "SELECT CAST(a AS Sch.mytype), sum(b), Sch.myfunc(c) FROM t\n",
            "SELECT CAST(A AS Sch.mytype), sum(B), Sch.myfunc(C) FROM T\n",
        ),
        // unquoted_identifiers_policy: only the aliases refute a case.
        (
            "ansi",
            &[(UNQUOTED, "aliases")],
            "SELECT Aa AS bb, cC AS DD FROM Tt AS UU\n",
            "SELECT Aa AS bb, cC AS dd FROM Tt AS uu\n",
        ),
        (
            "ansi",
            &[(UNQUOTED, "column_aliases")],
            "SELECT Aa AS bb, cC AS DD FROM Tt AS UU\n",
            "SELECT Aa AS bb, cC AS dd FROM Tt AS UU\n",
        ),
        (
            "ansi",
            &[(UNQUOTED, "table_aliases")],
            "SELECT Aa AS bb, cC AS DD FROM Tt AS uu, Vv AS WW\n",
            "SELECT Aa AS bb, cC AS DD FROM Tt AS uu, Vv AS ww\n",
        ),
        // The name of a column definition is an alias.
        (
            "ansi",
            &[(UNQUOTED, "aliases")],
            "CREATE TABLE Tt (aa int, BB int)\n",
            "CREATE TABLE Tt (aa int, bb int)\n",
        ),
        // The name of a common table expression is not an alias: its parent
        // is the common_table_expression.
        (
            "ansi",
            &[(UNQUOTED, "aliases")],
            "WITH aa AS (SELECT 1), BB AS (SELECT 2) SELECT 1 FROM aa\n",
            "WITH aa AS (SELECT 1), BB AS (SELECT 2) SELECT 1 FROM aa\n",
        ),
        // The property enableChangeDataFeed is case-sensitive.
        (
            "databricks",
            &[(POLICY, "upper")],
            "SET spark.databricks.delta.properties.defaults.enableChangeDataFeed = true;\n",
            "SET SPARK.DATABRICKS.DELTA.PROPERTIES.DEFAULTS.enableChangeDataFeed = true;\n",
        ),
        // The type properties_naked_identifier.
        (
            "sparksql",
            &[(POLICY, "upper")],
            "SHOW TBLPROPERTIES customer (created.BY.user)\n",
            "SHOW TBLPROPERTIES CUSTOMER (CREATED.BY.USER)\n",
        ),
    ];
    for (dialect, settings, sql, want) in cases {
        assert_eq!(
            fix_with("CP02", dialect, settings, sql).unwrap(),
            want,
            "{dialect} {settings:?} {sql:?}"
        );
    }
}

#[test]
fn cp05_types() {
    let cases: [(&str, &[(&str, &str)], &str, &str); 9] = [
        (
            "ansi",
            &[],
            "CREATE TABLE t (a int unsigned, b VARCHAR(15))\n",
            "CREATE TABLE t (a int unsigned, b varchar(15))\n",
        ),
        (
            "ansi",
            &[],
            "CREATE TABLE t (a INT, b varchar(15), c Time With Time Zone)\n",
            "CREATE TABLE t (a INT, b VARCHAR(15), c TIME WITH TIME ZONE)\n",
        ),
        // The white space between the keywords of a data type is a raw
        // child of it: it refutes the lower case, and the fix is the
        // latest possible case.
        (
            "ansi",
            &[],
            "CREATE TABLE t (a time with time zone, b INT)\n",
            "CREATE TABLE t (a time with time zone, b int)\n",
        ),
        // An identifier in a data type is not changed.
        (
            "ansi",
            &[(POLICY, "upper")],
            "SELECT CAST(a AS Sch.mytype), CAST(b AS double precision) FROM t\n",
            "SELECT CAST(a AS Sch.MYTYPE), CAST(b AS DOUBLE PRECISION) FROM t\n",
        ),
        (
            "ansi",
            &[(POLICY, "pascal")],
            "CREATE TABLE t (a big_int, b varchar(15))\n",
            "CREATE TABLE t (a Big_Int, b Varchar(15))\n",
        ),
        (
            "ansi",
            &[(POLICY, "upper"), ("ignore_words", "int")],
            "CREATE TABLE t (a int, b varchar(15))\n",
            "CREATE TABLE t (a int, b VARCHAR(15))\n",
        ),
        // A data type identifier that is not in a data type (CREATE TYPE),
        // a quoted type, and the symbols of an array type.
        (
            "postgres",
            &[],
            "CREATE TYPE mood AS ENUM (1);\nCREATE TABLE t (name MOOD, b \"Quoted\", c text[]);\n",
            "CREATE TYPE mood AS ENUM (1);\nCREATE TABLE t (name mood, b \"Quoted\", c text[]);\n",
        ),
        // A data type in a data type.
        (
            "bigquery",
            &[],
            "select STRUCT<a int64, b ARRAY<string>>(5, [])\n",
            "select STRUCT<a INT64, b ARRAY<STRING>>(5, [])\n",
        ),
        // A comment in a data type is a raw child of it: sqlfluff changes
        // its case too.
        (
            "ansi",
            &[],
            "SELECT CAST(a AS double /* Note */ precision), CAST(b AS int) FROM t\n",
            "SELECT CAST(a AS double /* note */ precision), CAST(b AS int) FROM t\n",
        ),
    ];
    for (dialect, settings, sql, want) in cases {
        assert_eq!(
            fix_with("CP05", dialect, settings, sql).unwrap(),
            want,
            "{dialect} {settings:?} {sql:?}"
        );
    }
}

/// `identifiers_policy_applicable` of sqlfluff 4.4.0 (`utils/identifers.py`).
#[test]
fn the_identifiers_policy() {
    use sqll_lint::SourceParser;
    use sqll_rules::identifiers::identifiers_policy_applicable;

    let mut parser = TemplaterParser {
        templater: &RawTemplater,
        config: TemplaterConfig::new(),
        fname: "<string>".into(),
        dialect: Dialect::from_str("ansi").unwrap(),
        options: ParseOptions::default(),
    };
    let parsed = parser.parse("SELECT a AS b FROM c AS d\n").expect("a parse");
    let tree = parsed.tree.expect("a tree");
    let node = |raw: &str| {
        tree.root_node()
            .descendants()
            .find(|n| n.ty().name() == "naked_identifier" && n.raw() == raw)
            .expect("the identifier")
    };
    // (policy, [a, b, c, d]): a column, a column alias, a table, a table
    // alias.
    let cases = [
        ("all", [true, true, true, true]),
        ("none", [false, false, false, false]),
        ("aliases", [false, true, false, true]),
        ("column_aliases", [false, true, false, false]),
        ("table_aliases", [false, false, false, true]),
        ("other", [false, false, false, false]),
    ];
    for (policy, want) in cases {
        let got = ["a", "b", "c", "d"].map(|raw| identifiers_policy_applicable(policy, node(raw)));
        assert_eq!(got, want, "{policy}");
    }
}
