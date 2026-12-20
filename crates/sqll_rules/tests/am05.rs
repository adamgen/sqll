//! Tests of the rule AM05 (S5). New sqll code.
//!
//! Each expected result is the output of the pinned sqlfluff 4.4.0 (the
//! tool venv) for the same input:
//!
//! - `am05_join_types`: the line and the position of each violation and
//!   the fixed text of `Linter.lint_string(sql, fix=True)`, with the raw
//!   templater, the rule AM05, and the value of `fully_qualify_join_types`
//!   (`None` is the Python `None`). The fix runs through the fix loop of
//!   sqll_lint.
//! - `am05_reads_the_class_type_of_a_keyword`: the result of
//!   `Rule_AM05._eval` on a join clause that is made by hand. The parser
//!   does not make these clauses.

use std::str::FromStr;

use sqll_config::{Config, Table, Value};
use sqll_lint::{
    Fix, LintError, LintSettings, Linter, Memory, Registry, Rule, RuleConfig, RuleContext,
    TemplaterParser,
};
use sqll_rules::am05::RuleAM05;
use sqll_source::TemplaterConfig;
use sqll_syntax::{Dialect, ParseOptions};
use sqll_templater::RawTemplater;
use sqll_tree::{SegmentKind, SegmentType, SyntaxTree, TreeBuilder, Variant};

const KEY: &str = "fully_qualify_join_types";
const DESCRIPTION: &str = "Join clauses should be fully qualified.";

/// A case: the dialect, the value of the setting, the SQL, the line and the
/// position of each violation, and the SQL after the fix.
type Case = (
    &'static str,
    Option<&'static str>,
    &'static str,
    &'static [(usize, usize)],
    &'static str,
);

fn setting(value: Option<&str>) -> Value {
    value.map_or(Value::None, Value::str)
}

/// Lint and fix the SQL with AM05, and compare with the case.
fn check(case: &Case) {
    let (dialect, value, sql, positions, fixed) = *case;
    let section: Table = [(KEY.to_string(), setting(value))].into_iter().collect();
    let rules: Table = [("ambiguous.join".to_string(), Value::Table(section))]
        .into_iter()
        .collect();
    let configs: Table = [("rules".to_string(), Value::Table(rules))]
        .into_iter()
        .collect();
    let overrides: Table = [
        ("rules".to_string(), Value::str("AM05")),
        ("dialect".to_string(), Value::str(dialect)),
    ]
    .into_iter()
    .collect();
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
    let got: Vec<(usize, usize)> = linted
        .violations
        .iter()
        .map(|v| (v.start.line, v.start.pos))
        .collect();
    assert_eq!(got, positions, "{dialect} {value:?}: {sql:?}");
    for v in &linted.violations {
        assert_eq!(v.code, "AM05");
        assert_eq!(v.description, DESCRIPTION);
        assert!(v.fixable(), "{v:?}");
    }
    assert_eq!(linted.fixed, fixed, "{dialect} {value:?}: {sql:?}");
}

