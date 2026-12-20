// This file is a port of sqlfluff 4.4.0 code:
// src/sqlfluff/rules/convention/CV12.py (Rule_CV12).
// Source: https://github.com/sqlfluff/sqlfluff, tag 4.4.0,
// commit 0348222a3bcdb0226563f7349c5a39beb0641955.
// Copyright (c) 2018-2026 Alan Cruickshank. MIT License: see
// crates/LICENSE-sqlfluffrs.md. See THIRD_PARTY.md.

//! CV12 (`JOIN ... ON ...` and not `WHERE ...` for join conditions) over
//! the rule interface of `sqll_lint`.
//!
//! sqlfluff makes new segments for the fix: a new join clause (the children
//! of the old one, a space, and a new `ON` condition), and the conditions
//! that stay in the `WHERE` clause. sqll gives the same change as text
//! edits: a replace of the join clause with its text and ` ON <conditions>`,
//! and a replace of the `WHERE` expression (or a delete of the `WHERE`
//! clause).

use std::collections::{BTreeSet, HashSet};

use sqll_lint::linter::is_templated;
use sqll_lint::{CrawlBehaviour, Fix, LintError, LintResult, Rule, RuleContext};
use sqll_tree::{NodeRef, SegmentType};

const CRAWL_TYPES: [SegmentType; 1] = [SegmentType::SELECT_STATEMENT];
const FROM_EXPRESSION_ELEMENT: [SegmentType; 1] = [SegmentType::FROM_EXPRESSION_ELEMENT];
const JOIN_CLAUSE: [SegmentType; 1] = [SegmentType::JOIN_CLAUSE];
const SELECT_STATEMENT: [SegmentType; 1] = [SegmentType::SELECT_STATEMENT];
const JOIN_CLAUSE_OR_SELECT: [SegmentType; 2] =
    [SegmentType::JOIN_CLAUSE, SegmentType::SELECT_STATEMENT];
const COLUMN_REFERENCE: [SegmentType; 1] = [SegmentType::COLUMN_REFERENCE];
const BINARY_OPERATOR: [SegmentType; 1] = [SegmentType::BINARY_OPERATOR];
const WHITESPACE_OR_OPERATOR: [SegmentType; 2] =
    [SegmentType::WHITESPACE, SegmentType::BINARY_OPERATOR];
const WHITESPACE_OR_NEWLINE: [SegmentType; 2] = [SegmentType::WHITESPACE, SegmentType::NEWLINE];

/// One segment of a fix: a segment of the `WHERE` expression, or the new
/// `BinaryOperatorSegment("AND")`.
#[derive(Clone, Copy)]
enum Part<'t> {
    Segment(NodeRef<'t>),
    And,
}

impl<'t> Part<'t> {
    fn is_whitespace_or_operator(&self) -> bool {
        match self {
            Part::Segment(s) => s.is_any_type(&WHITESPACE_OR_OPERATOR),
            Part::And => true,
        }
    }

    fn raw(&self) -> &'t str {
        match self {
            Part::Segment(s) => s.raw(),
            Part::And => "AND",
        }
    }
}

/// The segments of the subexpressions `selected`, with an `AND` after each
/// subexpression, and with no white space or operator at the start and at
/// the end.
fn fix_segments<'t>(
    subexpressions: &[Vec<NodeRef<'t>>],
    selected: impl Fn(usize) -> bool,
) -> Vec<Part<'t>> {
    let mut parts = Vec::new();
    for (idx, segments) in subexpressions.iter().enumerate() {
        if selected(idx) {
            parts.extend(segments.iter().map(|s| Part::Segment(*s)));
            parts.push(Part::And);
        }
    }
    let Some(start) = parts.iter().position(|p| !p.is_whitespace_or_operator()) else {
        return Vec::new();
    };
    let end = parts
        .iter()
        .rposition(|p| !p.is_whitespace_or_operator())
        .map_or(start, |i| i + 1);
    parts.drain(start..end).collect()
}

