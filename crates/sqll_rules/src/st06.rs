// This file is a port of sqlfluff 4.4.0 code:
// src/sqlfluff/rules/structure/ST06.py (Rule_ST06).
// Source: https://github.com/sqlfluff/sqlfluff, tag 4.4.0,
// commit 0348222a3bcdb0226563f7349c5a39beb0641955.
// Copyright (c) 2018-2026 Alan Cruickshank. MIT License: see
// crates/LICENSE-sqlfluffrs.md. See THIRD_PARTY.md.

//! ST06 (the order of the select targets) over the rule interface of
//! `sqll_lint`.
//!
//! sqll:
//!
//! - The fix gives one `Replace` for each select target that moves: the
//!   text of the target that takes its place. The targets are children of
//!   one select clause, so no 2 edits overlap.
//! - sqlfluff reads line numbers from the position markers
//!   (`working_line_no`, `working_loc_after`). Here the line of a byte is
//!   that of the text of the tree: the start line of a node is the line of
//!   the start of its range, and its end line is the line of the end of
//!   its range.
//! - A select clause in a target that another result of the crawl moves
//!   does not give its own fixes: the edits of the 2 results overlap, and
//!   the fix loop applies no fix of a rule with such edits. Its result has
//!   the fix of the other result that moves the target. The next loop of a
//!   fix lints the select clause in its new position and gives its fixes.
//!   sqlfluff gives the 2 results with their own fixes
//!   (docs/interfaces/rules.md, "Differences from sqlfluff").
//! - `_eval` also names the type `unordered_select_statement_segment`. No
//!   dialect has a segment of this type, so the tables have no such type.

use sqll_lint::fix::result_edits;
use sqll_lint::{CrawlBehaviour, Fix, LintError, LintResult, Rule, RuleContext};
use sqll_tree::{NodeId, NodeRef, SegmentType};

const CRAWL_TYPES: [SegmentType; 1] = [SegmentType::SELECT_CLAUSE];
const TARGET_TYPES: [SegmentType; 1] = [SegmentType::SELECT_CLAUSE_ELEMENT];
// insert, merge, create table, union are order-sensitive
const ORDER_SENSITIVE_TYPES: [SegmentType; 4] = [
    SegmentType::INSERT_STATEMENT,
    SegmentType::SET_EXPRESSION,
    SegmentType::CREATE_TABLE_STATEMENT,
    SegmentType::MERGE_STATEMENT,
];
// The column list of a view: ANSI-based dialects use column_reference,
// T-SQL uses index_column_definition, and BigQuery uses column_definition.
const VIEW_COLUMN_TYPES: [SegmentType; 3] = [
    SegmentType::COLUMN_REFERENCE,
    SegmentType::INDEX_COLUMN_DEFINITION,
    SegmentType::COLUMN_DEFINITION,
];
const BARE_IDENTIFIER_TYPES: [SegmentType; 2] = [
    SegmentType::NAKED_IDENTIFIER,
    SegmentType::QUOTED_IDENTIFIER,
];
const SIMPLE_TYPES: [SegmentType; 3] = [
    SegmentType::COLUMN_REFERENCE,
    SegmentType::OBJECT_REFERENCE,
    SegmentType::LITERAL,
];
// Ignore Windowing clauses
const IMPLICIT_IGNORE_TYPES: [SegmentType; 2] = [
    SegmentType::WITHINGROUP_CLAUSE,
    SegmentType::WINDOW_SPECIFICATION,
];
const IMPLICIT_CLAUSE_TYPES: [SegmentType; 2] =
    [SegmentType::GROUPBY_CLAUSE, SegmentType::ORDERBY_CLAUSE];

/// The number of bands: the wildcards, the simple targets, and then the
/// targets that match no band (they are 'complex' and must go last).
const BANDS: usize = 3;

/// sqlfluff asserts that a CTE has an identifier child. Without one it
/// raises an exception; sqll fails closed.
fn no_cte_identifier() -> LintError {
    LintError::Unsupported(
        "rule ST06: a common table expression with no identifier child (sqlfluff raises an \
         exception)"
            .into(),
    )
}

/// The line (from 1) of a byte of the text of the tree.
fn line_of(segment: NodeRef<'_>, byte: usize) -> usize {
    segment
        .tree()
        .line_pos(byte)
        .expect("a node starts and ends at a character")
        .line
}

/// The sqlfluff `working_line_no` of a segment.
fn start_line(segment: NodeRef<'_>) -> usize {
    line_of(segment, segment.range().start)
}

/// The line of the sqlfluff `working_loc_after(segment.raw)`.
fn end_line(segment: NodeRef<'_>) -> usize {
    line_of(segment, segment.range().end)
}

