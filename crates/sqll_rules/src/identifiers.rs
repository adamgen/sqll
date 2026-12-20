// This file is a port of sqlfluff 4.4.0 code:
// src/sqlfluff/utils/identifers.py (identifiers_policy_applicable).
// Source: https://github.com/sqlfluff/sqlfluff, tag 4.4.0,
// commit 0348222a3bcdb0226563f7349c5a39beb0641955.
// Copyright (c) 2018-2026 Alan Cruickshank. MIT License: see
// crates/LICENSE-sqlfluffrs.md. See THIRD_PARTY.md.

//! Helper for identifiers, for more than one rule bundle (CP02, RF04, RF05).

use sqll_tree::{NodeRef, SegmentType};

const ALIAS_PARENT_TYPES: [SegmentType; 3] = [
    SegmentType::ALIAS_EXPRESSION,
    SegmentType::COLUMN_DEFINITION,
    SegmentType::WITH_COMPOUND_STATEMENT,
];

/// Does `(un)quoted_identifiers_policy` apply to this segment?
///
/// sqll: sqlfluff gives the function the `parent_stack` of the segment. The
/// parent stack is the ancestors of `segment` in the tree.
pub fn identifiers_policy_applicable(policy: &str, segment: NodeRef<'_>) -> bool {
    if policy == "all" {
        return true;
    }
    if policy == "none" {
        return false;
    }
    let is_alias = segment
        .parent()
        .is_some_and(|p| p.is_any_type(&ALIAS_PARENT_TYPES));
    if policy == "aliases" && is_alias {
        return true;
    }
    if !is_alias || (policy != "column_aliases" && policy != "table_aliases") {
        return false;
    }
    let mut is_inside_from = false;
    let mut parent = segment.parent();
    while let Some(p) = parent {
        if p.is_type(SegmentType::FROM_CLAUSE) {
            is_inside_from = true;
            break;
        }
        parent = p.parent();
    }
    if policy == "column_aliases" {
        !is_inside_from
    } else {
        is_inside_from
    }
}