fn text(parts: &[Part<'_>]) -> String {
    parts.iter().map(Part::raw).collect()
}

/// A state in which sqlfluff raises an exception and stops the rule; sqll
/// fails closed.
fn exception(what: &str, segment: NodeRef<'_>) -> LintError {
    LintError::Unsupported(format!(
        "CV12: {what}: {:?} (sqlfluff stops the rule with an exception)",
        segment.raw()
    ))
}

/// `_get_from_expression_element_alias`.
fn from_expression_element_alias(from_expr_element: NodeRef<'_>) -> Result<String, LintError> {
    match from_expr_element.child(&[SegmentType::ALIAS_EXPRESSION]) {
        Some(alias_seg) => alias_seg
            .child(&[SegmentType::IDENTIFIER])
            .map(|identifier_seg| identifier_seg.raw().to_uppercase())
            .ok_or_else(|| exception("an alias expression with no identifier child", alias_seg)),
        None => Ok(from_expr_element.raw().to_uppercase()),
    }
}

/// `_get_from_expression_element_function`: the name of the function of a
/// `from_expression_element`, if it has one.
fn from_expression_element_function(from_expr_element: NodeRef<'_>) -> String {
    let table_expr = from_expr_element
        .child(&[SegmentType::TABLE_EXPRESSION])
        .unwrap_or(from_expr_element);
    let Some(function) = table_expr.child(&[SegmentType::FUNCTION]) else {
        return String::new();
    };
    let function_name = function
        .child(&[SegmentType::FUNCTION_NAME])
        .unwrap_or(table_expr);
    let function_id = function_name
        .child(&[SegmentType::FUNCTION_NAME_IDENTIFIER])
        .unwrap_or(table_expr);
    function_id.raw().to_uppercase()
}

/// `_is_where_clause_simplifable`: the expression of the `WHERE` clause, if
/// each binary operator in it is `AND`.
fn simplifiable_expression(where_clause: NodeRef<'_>) -> Option<NodeRef<'_>> {
    // According to grammar, we should always have an ExpressionSegment
    let expr = where_clause.child(&[SegmentType::EXPRESSION])?;
    expr.crawl(&BINARY_OPERATOR)
        .all(|op| op.raw().to_uppercase() == "AND")
        .then_some(expr)
}

/// `_get_subexpression_chunks`: the children of the expression between its
/// binary operator children.
fn subexpression_chunks(expr: NodeRef<'_>) -> Vec<Vec<NodeRef<'_>>> {
    let mut chunks = vec![Vec::new()];
    for segment in expr.children() {
        if segment.is_any_type(&BINARY_OPERATOR) {
            chunks.push(Vec::new());
        } else if let Some(chunk) = chunks.last_mut() {
            chunk.push(segment);
        }
    }
    chunks
}

fn has_keyword(keywords: &[String], words: &[&str]) -> bool {
    keywords.iter().any(|kw| words.contains(&kw.as_str()))
}

/// The rule `CV12` (`convention.join_condition`).
pub struct RuleCV12;

impl Rule for RuleCV12 {
    fn code(&self) -> &'static str {
        "CV12"
    }
    fn name(&self) -> &'static str {
        "convention.join_condition"
    }
    fn description(&self) -> &'static str {
        "Use `JOIN ... ON ...` instead of `WHERE ...` for join conditions."
    }
    fn groups(&self) -> &'static [&'static str] {
        &["all", "convention"]
    }
    fn is_fix_compatible(&self) -> bool {
        true
    }
    fn crawl_behaviour(&self) -> CrawlBehaviour {
        CrawlBehaviour::seeker(&CRAWL_TYPES)
    }
    /// Find joins with WHERE clause. Fix them into JOIN ON.
    fn eval(&self, context: &mut RuleContext<'_, '_>) -> Result<Vec<LintResult>, LintError> {
        // We are only interested in SELECT statement.
        let select_statement = context.segment;
        let tree = context.tree();
        let Some(where_clause) = select_statement.child(&[SegmentType::WHERE_CLAUSE]) else {
            return Ok(Vec::new());
        };
        let where_expr = simplifiable_expression(where_clause);
        let subexpressions = where_expr.map(subexpression_chunks).unwrap_or_default();
        let mut consumed_subexpressions = BTreeSet::new();

        // get references in from clause;
        // track all seen references (from clause + all previous joins)
        let mut encountered_references = HashSet::new();
        for table_ref in select_statement
            .crawl(&FROM_EXPRESSION_ELEMENT)
            .no_recursive(&JOIN_CLAUSE_OR_SELECT)
        {
            encountered_references.insert(from_expression_element_alias(table_ref)?);
        }

        let mut results = Vec::new();
        for join_clause in select_statement
            .crawl(&JOIN_CLAUSE)
            .no_recursive(&SELECT_STATEMENT)
        {
            // mark table reference as seen
            let join_table_reference = join_clause
                .crawl(&FROM_EXPRESSION_ELEMENT)
                .no_recursive(&SELECT_STATEMENT)
                .next()
                .ok_or_else(|| exception("a join clause with no table", join_clause))?;
            if from_expression_element_function(join_table_reference) == "UNNEST" {
                // If UNNEST function is used, disregard lack of condition
                continue;
            }

            let this_join_reference = from_expression_element_alias(join_table_reference)?;
            encountered_references.insert(this_join_reference.clone());

            let join_clause_keywords: Vec<String> = join_clause
                .children()
                .filter(|seg| seg.ty() == SegmentType::KEYWORD)
                .map(|seg| seg.raw().to_uppercase())
                .collect();

            // If explicit CROSS JOIN is used, disregard lack of condition
            // If NATURAL JOIN is used, disregard lack of condition
            // If explicit POSITIONAL JOIN is used, disregard lack of condition
            // If explicit JOIN USING is used, disregard lack of condition
            // If explicit CROSS/OUTER APPLY is used, disregard lack of condition
            if has_keyword(
                &join_clause_keywords,
                &["CROSS", "NATURAL", "POSITIONAL", "USING", "APPLY"],
            ) {
                continue;
            }

            if join_clause
                .child(&[SegmentType::JOIN_ON_CONDITION])
                .is_some()
            {
                // Join condition is present, no error reported.
                continue;
            }

            if is_templated(tree, join_clause.id()) {
                // Moving a condition into an ON clause rewrites the whole join
                // clause. If that clause contains templated code, the fix
                // cannot change the source - but the WHERE clause rewrite
                // below is literal, so it still applies. The net effect is
                // that the join condition is deleted rather than moved,
                // silently changing the meaning of the query. Flag the
                // violation, but don't offer a fix we can't apply safely.
                results.push(LintResult::new(join_clause.id()));
                continue;
            }

            // Moving a WHERE predicate into ON changes which null-extended
            // rows survive an outer join, so retain the diagnostic but
            // suppress the fix for all outer joins. SEMI and ANTI joins are
            // filtering joins, not null-extending outer joins.
            let is_outer_join =
                has_keyword(&join_clause_keywords, &["LEFT", "RIGHT", "FULL", "OUTER"]);
            let is_semi_or_anti_join = has_keyword(&join_clause_keywords, &["SEMI", "ANTI"]);
            if is_outer_join && !is_semi_or_anti_join {
                results.push(LintResult::new(join_clause.id()));
                continue;
            }

            if where_expr.is_none() {
                results.push(LintResult::new(join_clause.id()));
                continue;
            }

            let this_prefix = format!("{this_join_reference}.");
            let mut this_join_clause_subexpressions = BTreeSet::new();
            for (subexpr_idx, subexpr_segments) in subexpressions.iter().enumerate() {
                if consumed_subexpressions.contains(&subexpr_idx) {
                    continue;
                }
                let qualified_column_references: Vec<String> = subexpr_segments
                    .iter()
                    .flat_map(|seg| seg.crawl(&COLUMN_REFERENCE).no_recursive(&SELECT_STATEMENT))
                    .filter(|col_ref| col_ref.descendants().any(|d| d.is_type(SegmentType::DOT)))
                    .map(|col_ref| col_ref.raw().to_uppercase())
                    .collect();
                if qualified_column_references.len() > 1
                    && qualified_column_references.iter().all(|col_ref| {
                        encountered_references.iter().any(|table_ref| {
                            col_ref
                                .strip_prefix(table_ref.as_str())
                                .is_some_and(|rest| rest.starts_with('.'))
                        })
                    })
                    // A condition that doesn't reference this join's own
                    // table belongs to an earlier join, and moving it here
                    // would change the query's semantics.
                    && qualified_column_references
                        .iter()
                        .any(|col_ref| col_ref.starts_with(&this_prefix))
                {
                    this_join_clause_subexpressions.insert(subexpr_idx);
                    consumed_subexpressions.insert(subexpr_idx);
                }
            }

            let mut result = LintResult::new(join_clause.id());
            if !this_join_clause_subexpressions.is_empty() {
                let join_clause_fix_segments = fix_segments(&subexpressions, |idx| {
                    this_join_clause_subexpressions.contains(&idx)
                });
                // sqlfluff makes an expression segment of these segments. A
                // segment must start and end with code or a meta segment
                // (`validate_non_code_ends`): a new line or a comment there
                // raises an exception.
                for end in [
                    join_clause_fix_segments.first(),
                    join_clause_fix_segments.last(),
                ] {
                    if let Some(Part::Segment(seg)) = end {
                        if !seg.is_code() && !seg.is_meta() {
                            return Err(exception(
                                "the new ON expression starts or ends with a segment that is \
                                 not code",
                                *seg,
                            ));
                        }
                    }
                }
                result = result.with_fix(Fix::Replace {
                    anchor: join_clause.id(),
                    text: format!(
                        "{} ON {}",
                        join_clause.raw(),
                        text(&join_clause_fix_segments)
                    ),
                });
            }
            results.push(result);
        }

        let Some(where_clause_expr) = where_expr else {
            return Ok(results);
        };
        if consumed_subexpressions.is_empty() {
            return Ok(results);
        }

        // Rewrite WHERE to keep conditions not moved to ON clauses
        let where_clause_fix_segments = fix_segments(&subexpressions, |idx| {
            !consumed_subexpressions.contains(&idx)
        });
        if !where_clause_fix_segments.is_empty() {
            results.push(
                LintResult::new(where_clause_expr.id()).with_fix(Fix::Replace {
                    anchor: where_clause_expr.id(),
                    text: text(&where_clause_fix_segments),
                }),
            );
        } else {
            // The where clause is not always the last child of the select
            // statement. A clause such as GROUP BY, ORDER BY or LIMIT can
            // follow it, so locate it rather than assume its position.
            let mut result = LintResult::new(where_clause.id()).with_fix(Fix::Delete {
                anchor: where_clause.id(),
            });
            let before = select_statement
                .children()
                .take_while(|seg| *seg != where_clause)
                .last();
            if let Some(before) = before.filter(|seg| seg.is_any_type(&WHITESPACE_OR_NEWLINE)) {
                result = result.with_fix(Fix::Delete {
                    anchor: before.id(),
                });
            }
            results.push(result);
        }
        Ok(results)
    }
}