/// Check if SELECT is in a CREATE VIEW with explicit column list.
fn is_view_with_explicit_columns(parent_stack: &[NodeRef<'_>]) -> bool {
    // Traverse parent stack looking for create_view_statement
    let Some(view) = parent_stack
        .iter()
        .find(|p| p.is_type(SegmentType::CREATE_VIEW_STATEMENT))
    else {
        return false;
    };
    // Check if the view has an explicit column list: a bracketed segment
    // that contains column references. ClickHouse lists the columns as bare
    // identifiers directly in the brackets. Only the column list holds them
    // at the top level -- a parenthesized `AS (SELECT ...)` body wraps them
    // in a select_statement instead -- so check the bracket's direct
    // children.
    view.children()
        .filter(|child| child.is_type(SegmentType::BRACKETED))
        .any(|child| {
            child
                .descendants()
                .any(|seg| seg.is_any_type(&VIEW_COLUMN_TYPES))
                || child
                    .children()
                    .any(|seg| seg.is_any_type(&BARE_IDENTIFIER_TYPES))
        })
}

/// Check for comments attached to select targets that would move.
///
/// Comments are siblings of the `select_clause_element` segments rather
/// than children of them, so reordering the elements on their own leaves
/// the comments behind and silently attaches each one to a different
/// column.
fn has_comments<'t>(
    select_clause: NodeRef<'t>,
    parent_stack: &[NodeRef<'t>],
    moved_targets: &[NodeRef<'t>],
) -> bool {
    let is_moved = |target: Option<NodeRef<'t>>| target.is_some_and(|t| moved_targets.contains(&t));
    // Nested comments move with their target. Only inspect direct siblings.
    let mut previous_target = None;
    let segments: Vec<NodeRef<'t>> = select_clause.children().collect();
    for (index, seg) in segments.iter().enumerate() {
        if seg.is_type(SegmentType::SELECT_CLAUSE_ELEMENT) {
            previous_target = Some(*seg);
        } else if seg.is_type(SegmentType::COMMENT) {
            let next_target = segments[index + 1..]
                .iter()
                .copied()
                .find(|target| target.is_type(SegmentType::SELECT_CLAUSE_ELEMENT));
            if let Some(previous) = previous_target {
                if end_line(previous) == start_line(*seg) {
                    if is_moved(previous_target) {
                        return true;
                    }
                    // A trailing line comment belongs to the previous
                    // target. A block comment can also annotate the next
                    // target if both are on the same line, so check that
                    // case below.
                    let Some(next) = next_target else {
                        continue;
                    };
                    if seg.is_type(SegmentType::INLINE_COMMENT) {
                        continue;
                    }
                    if end_line(*seg) < start_line(next) {
                        continue;
                    }
                }
            }
            // A standalone comment may describe either adjacent target.
            if is_moved(previous_target) || is_moved(next_target) {
                return true;
            }
        }
    }
    if !is_moved(previous_target) {
        return false;
    }
    // A comment trailing the *final* target is outside the select clause,
    // because it follows the clause's closing dedent. How far outside
    // varies: in a plain select it lands in the clause's own parent, but
    // inside a bracketed CTE it sits beside the closing bracket, one or
    // more levels further up. Walk outwards until the line ends, whichever
    // level that happens on.
    let mut child = select_clause;
    for parent in parent_stack.iter().rev() {
        // The children of the parent that follow the child.
        for seg in parent.children().skip_while(|seg| *seg != child).skip(1) {
            if seg.is_type(SegmentType::NEWLINE) || seg.is_code() {
                // This includes closing brackets, so comments on the
                // enclosing expression cannot affect a nested SELECT.
                return false;
            }
            if seg.is_type(SegmentType::COMMENT) {
                return true;
            }
        }
        child = *parent;
    }
    false
}

/// Return whether a function segment is considered simple.
fn is_simple_function(segment: NodeRef<'_>) -> bool {
    segment
        .child(&[SegmentType::FUNCTION_NAME])
        .is_some_and(|name| name.raw().to_uppercase() == "CAST")
}

/// Return whether a cast expression wraps a simple expression.
fn is_simple_cast_expression(segment: NodeRef<'_>) -> bool {
    segment.is_type(SegmentType::CAST_EXPRESSION)
        && segment
            .children()
            .next()
            .is_some_and(is_simple_expression_segment)
}

/// Return whether a segment should be treated as a simple expression.
fn is_simple_expression_segment(segment: NodeRef<'_>) -> bool {
    if segment.is_any_type(&SIMPLE_TYPES) {
        return true;
    }
    if segment.is_type(SegmentType::FUNCTION) {
        return is_simple_function(segment);
    }
    if segment.is_type(SegmentType::CAST_EXPRESSION) {
        return is_simple_cast_expression(segment);
    }
    false
}

/// Return whether an expression child should be treated as simple.
fn is_simple_expression(segment: NodeRef<'_>, child_type: SegmentType) -> bool {
    if !segment.is_type(SegmentType::EXPRESSION) || segment.child(&[child_type]).is_none() {
        return false;
    }
    let mut children = segment.children();
    let first = children.next();
    // The expression has 1 or 2 children.
    if children.nth(1).is_some() {
        return false;
    }
    first.is_some_and(is_simple_expression_segment)
}

/// True if the segment has an implicit ORDER BY or GROUP BY column
/// reference (a column number).
///
/// This function was adapted from similar code in AM06.
fn has_implicit_column_references(segment: NodeRef<'_>) -> bool {
    if segment.is_any_type(&IMPLICIT_IGNORE_TYPES) {
        return false;
    }
    if segment.is_any_type(&IMPLICIT_CLAUSE_TYPES) {
        return segment
            .children()
            .any(|seg| seg.is_type(SegmentType::NUMERIC_LITERAL));
    }
    segment.children().any(has_implicit_column_references)
}

/// The targets of each band, and true if a simpler target follows a more
/// complex target.
struct Bands<'t> {
    seen: [Vec<NodeRef<'t>>; BANDS],
    violation_exists: bool,
    current_element_band: Option<usize>,
}

impl<'t> Bands<'t> {
    fn validate(&mut self, i: usize, segment: NodeRef<'t>) {
        // Check if we've seen a more complex select target element already
        if self.seen[i + 1..].iter().any(|band| !band.is_empty()) {
            // Found a violation (i.e. a simpler element that *follows* a
            // more complex element.
            self.violation_exists = true;
        }
        self.current_element_band = Some(i);
        self.seen[i].push(segment);
    }
}

/// CTE is order-sensitive only if CTE is referenced as SELECT * in set
/// expression.
fn is_cte_of_a_wildcard_in_a_set(parent_stack: &[NodeRef<'_>]) -> Result<bool, LintError> {
    for seg in parent_stack.iter().rev() {
        if !seg.is_type(SegmentType::COMMON_TABLE_EXPRESSION) {
            continue;
        }
        let cte_identifier = seg
            .child(&[SegmentType::IDENTIFIER])
            .ok_or_else(no_cte_identifier)?;
        let Some(with_compound_statement) = seg.parent() else {
            break;
        };
        let cte_name = cte_identifier.raw().to_uppercase();
        for reference in with_compound_statement.crawl(&[SegmentType::TABLE_REFERENCE]) {
            if reference.raw().to_uppercase() != cte_name {
                continue;
            }
            // The sqlfluff `path_to`: the segments from the statement to
            // the parent of the reference.
            let mut path = Vec::new();
            let mut step = reference;
            while step != with_compound_statement {
                let Some(parent) = step.parent() else {
                    break;
                };
                path.push(parent);
                step = parent;
            }
            if path
                .iter()
                .any(|step| step.is_type(SegmentType::SET_EXPRESSION))
                && path
                    .iter()
                    .filter(|step| step.is_type(SegmentType::SELECT_STATEMENT))
                    .any(|select_statement| {
                        select_statement
                            .descendants()
                            .any(|d| d.is_type(SegmentType::WILDCARD_EXPRESSION))
                    })
            {
                return Ok(true);
            }
        }
    }
    Ok(false)
}

/// The memory of one crawl: for each select target that a result of the
/// crawl moves, the target and the fix that puts its text in the new
/// position. The anchor of the fix is the target that it replaces.
#[derive(Default)]
struct Moved(Vec<(NodeId, Fix)>);

/// The rule `ST06` (`structure.column_order`).
pub struct RuleST06;

impl Rule for RuleST06 {
    fn code(&self) -> &'static str {
        "ST06"
    }
    fn name(&self) -> &'static str {
        "structure.column_order"
    }
    fn description(&self) -> &'static str {
        "Select wildcards then simple targets before calculations and aggregates."
    }
    fn groups(&self) -> &'static [&'static str] {
        &["all", "structure"]
    }
    fn aliases(&self) -> &'static [&'static str] {
        &["L034"]
    }
    fn is_fix_compatible(&self) -> bool {
        true
    }
    fn crawl_behaviour(&self) -> CrawlBehaviour {
        CrawlBehaviour::seeker(&CRAWL_TYPES)
    }
    fn eval(&self, context: &mut RuleContext<'_, '_>) -> Result<Vec<LintResult>, LintError> {
        let select_clause_segment = context.segment;
        let parent_stack = context.parent_stack();

        // insert, merge, create table, union are order-sensitive
        if parent_stack
            .iter()
            .any(|seg| seg.is_any_type(&ORDER_SENSITIVE_TYPES))
        {
            return Ok(Vec::new());
        }

        if is_cte_of_a_wildcard_in_a_set(&parent_stack)? {
            return Ok(Vec::new());
        }

        // Skip reordering for CREATE VIEW with explicit column list
        if is_view_with_explicit_columns(&parent_stack) {
            return Ok(Vec::new());
        }

        let select_target_elements: Vec<NodeRef<'_>> =
            select_clause_segment.children_of(&TARGET_TYPES).collect();
        if select_target_elements.is_empty() {
            return Ok(Vec::new());
        }

        // Track which bands have been seen, with additional empty list for
        // the non-matching elements. If we find a matching target element,
        // we append the element to the corresponding index.
        let mut bands = Bands {
            seen: Default::default(),
            violation_exists: false,
            current_element_band: None,
        };

        // Iterate through all the select targets to find any order
        // violations
        for &segment in &select_target_elements {
            // The band index of the current segment
            bands.current_element_band = None;

            // Band 0: the wildcards.
            if segment.child(&[SegmentType::WILDCARD_EXPRESSION]).is_some() {
                bands.validate(0, segment);
            }

            // Band 1: identify simple select target
            if segment.child(&[SegmentType::OBJECT_REFERENCE]).is_some() {
                bands.validate(1, segment);
            }
            if segment.child(&[SegmentType::LITERAL]).is_some() {
                bands.validate(1, segment);
            }
            if segment
                .child(&[SegmentType::CAST_EXPRESSION])
                .is_some_and(is_simple_cast_expression)
            {
                bands.validate(1, segment);
            }
            // Identify function
            if segment
                .child(&[SegmentType::FUNCTION])
                .is_some_and(is_simple_function)
            {
                bands.validate(1, segment);
            }
            // Identify simple expression
            if segment
                .child(&[SegmentType::EXPRESSION])
                .is_some_and(|e| is_simple_expression(e, SegmentType::CAST_EXPRESSION))
            {
                bands.validate(1, segment);
            }

            // If the target doesn't exist in the bands then it is 'complex'
            // and must go last
            if bands.current_element_band.is_none() {
                bands.seen[BANDS - 1].push(segment);
            }
        }

        if !bands.violation_exists {
            return Ok(Vec::new());
        }
        let result = LintResult::new(select_clause_segment.id());
        if parent_stack
            .last()
            .is_some_and(|parent| has_implicit_column_references(*parent))
        {
            // If there are implicit column references (i.e. column
            // numbers), warn but don't fix, because it's much more
            // complicated to autofix.
            return Ok(vec![result]);
        }
        // Create a list of all the edit fixes
        // We have to do this at the end of iterating through all the
        // select_target_elements to get the order correct. This means we
        // can't add a lint fix to each individual LintResult as we go
        let moves: Vec<(NodeRef<'_>, NodeRef<'_>)> = select_target_elements
            .iter()
            .copied()
            .zip(bands.seen.iter().flatten().copied())
            .filter(|(initial, replacement)| initial != replacement)
            .collect();
        let moved_targets: Vec<NodeRef<'_>> = moves.iter().map(|(initial, _)| *initial).collect();
        if has_comments(select_clause_segment, &parent_stack, &moved_targets) {
            // Warn but don't detach comments from targets that would move.
            return Ok(vec![result]);
        }
        // sqll: a result of this crawl replaces a target above this select
        // clause. The edits of the 2 results overlap, and the fix loop
        // applies no fix of a rule with such edits. Thus this result has
        // only the fix that moves that target. The next loop lints this
        // select clause again in its new position.
        let moved = context.memory.get_or_default::<Moved>();
        let replaced_above = parent_stack
            .iter()
            .find(|parent| moved.0.iter().any(|(_, fix)| fix.anchor() == parent.id()));
        if let Some(above) = replaced_above {
            let fixes = moved
                .0
                .iter()
                .filter(|(target, _)| *target == above.id())
                .map(|(_, fix)| fix.clone())
                .take(1)
                .collect();
            return Ok(vec![LintResult { fixes, ..result }]);
        }
        let fixes: Vec<Fix> = moves
            .iter()
            .map(|(initial, replacement)| Fix::Replace {
                anchor: initial.id(),
                text: replacement.raw().to_string(),
            })
            .collect();
        // The fix loop does not apply fixes that the source map refuses.
        if result_edits(select_clause_segment.tree(), &fixes).is_ok() {
            moved.0.extend(
                moves
                    .iter()
                    .map(|(_, replacement)| replacement.id())
                    .zip(fixes.iter().cloned()),
            );
        }
        // Anchoring on the select statement segment ensures that select
        // statements which include macro targets are ignored when
        // ignore_templated_areas is set
        Ok(vec![LintResult { fixes, ..result }])
    }
}