#[test]
fn am05_join_types() {
    // The case of the new keyword is that of the JOIN keyword. A join with
    // another word between the type and JOIN (tsql LEFT HASH JOIN) and a
    // join with a word before the type (NATURAL LEFT JOIN) have no result.
    const CASES: [Case; 42] = [
        (
            "ansi",
            Some("both"),
            "select a from b Join c on b.a = c.a\n",
            &[(1, 17)],
            "select a from b inner Join c on b.a = c.a\n",
        ),
        (
            "ansi",
            Some("both"),
            "select a from b LEFT join c on b.a = c.a\n",
            &[(1, 17)],
            "select a from b LEFT outer join c on b.a = c.a\n",
        ),
        (
            "ansi",
            Some("both"),
            "select a from b left JOIN c on b.a = c.a\n",
            &[(1, 17)],
            "select a from b left OUTER JOIN c on b.a = c.a\n",
        ),
        (
            "ansi",
            Some("both"),
            "select a from b left /* x */ join c on b.a = c.a\n",
            &[(1, 17)],
            "select a from b left outer /* x */ join c on b.a = c.a\n",
        ),
        (
            "ansi",
            Some("both"),
            "select a from b left\n    join c on b.a = c.a\n",
            &[(1, 17)],
            "select a from b left outer\n    join c on b.a = c.a\n",
        ),
        (
            "ansi",
            Some("both"),
            "SELECT a\nFROM b\nJOIN c ON b.a = c.a\nLEFT JOIN d ON b.a = d.a\nFULL JOIN e ON b.a = e.a\n",
            &[(3, 1), (4, 1), (5, 1)],
            "SELECT a\nFROM b\nINNER JOIN c ON b.a = c.a\nLEFT OUTER JOIN d ON b.a = d.a\nFULL OUTER JOIN e ON b.a = e.a\n",
        ),
        (
            "ansi",
            Some("inner"),
            "SELECT a\nFROM b\nJOIN c ON b.a = c.a\nLEFT JOIN d ON b.a = d.a\nFULL JOIN e ON b.a = e.a\n",
            &[(3, 1)],
            "SELECT a\nFROM b\nINNER JOIN c ON b.a = c.a\nLEFT JOIN d ON b.a = d.a\nFULL JOIN e ON b.a = e.a\n",
        ),
        (
            "ansi",
            Some("outer"),
            "SELECT a\nFROM b\nJOIN c ON b.a = c.a\nLEFT JOIN d ON b.a = d.a\nFULL JOIN e ON b.a = e.a\n",
            &[(4, 1), (5, 1)],
            "SELECT a\nFROM b\nJOIN c ON b.a = c.a\nLEFT OUTER JOIN d ON b.a = d.a\nFULL OUTER JOIN e ON b.a = e.a\n",
        ),
        (
            "ansi",
            None,
            "SELECT a FROM b JOIN c ON b.a = c.a\n",
            &[],
            "SELECT a FROM b JOIN c ON b.a = c.a\n",
        ),
        (
            "ansi",
            Some("both"),
            "SELECT a FROM b NATURAL JOIN c\n",
            &[],
            "SELECT a FROM b NATURAL JOIN c\n",
        ),
        (
            "ansi",
            Some("both"),
            "SELECT a FROM b CROSS JOIN c\n",
            &[],
            "SELECT a FROM b CROSS JOIN c\n",
        ),
        (
            "ansi",
            Some("both"),
            "SELECT a FROM b NATURAL LEFT JOIN c\n",
            &[],
            "SELECT a FROM b NATURAL LEFT JOIN c\n",
        ),
        (
            "ansi",
            Some("both"),
            "SELECT a FROM b JOIN (SELECT x FROM y JOIN z USING (x)) AS q USING (x)\n",
            &[(1, 17), (1, 39)],
            "SELECT a FROM b INNER JOIN (SELECT x FROM y INNER JOIN z USING (x)) AS q USING (x)\n",
        ),
        (
            "ansi",
            Some("both"),
            "SELECT a FROM b, c\n",
            &[],
            "SELECT a FROM b, c\n",
        ),
        (
            "ansi",
            Some("both"),
            "SELECT a FROM b JOIN c ON b.a = c.a JOIN d ON c.a = d.a\n",
            &[(1, 17), (1, 37)],
            "SELECT a FROM b INNER JOIN c ON b.a = c.a INNER JOIN d ON c.a = d.a\n",
        ),
        (
            "ansi",
            Some("both"),
            "UPDATE t SET a = 1 FROM b JOIN c ON b.a = c.a\n",
            &[(1, 27)],
            "UPDATE t SET a = 1 FROM b INNER JOIN c ON b.a = c.a\n",
        ),
        (
            "tsql",
            Some("both"),
            "SELECT a FROM b CROSS APPLY f(b.a) AS c;\n",
            &[],
            "SELECT a FROM b CROSS APPLY f(b.a) AS c;\n",
        ),
        (
            "tsql",
            Some("both"),
            "SELECT a FROM b LEFT HASH JOIN c ON b.a = c.a;\n",
            &[],
            "SELECT a FROM b LEFT HASH JOIN c ON b.a = c.a;\n",
        ),
        (
            "tsql",
            Some("both"),
            "SELECT a FROM b LEFT LOOP JOIN c ON b.a = c.a JOIN d ON c.a = d.a;\n",
            &[(1, 47)],
            "SELECT a FROM b LEFT LOOP JOIN c ON b.a = c.a INNER JOIN d ON c.a = d.a;\n",
        ),
        (
            "clickhouse",
            Some("both"),
            "SELECT a FROM b ANY LEFT JOIN c USING (a)\n",
            &[],
            "SELECT a FROM b ANY LEFT JOIN c USING (a)\n",
        ),
        (
            "clickhouse",
            Some("both"),
            "SELECT a FROM b GLOBAL JOIN c USING (a)\n",
            &[(1, 24)],
            "SELECT a FROM b GLOBAL INNER JOIN c USING (a)\n",
        ),
        (
            "clickhouse",
            Some("both"),
            "SELECT a FROM b LEFT ANY JOIN c USING (a)\n",
            &[],
            "SELECT a FROM b LEFT ANY JOIN c USING (a)\n",
        ),
        (
            "clickhouse",
            Some("both"),
            "SELECT a FROM b ARRAY JOIN c\n",
            &[],
            "SELECT a FROM b ARRAY JOIN c\n",
        ),
        (
            "clickhouse",
            Some("both"),
            "SELECT a FROM b LEFT ARRAY JOIN c\n",
            &[],
            "SELECT a FROM b LEFT ARRAY JOIN c\n",
        ),
        (
            "snowflake",
            Some("both"),
            "SELECT a FROM b LEFT JOIN LATERAL FLATTEN(input => b.c) AS f\n",
            &[(1, 17)],
            "SELECT a FROM b LEFT OUTER JOIN LATERAL FLATTEN(input => b.c) AS f\n",
        ),
        (
            "snowflake",
            Some("both"),
            "SELECT a FROM b ASOF JOIN c MATCH_CONDITION (b.t >= c.t)\n",
            &[],
            "SELECT a FROM b ASOF JOIN c MATCH_CONDITION (b.t >= c.t)\n",
        ),
        (
            "bigquery",
            Some("both"),
            "SELECT a FROM b JOIN UNNEST(b.c) AS d\n",
            &[(1, 17)],
            "SELECT a FROM b INNER JOIN UNNEST(b.c) AS d\n",
        ),
        (
            "bigquery",
            Some("both"),
            "SELECT a FROM b LEFT JOIN UNNEST(b.c) AS d\n",
            &[(1, 17)],
            "SELECT a FROM b LEFT OUTER JOIN UNNEST(b.c) AS d\n",
        ),
        (
            "mysql",
            Some("both"),
            "SELECT a FROM b LEFT JOIN c ON b.a = c.a;\n",
            &[(1, 17)],
            "SELECT a FROM b LEFT OUTER JOIN c ON b.a = c.a;\n",
        ),
        (
            "postgres",
            Some("both"),
            "SELECT a FROM b LEFT JOIN LATERAL (SELECT 1) AS c ON TRUE\n",
            &[(1, 17)],
            "SELECT a FROM b LEFT OUTER JOIN LATERAL (SELECT 1) AS c ON TRUE\n",
        ),
        (
            "postgres",
            Some("both"),
            "SELECT a FROM b JOIN LATERAL (SELECT 1) AS c ON TRUE\n",
            &[(1, 17)],
            "SELECT a FROM b INNER JOIN LATERAL (SELECT 1) AS c ON TRUE\n",
        ),
        (
            "sparksql",
            Some("both"),
            "SELECT a FROM b LEFT SEMI JOIN c ON b.a = c.a\n",
            &[],
            "SELECT a FROM b LEFT SEMI JOIN c ON b.a = c.a\n",
        ),
        (
            "sparksql",
            Some("both"),
            "SELECT a FROM b LEFT ANTI JOIN c ON b.a = c.a\n",
            &[],
            "SELECT a FROM b LEFT ANTI JOIN c ON b.a = c.a\n",
        ),
        (
            "sparksql",
            Some("both"),
            "SELECT a FROM b ANTI JOIN c ON b.a = c.a\n",
            &[],
            "SELECT a FROM b ANTI JOIN c ON b.a = c.a\n",
        ),
        (
            "sparksql",
            Some("both"),
            "SELECT a FROM b SEMI JOIN c ON b.a = c.a\n",
            &[],
            "SELECT a FROM b SEMI JOIN c ON b.a = c.a\n",
        ),
        (
            "hive",
            Some("both"),
            "SELECT a FROM b LEFT SEMI JOIN c ON b.a = c.a\n",
            &[],
            "SELECT a FROM b LEFT SEMI JOIN c ON b.a = c.a\n",
        ),
        (
            "oracle",
            Some("both"),
            "SELECT a FROM b JOIN c ON b.a = c.a\n",
            &[(1, 17)],
            "SELECT a FROM b INNER JOIN c ON b.a = c.a\n",
        ),
        (
            "duckdb",
            Some("both"),
            "SELECT a FROM b POSITIONAL JOIN c\n",
            &[],
            "SELECT a FROM b POSITIONAL JOIN c\n",
        ),
        (
            "duckdb",
            Some("both"),
            "SELECT a FROM b ASOF LEFT JOIN c ON b.a >= c.a\n",
            &[],
            "SELECT a FROM b ASOF LEFT JOIN c ON b.a >= c.a\n",
        ),
        (
            "duckdb",
            Some("both"),
            "SELECT a FROM b LEFT JOIN c ON b.a >= c.a\n",
            &[(1, 17)],
            "SELECT a FROM b LEFT OUTER JOIN c ON b.a >= c.a\n",
        ),
        (
            "athena",
            Some("both"),
            "SELECT a FROM b JOIN c ON b.a = c.a\n",
            &[(1, 17)],
            "SELECT a FROM b INNER JOIN c ON b.a = c.a\n",
        ),
        (
            "ansi",
            Some("both"),
            "select a from b right Join c on b.a = c.a join d using (a)\n",
            &[(1, 17), (1, 43)],
            "select a from b right outer Join c on b.a = c.a inner join d using (a)\n",
        ),
    ];
    for case in &CASES {
        check(case);
    }
}

/// The parts of a join clause that is made by hand.
#[derive(Clone, Copy)]
enum Part {
    /// A `KeywordSegment` of the type `keyword`.
    Keyword(&'static str),
    /// A `KeywordSegment` with the instance type `file_format`.
    FileFormat(&'static str),
    /// A `WordSegment` with the instance type `keyword`.
    Word(&'static str),
    Comma,
    Space,
}

fn kind(ty: SegmentType, variant: Variant, class: &str) -> SegmentKind {
    *ty.kinds()
        .iter()
        .find(|k| {
            let d = k.data();
            d.variant == variant && d.class == class && d.quoted_value.is_none()
        })
        .unwrap_or_else(|| panic!("a kind {ty:?} of the class {class}"))
}

fn clause(parts: &[Part]) -> SyntaxTree {
    let leaf = |part: &Part| match *part {
        Part::Keyword(raw) => (SegmentType::KEYWORD, "KeywordSegment", raw),
        Part::FileFormat(raw) => (SegmentType::FILE_FORMAT, "KeywordSegment", raw),
        Part::Word(raw) => (SegmentType::KEYWORD, "WordSegment", raw),
        Part::Comma => (SegmentType::COMMA, "SymbolSegment", ","),
        Part::Space => (SegmentType::WHITESPACE, "WhitespaceSegment", " "),
    };
    let text: String = parts.iter().map(|p| leaf(p).2).collect();
    let mut b = TreeBuilder::new(text).unwrap();
    b.start_node(kind(
        SegmentType::JOIN_CLAUSE,
        Variant::Segment,
        "JoinClauseSegment",
    ))
    .unwrap();
    for part in parts {
        let (ty, class, raw) = leaf(part);
        b.leaf(kind(ty, Variant::Raw, class), raw).unwrap();
    }
    b.finish_node().unwrap();
    b.finish().unwrap()
}

/// The result of the rule on the clause, as text: the index of the anchor
/// child, the edit type, the index of the anchor child of the fix, and the
/// text of the fix.
fn eval(parts: &[Part], value: Option<&str>) -> String {
    let tree = clause(parts);
    let values: Table = [(KEY.to_string(), setting(value))].into_iter().collect();
    let config = RuleConfig::from_values(values, Table::new());
    let mut memory = Memory::default();
    let root = tree.root_node();
    let mut context = RuleContext {
        segment: root,
        dialect: Dialect::from_str("ansi").unwrap(),
        config: &config,
        memory: &mut memory,
    };
    let child = |id| root.children().position(|c| c.id() == id).unwrap();
    match RuleAM05.eval(&mut context) {
        Err(LintError::Unsupported(_)) => "IndexError".to_string(),
        Err(e) => panic!("{e}"),
        Ok(results) if results.is_empty() => "no result".to_string(),
        Ok(results) => {
            assert_eq!(results.len(), 1);
            let [fix] = &results[0].fixes[..] else {
                panic!("one fix: {results:?}");
            };
            let text = match fix {
                Fix::CreateBefore { text, .. } | Fix::CreateAfter { text, .. } => text,
                other => panic!("{other:?}"),
            };
            format!(
                "anchor child {}; {} child {} '{text}'",
                child(results[0].anchor),
                fix.edit_type(),
                child(fix.anchor()),
            )
        }
    }
}

#[test]
fn am05_reads_the_class_type_of_a_keyword() {
    use Part::{Comma, FileFormat, Keyword, Space, Word};
    // sqlfluff reads `segment.type == "keyword"`: the type of the class. A
    // keyword with another instance type is a keyword; a word with the
    // instance type `keyword` is not. It reads the keywords 0 and 1 by
    // index: with no such keyword it raises an IndexError, and sqll fails
    // closed.
    const BEFORE: &str = "anchor child 0; create_before child 0 'INNER '";
    const AFTER: &str = "anchor child 0; create_after child 0 ' outer'";
    const ERROR: &str = "IndexError";
    const NONE: &str = "no result";
    // The parts, and the results for the values both, inner, outer, None.
    let cases: [(&[Part], [&str; 4]); 8] = [
        (
            &[Word("LEFT"), Space, Keyword("JOIN")],
            [BEFORE, BEFORE, NONE, NONE],
        ),
        (
            &[FileFormat("LEFT"), Space, Keyword("join")],
            [AFTER, NONE, AFTER, NONE],
        ),
        (&[Comma], [ERROR, ERROR, ERROR, NONE]),
        (&[Word("JOIN")], [ERROR, ERROR, ERROR, NONE]),
        (&[Keyword("LEFT")], [ERROR, NONE, ERROR, NONE]),
        (
            &[Comma, Space, Keyword("JOIN")],
            [BEFORE, BEFORE, NONE, NONE],
        ),
        (&[Keyword("LEFT"), Space, Comma], [ERROR, NONE, ERROR, NONE]),
        (
            &[Keyword("left"), Space, Keyword("Join")],
            [AFTER, NONE, AFTER, NONE],
        ),
    ];
    let values = [Some("both"), Some("inner"), Some("outer"), None];
    for (n, (parts, expected)) in cases.iter().enumerate() {
        for (value, want) in values.iter().zip(expected) {
            assert_eq!(eval(parts, *value), *want, "case {n}, {value:?}");
        }
    }
}
