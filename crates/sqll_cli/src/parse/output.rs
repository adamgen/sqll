//! The JSON output of "sqlfluff parse -f json", byte for byte.
//!
//! sqlfluff prints json.dumps(records) of Python and a newline. json.dumps
//! puts ", " between items and ": " after a key, keeps the key order, and
//! escapes each character that is not printable ASCII (ensure_ascii):
//! "\uXXXX", with a surrogate pair above U+FFFF.
//!
//! The writer walks the syntax tree (the parse interface, S3b C9) and
//! writes the JSON of its record (Node::as_record of sqll_parser, with
//! show_raw) with no record value between them (S3 T15). The tests compare
//! the two.
//!
//! With --include-meta, "sqlfluff parse" also gives the source position of
//! each segment (include_position=include_meta in cli/commands.py): the 6
//! keys of TemplatedFile.source_position_dict_from_slice come before the
//! key of the segment in its record. Then the records of 2 children have
//! the same keys, so the children are a list of records; one child gives
//! its record (BaseSegment.structural_simplify). The positions come from
//! the source map of the tree (docs/interfaces/source-map.md), in code
//! points, as sqlfluff (S6 T9).

use std::io::{self, Write};

use sqll_source::{LineIndex, SourceMap};
use sqll_tree::{Meta, NodeId, SegmentKind, SegmentType, SyntaxTree, Variant};

/// Write the text as a JSON string of Python json.dumps (ensure_ascii).
pub fn write_json_str<W: Write>(w: &mut W, text: &str) -> io::Result<()> {
    w.write_all(b"\"")?;
    let bytes = text.as_bytes();
    let mut start = 0;
    for (i, c) in text.char_indices() {
        let escape: &[u8] = match c {
            '"' => b"\\\"",
            '\\' => b"\\\\",
            '\n' => b"\\n",
            '\r' => b"\\r",
            '\t' => b"\\t",
            '\u{8}' => b"\\b",
            '\u{c}' => b"\\f",
            ' '..='~' => continue,
            _ => b"",
        };
        w.write_all(&bytes[start..i])?;
        if escape.is_empty() {
            let mut units = [0u16; 2];
            for unit in c.encode_utf16(&mut units) {
                write!(w, "\\u{unit:04x}")?;
            }
        } else {
            w.write_all(escape)?;
        }
        start = i + c.len_utf8();
    }
    w.write_all(&bytes[start..])?;
    w.write_all(b"\"")
}

/// The options of the record (sqlfluff parse --code-only, --include-meta).
#[derive(Clone, Copy)]
pub struct RecordOptions {
    pub code_only: bool,
    pub include_meta: bool,
}

/// The static facts of a kind for the record, computed at the first use of
/// the kind (`KindFacts::of`).
#[derive(Clone, Copy)]
struct KindFacts {
    /// `Node::is_code` of a leaf: no instance type, type, or class type of
    /// whitespace, a newline, or a comment.
    leaf_code: bool,
    /// A leaf of this kind is code in its own value (`Node::to_tuple`): no
    /// instance type "whitespace", "newline", or "comment".
    value_code: bool,
    /// The class types have "raw".
    raw_class: bool,
}

impl KindFacts {
    fn of(kind: SegmentKind) -> Self {
        let data = kind.data();
        let ty = data.ty.name();
        let instance = |names: &[&str]| {
            data.instance_types
                .iter()
                .any(|t| names.contains(&t.name()))
        };
        let class = |name: &str| data.class_types.iter().any(|t| t.name() == name);
        let non_code = instance(&[
            "whitespace",
            "newline",
            "comment",
            "inline_comment",
            "block_comment",
            "trailing_newline",
        ]) || ty.contains("comment")
            || matches!(ty, "whitespace" | "newline")
            || class("comment");
        KindFacts {
            leaf_code: !non_code,
            value_code: !instance(&["whitespace", "newline", "comment"]),
            raw_class: class("raw"),
        }
    }
}

/// The source text of a tree, to give the sqlfluff position of a source
/// byte offset: the line (from 1), the position in the line (from 1, in
/// code points), and the file position (from 0, in code points). Only "\n"
/// ends a line, and a "\n" is the last character of its line
/// (TemplatedFile.get_line_pos_of_char_pos).
struct SourcePositions<'t> {
    text: &'t str,
    lines: &'t LineIndex,
    /// The source map: it has the code point offset of each byte offset.
    /// A tree with no source map has its templated text as the source text.
    map: Option<&'t SourceMap>,
    ascii: bool,
}

impl<'t> SourcePositions<'t> {
    fn new(tree: &'t SyntaxTree) -> Self {
        let map = tree.source_map().map(|m| &**m);
        SourcePositions {
            text: tree.source_text(),
            lines: map.map_or(tree.line_index(), SourceMap::source_lines),
            map,
            ascii: map.is_none() && tree.source_text().is_ascii(),
        }
    }

    /// The code point offset of a byte offset at a character.
    fn char_of(&self, byte: usize) -> usize {
        match self.map {
            Some(map) => map
                .source_char_of_byte(byte)
                .expect("a source range is a range of characters"),
            None if self.ascii => byte,
            None => self.text[..byte].chars().count(),
        }
    }

    /// The line, the line position, and the file position of a byte offset.
    fn point(&self, byte: usize) -> [usize; 3] {
        // The last line that starts at the byte or before it.
        let start_of = |line: usize| self.lines.line_start(line).expect("a line of the index");
        let (mut line, mut last) = (1, self.lines.line_count());
        while line < last {
            let mid = line + (last - line).div_ceil(2);
            if start_of(mid) <= byte {
                line = mid;
            } else {
                last = mid - 1;
            }
        }
        let file_pos = self.char_of(byte);
        [line, file_pos - self.char_of(start_of(line)) + 1, file_pos]
    }
}

/// The position keys of a record, in the order of sqlfluff: the line, the
/// line position, and the file position of the start, then of the end.
const POSITION_KEYS: [&str; 6] = [
    "start_line_no",
    "start_line_pos",
    "start_file_pos",
    "end_line_no",
    "end_line_pos",
    "end_file_pos",
];

/// True if two of the keys are equal.
fn has_duplicates(keys: &[SegmentType]) -> bool {
    if keys.len() <= 16 {
        keys.iter()
            .enumerate()
            .any(|(i, k)| keys[i + 1..].contains(k))
    } else {
        let mut seen = std::collections::HashSet::with_capacity(keys.len());
        !keys.iter().all(|k| seen.insert(*k))
    }
}

/// The writer of one record. `unparsable` becomes true if the record has
/// the key "unparsable" (an unparsable segment).
struct RecordWriter<'w, 't, W: Write> {
    w: &'w mut W,
    tree: &'t SyntaxTree,
    options: RecordOptions,
    unparsable: bool,
    /// The facts of each kind that the writer found, by kind index.
    facts: Vec<Option<KindFacts>>,
    /// `Node::is_code` of each node, only for `code_only`.
    code: Vec<bool>,
    /// The relevant children of the open nodes, one range for each.
    stack: Vec<NodeId>,
    keys: Vec<SegmentType>,
    /// The source text, only if the records have the position keys.
    positions: Option<SourcePositions<'t>>,
}

impl<'w, 't, W: Write> RecordWriter<'w, 't, W> {
    fn new(
        w: &'w mut W,
        tree: &'t SyntaxTree,
        options: RecordOptions,
        include_position: bool,
    ) -> Self {
        let mut writer = RecordWriter {
            w,
            tree,
            options,
            unparsable: false,
            facts: vec![None; SegmentKind::COUNT],
            code: Vec::new(),
            stack: Vec::new(),
            keys: Vec::new(),
            positions: include_position.then(|| SourcePositions::new(tree)),
        };
        if options.code_only {
            writer.code = writer.code_flags();
        }
        writer
    }

    fn facts(&mut self, kind: SegmentKind) -> KindFacts {
        let slot = &mut self.facts[kind.index() as usize];
        *slot.get_or_insert_with(|| KindFacts::of(kind))
    }

    /// `Node::is_code` of each node: a leaf by its kind, an unparsable node
    /// always, a segment if one of its children is code, else false. The
    /// children of a node come after it, so one pass from the end sets each
    /// segment from its children.
    fn code_flags(&mut self) -> Vec<bool> {
        let tree = self.tree;
        let mut code: Vec<bool> = tree
            .nodes()
            .map(|id| match tree.variant(id) {
                Variant::Raw => self.facts(tree.kind(id)).leaf_code,
                Variant::Unparsable => true,
                Variant::Segment | Variant::Meta | Variant::Empty => false,
            })
            .collect();
        let ids: Vec<NodeId> = tree.nodes().collect();
        for &id in ids.iter().rev() {
            if !code[id.index()] {
                continue;
            }
            if let Some(p) = tree.parent(id) {
                if tree.variant(p) == Variant::Segment {
                    code[p.index()] = true;
                }
            }
        }
        code
    }

    fn is_code(&self, id: NodeId) -> bool {
        self.code[id.index()]
    }

    /// Write {"key": value} of the node: structural_simplify(to_tuple(node)).
    fn entry(&mut self, id: NodeId) -> io::Result<()> {
        self.w.write_all(b"{")?;
        self.pair(id)?;
        self.w.write_all(b"}")
    }

    /// Write "key": value of the node, after its position keys if the
    /// records have them.
    fn pair(&mut self, id: NodeId) -> io::Result<()> {
        let ty = self.tree.ty(id);
        if ty == SegmentType::UNPARSABLE {
            self.unparsable = true;
        }
        if let Some(positions) = &self.positions {
            let source = self.tree.source_range(id);
            let start = positions.point(source.start);
            let end = if source.is_empty() {
                start
            } else {
                positions.point(source.end)
            };
            for (key, value) in POSITION_KEYS.iter().zip(start.iter().chain(&end)) {
                write!(self.w, "\"{key}\": {value}, ")?;
            }
        }
        write_json_str(self.w, ty.name())?;
        self.w.write_all(b": ")?;
        self.value(id)
    }

    /// The value of the node in its 1-key mapping. This follows
    /// Node::to_tuple and Node::structural_simplify of sqll_parser
    /// (parser/types.rs) with show_raw: a raw text is a string, a tuple with
    /// no children is null, and a tuple with children is a mapping, or a
    /// list of 1-key mappings if 2 children have the same key. A
    /// placeholder has its source text (the sqlfluff
    /// TemplateSegment.to_tuple).
    fn value(&mut self, id: NodeId) -> io::Result<()> {
        let RecordOptions {
            code_only,
            include_meta,
        } = self.options;
        let tree = self.tree;
        match tree.variant(id) {
            Variant::Raw => {
                if code_only && !self.facts(tree.kind(id)).value_code {
                    self.w.write_all(b"null")
                } else {
                    write_json_str(self.w, tree.raw(id))
                }
            }
            Variant::Meta => {
                if !include_meta {
                    self.w.write_all(b"null")
                } else if let Some(Meta::Template { .. }) = tree.kind(id).data().meta {
                    let source = &tree.source_text()[tree.source_range(id)];
                    write_json_str(self.w, source)
                } else {
                    self.w.write_all(b"\"\"")
                }
            }
            Variant::Segment => {
                let start = self.stack.len();
                for c in tree.children(id) {
                    if !(code_only && !self.is_code(c)) && (include_meta || !tree.is_meta(c)) {
                        self.stack.push(c);
                    }
                }
                if self.stack.len() - start == 1
                    && self.facts(tree.kind(id)).raw_class
                    && tree.variant(self.stack[start]) == Variant::Raw
                {
                    let only = self.stack[start];
                    self.stack.truncate(start);
                    return write_json_str(self.w, tree.raw(only));
                }
                self.children(start)
            }
            Variant::Unparsable => {
                let start = self.stack.len();
                for c in tree.children(id) {
                    if !(code_only && !self.is_code(c)) {
                        self.stack.push(c);
                    }
                }
                self.children(start)
            }
            Variant::Empty => self.w.write_all(b"null"),
        }
    }

    /// Write the children `stack[start..]` and remove them from the stack.
    /// With the position keys, the records of 2 children have equal keys.
    fn children(&mut self, start: usize) -> io::Result<()> {
        let end = self.stack.len();
        if start == end {
            return self.w.write_all(b"null");
        }
        let list = if self.positions.is_some() {
            end - start > 1
        } else {
            self.keys.clear();
            for i in start..end {
                let ty = self.tree.ty(self.stack[i]);
                self.keys.push(ty);
            }
            has_duplicates(&self.keys)
        };
        self.w.write_all(if list { b"[" } else { b"{" })?;
        for i in start..end {
            if i > start {
                self.w.write_all(b", ")?;
            }
            let child = self.stack[i];
            if list {
                self.entry(child)?;
            } else {
                self.pair(child)?;
            }
        }
        self.stack.truncate(start);
        self.w.write_all(if list { b"]" } else { b"}" })
    }
}

/// Write [{"filepath": PATH, "segments": RECORD}] and a newline. RECORD is
/// the record of the root of the tree, or null if there is no tree (a
/// parse error). Return true if the record has an unparsable segment. As
/// "sqlfluff parse", the records have the position keys if the options
/// include the meta segments.
pub fn write_parse_json<W: Write>(
    out: W,
    filepath: &str,
    tree: Option<&SyntaxTree>,
    options: RecordOptions,
) -> io::Result<bool> {
    write_record_json(out, filepath, tree, options, options.include_meta)
}

/// [`write_parse_json`], with or without the position keys.
fn write_record_json<W: Write>(
    out: W,
    filepath: &str,
    tree: Option<&SyntaxTree>,
    options: RecordOptions,
    include_position: bool,
) -> io::Result<bool> {
    let mut out = io::BufWriter::with_capacity(1 << 16, out);
    out.write_all(b"[{\"filepath\": ")?;
    write_json_str(&mut out, filepath)?;
    out.write_all(b", \"segments\": ")?;
    let unparsable = match tree {
        Some(tree) => {
            let mut writer = RecordWriter::new(&mut out, tree, options, include_position);
            writer.entry(tree.root())?;
            writer.unparsable
        }
        None => {
            out.write_all(b"null")?;
            false
        }
    };
    out.write_all(b"}]\n")?;
    out.flush()?;
    Ok(unparsable)
}

#[cfg(test)]
pub mod oracle {
    //! The output of sqll before S3 T15: the record value of
    //! Node::as_record, serialized by serde_json with the separators and
    //! escapes of Python json.dumps. The tests compare the writer with it.

    use std::io::{self, Write};

    use serde::Serialize;
    use serde_json::ser::{CharEscape, Formatter, Serializer};
    use serde_yaml_ng::Value;
    use sqll_parser::parser::Node;

    #[derive(Default)]
    pub struct PythonFormatter;

    impl Formatter for PythonFormatter {
        fn begin_array_value<W: ?Sized + Write>(
            &mut self,
            w: &mut W,
            first: bool,
        ) -> io::Result<()> {
            if first {
                Ok(())
            } else {
                w.write_all(b", ")
            }
        }

        fn begin_object_key<W: ?Sized + Write>(
            &mut self,
            w: &mut W,
            first: bool,
        ) -> io::Result<()> {
            if first {
                Ok(())
            } else {
                w.write_all(b", ")
            }
        }

        fn begin_object_value<W: ?Sized + Write>(&mut self, w: &mut W) -> io::Result<()> {
            w.write_all(b": ")
        }

        fn write_string_fragment<W: ?Sized + Write>(
            &mut self,
            w: &mut W,
            fragment: &str,
        ) -> io::Result<()> {
            let mut start = 0;
            for (i, c) in fragment.char_indices() {
                if c <= '~' {
                    continue;
                }
                w.write_all(fragment[start..i].as_bytes())?;
                let mut units = [0u16; 2];
                for unit in c.encode_utf16(&mut units) {
                    write!(w, "\\u{unit:04x}")?;
                }
                start = i + c.len_utf8();
            }
            w.write_all(fragment[start..].as_bytes())
        }

        fn write_char_escape<W: ?Sized + Write>(
            &mut self,
            w: &mut W,
            escape: CharEscape,
        ) -> io::Result<()> {
            let text = match escape {
                CharEscape::Quote => "\\\"",
                CharEscape::ReverseSolidus => "\\\\",
                CharEscape::Solidus => "\\/",
                CharEscape::Backspace => "\\b",
                CharEscape::FormFeed => "\\f",
                CharEscape::LineFeed => "\\n",
                CharEscape::CarriageReturn => "\\r",
                CharEscape::Tab => "\\t",
                CharEscape::AsciiControl(byte) => return write!(w, "\\u{byte:04x}"),
            };
            w.write_all(text.as_bytes())
        }
    }

    pub fn to_python_json<T: Serialize + ?Sized>(value: &T) -> Vec<u8> {
        let mut out = Vec::new();
        let mut ser = Serializer::with_formatter(&mut out, PythonFormatter);
        value.serialize(&mut ser).expect("a value serializes");
        out
    }

    fn has_unparsable(value: &Value) -> bool {
        match value {
            Value::Mapping(map) => map
                .iter()
                .any(|(k, v)| k.as_str() == Some("unparsable") || has_unparsable(v)),
            Value::Sequence(items) => items.iter().any(has_unparsable),
            _ => false,
        }
    }

    /// The output and the unparsable flag of sqll before T15.
    pub fn parse_json(
        filepath: &str,
        root: Option<&Node>,
        code_only: bool,
        include_meta: bool,
    ) -> (Vec<u8>, bool) {
        let record = root
            .and_then(|node| node.as_record(code_only, true, include_meta))
            .unwrap_or(Value::Null);
        let mut out = b"[{\"filepath\": ".to_vec();
        out.extend(to_python_json(filepath));
        out.extend(b", \"segments\": ");
        out.extend(to_python_json(&record));
        out.extend(b"}]\n");
        (out, has_unparsable(&record))
    }
}

#[cfg(test)]
pub mod position_oracle {
    //! The record of "sqlfluff parse -m" of a syntax tree, made as the
    //! Python code of sqlfluff 4.4.0 makes it: a value for each record
    //! (BaseSegment.to_tuple with include_position, and
    //! BaseSegment.structural_simplify with its search for duplicate keys),
    //! and the position of each point from one pass over the source text
    //! (TemplatedFile.source_position_dict_from_slice). The tests compare
    //! the writer with it.

    use serde_yaml_ng::{Mapping, Value};
    use sqll_tree::{Meta, NodeId, SyntaxTree, Variant};

    use super::{oracle, POSITION_KEYS};

    /// The line, the line position, and the file position of each byte
    /// offset of the text that is at a character, and of its end.
    fn points(text: &str) -> Vec<[usize; 3]> {
        let mut out = vec![[0; 3]; text.len() + 1];
        let (mut line, mut pos, mut count) = (1, 1, 0);
        for (byte, c) in text.char_indices() {
            out[byte] = [line, pos, count];
            count += 1;
            if c == '\n' {
                line += 1;
                pos = 1;
            } else {
                pos += 1;
            }
        }
        out[text.len()] = [line, pos, count];
        out
    }

    /// The sqlfluff `is_code`. The ported parser gives each unparsable
    /// section as code (`Node::is_code`).
    fn is_code(tree: &SyntaxTree, id: NodeId) -> bool {
        tree.variant(id) == Variant::Unparsable || tree.node(id).is_code()
    }

    /// `structural_simplify(to_tuple(node))` with show_raw, include_meta,
    /// and include_position: the position keys, then the type of the node
    /// with its value.
    fn record(tree: &SyntaxTree, id: NodeId, code_only: bool, points: &[[usize; 3]]) -> Mapping {
        let source = tree.source_range(id);
        let mut result = Mapping::new();
        let values = points[source.start].iter().chain(&points[source.end]);
        for (key, value) in POSITION_KEYS.iter().zip(values) {
            result.insert((*key).into(), (*value as u64).into());
        }
        let text = |id: NodeId| Value::String(tree.raw(id).to_string());
        let value = match tree.variant(id) {
            // With code_only, a leaf that is not code has no text
            // (Node::to_tuple of the ported parser). Its parent removes it,
            // thus this is only for a tree that is one such leaf.
            Variant::Raw if code_only && !is_code(tree, id) => Value::Null,
            Variant::Raw => text(id),
            Variant::Meta => match tree.kind(id).data().meta {
                Some(Meta::Template { .. }) => tree.source_text()[source].into(),
                _ => "".into(),
            },
            Variant::Empty => Value::Null,
            Variant::Segment | Variant::Unparsable => {
                let children: Vec<NodeId> = tree
                    .children(id)
                    .filter(|&c| !code_only || (is_code(tree, c) && !tree.is_meta(c)))
                    .collect();
                // A segment of a raw class with one leaf is a leaf of
                // sqlfluff (Node::to_tuple of the ported parser).
                let raw_class = tree.class_types(id).iter().any(|t| t.name() == "raw");
                let leaf = tree.variant(id) == Variant::Segment
                    && raw_class
                    && children.len() == 1
                    && tree.variant(children[0]) == Variant::Raw;
                let contents: Vec<Mapping> = children
                    .iter()
                    .map(|&c| record(tree, c, code_only, points))
                    .collect();
                let keys: Vec<&Value> = contents.iter().flat_map(Mapping::keys).collect();
                let duplicates = keys
                    .iter()
                    .enumerate()
                    .any(|(i, k)| keys[i + 1..].contains(k));
                if leaf {
                    text(children[0])
                } else if contents.is_empty() {
                    Value::Null
                } else if duplicates {
                    Value::Sequence(contents.into_iter().map(Value::Mapping).collect())
                } else {
                    Value::Mapping(contents.into_iter().flatten().collect())
                }
            }
        };
        result.insert(tree.ty(id).name().into(), value);
        result
    }

    /// The output of "sqlfluff parse -f json -m" (with -c if code_only) for
    /// the tree.
    pub fn parse_json(filepath: &str, tree: &SyntaxTree, code_only: bool) -> Vec<u8> {
        let points = points(tree.source_text());
        let record = Value::Mapping(record(tree, tree.root(), code_only, &points));
        let mut out = b"[{\"filepath\": ".to_vec();
        out.extend(oracle::to_python_json(filepath));
        out.extend(b", \"segments\": ");
        out.extend(oracle::to_python_json(&record));
        out.extend(b"}]\n");
        out
    }
}

#[cfg(test)]
mod tests {
    use std::borrow::Cow;
    use std::sync::Arc;

    use sqll_parser::parser::{MetaType, Node, RawSegmentKwargs};
    use sqll_tree::KindData;

    use super::*;

    fn json_str(text: &str) -> String {
        let mut out = Vec::new();
        write_json_str(&mut out, text).unwrap();
        String::from_utf8(out).unwrap()
    }

    #[test]
    fn python_separators_and_escapes() {
        let mut map = serde_yaml_ng::Mapping::new();
        let text = "x\u{e9}\u{1f600}\"\\/".to_string();
        map.insert(
            "b".into(),
            serde_yaml_ng::Value::Sequence(vec!["x".into(), text.into()]),
        );
        map.insert("a".into(), "\t\u{1}\u{7f}~".into());
        let got =
            String::from_utf8(oracle::to_python_json(&serde_yaml_ng::Value::Mapping(map))).unwrap();
        // The output of Python json.dumps for the same value.
        let want = r#"{"b": ["x", "x\u00e9\ud83d\ude00\"\\/"], "a": "\t\u0001\u007f~"}"#;
        assert_eq!(got, want);
    }

    #[test]
    fn the_string_escapes_are_those_of_the_oracle_for_each_character() {
        let all: String = (0..=0x10ffffu32).filter_map(char::from_u32).collect();
        assert_eq!(
            json_str(&all).into_bytes(),
            oracle::to_python_json(all.as_str())
        );
        for text in ["", "a", "\"", "\\", "\u{7f}", "a\u{0}b", "\u{10ffff}z"] {
            assert_eq!(json_str(text).into_bytes(), oracle::to_python_json(text));
        }
    }

    fn names(types: &[SegmentType]) -> Vec<String> {
        types.iter().map(|t| t.name().to_string()).collect()
    }

    /// The first kind of the variant and type for which `pick` is true.
    fn kind(variant: Variant, ty: &str, pick: impl Fn(&KindData) -> bool) -> SegmentKind {
        let ty = SegmentType::from_name(ty).expect("a type");
        *ty.kinds()
            .iter()
            .find(|k| k.data().variant == variant && pick(k.data()))
            .unwrap_or_else(|| panic!("no {variant:?} kind of {ty:?}"))
    }

    /// The first kind of the variant for which `pick` is true.
    fn kind_where(variant: Variant, pick: impl Fn(&KindData) -> bool) -> SegmentKind {
        SegmentKind::all()
            .find(|k| k.data().variant == variant && pick(k.data()))
            .unwrap_or_else(|| panic!("no {variant:?} kind"))
    }

    fn has(types: &[SegmentType], name: &str) -> bool {
        types.iter().any(|t| t.name() == name)
    }

    /// A parser leaf with the static data of the kind.
    fn leaf(kind: SegmentKind, text: &str) -> Node {
        let d = kind.data();
        Node::Raw {
            segment_class: Cow::Borrowed(d.class),
            segment_type: Cow::Borrowed(d.ty.name()),
            raw: text.to_string(),
            pos_marker: None,
            instance_types: names(d.instance_types),
            class_types: names(d.class_types),
            segment_kwargs: RawSegmentKwargs {
                trim_chars: d
                    .trim_chars
                    .map(|t| Arc::new(t.iter().map(|s| s.to_string()).collect())),
                quoted_value: d.quoted_value.map(|(a, b)| (a.to_string(), b.to_string())),
                escape_replacements: d.escape_replacements.map(|e| {
                    Arc::new(
                        e.iter()
                            .map(|(a, b)| (a.to_string(), b.to_string()))
                            .collect(),
                    )
                }),
            },
        }
    }

    /// A parser segment with the static data of the kind.
    fn segment(kind: SegmentKind, children: Vec<Node>) -> Node {
        let d = kind.data();
        Node::Segment {
            segment_class: Cow::Borrowed(d.class),
            segment_type: Some(Cow::Borrowed(d.ty.name())),
            pos_marker: None,
            class_types: names(d.class_types),
            children,
        }
    }

    fn meta(meta_type: MetaType) -> Node {
        Node::Meta {
            meta_type,
            pos_marker: None,
        }
    }

    /// The templated text of a parser tree: the texts of its leaves.
    fn text(node: &Node, out: &mut String) {
        match node {
            Node::Raw { raw, .. } => out.push_str(raw),
            Node::Segment { children, .. } | Node::Unparsable { children, .. } => {
                children.iter().for_each(|c| text(c, out))
            }
            Node::Meta { .. } | Node::Empty => {}
        }
    }

    /// Trees with each case of the record: duplicate keys (a list), unique
    /// keys (a mapping), a segment of the class "raw" with 1 child, empty
    /// children, meta segments, comments and whitespace (code_only), an
    /// unparsable segment, an empty node, and escapes. Each node has the
    /// static data of a kind, so that the conversion takes it.
    fn trees() -> Vec<Node> {
        let any = |_: &KindData| true;
        let ws = || leaf(kind(Variant::Raw, "whitespace", any), " ");
        let nl = || leaf(kind(Variant::Raw, "newline", any), "\n");
        let kw_kind = kind(Variant::Raw, "keyword", |d| {
            has(d.instance_types, "keyword")
        });
        let kw = |t: &str| leaf(kw_kind, t);
        let comment = leaf(
            kind_where(Variant::Raw, |d| has(d.instance_types, "comment")),
            "-- \u{e9}\"x\\",
        );
        let inline = leaf(kind(Variant::Raw, "inline_comment", any), "-- i");
        let block = leaf(kind(Variant::Raw, "block_comment", any), "/* b */");
        let file = kind(Variant::Segment, "file", any);
        let raw_segment = kind_where(Variant::Segment, |d| has(d.class_types, "raw"));
        let not_raw = kind(Variant::Segment, "column_reference", |d| {
            !has(d.class_types, "raw")
        });
        let statement = kind(Variant::Segment, "select_statement", any);
        let named = |ty: &str| segment(kind(Variant::Segment, ty, any), vec![]);
        let literal = segment(raw_segment, vec![kw("1")]);
        let literal_ws = segment(raw_segment, vec![ws(), kw("2")]);
        let literal_meta = segment(
            raw_segment,
            vec![meta(MetaType::Indent { is_implicit: false }), kw("4")],
        );
        let column = segment(not_raw, vec![kw("3")]);
        let unparsable = Node::Unparsable {
            expected: "x".to_string(),
            pos_marker: None,
            children: vec![
                kw("BAD"),
                ws(),
                meta(MetaType::Indent { is_implicit: false }),
                comment.clone(),
                segment(statement, vec![comment.clone()]),
            ],
        };
        let select = segment(
            statement,
            vec![
                kw("SELECT"),
                meta(MetaType::Indent { is_implicit: true }),
                ws(),
                literal,
                literal_ws,
                literal_meta,
                column,
                leaf(kind(Variant::Raw, "comma", any), ","),
                kw("FROM"),
                meta(MetaType::Dedent { is_implicit: false }),
                comment.clone(),
                block.clone(),
                Node::Empty,
                segment(statement, vec![]),
                segment(statement, vec![ws(), comment.clone()]),
                segment(raw_segment, vec![meta(MetaType::TemplateLoop)]),
            ],
        );
        let unique = segment(
            file,
            vec![
                select.clone(),
                nl(),
                unparsable.clone(),
                meta(MetaType::EndOfFile),
                meta(MetaType::Template {
                    source_str: "{{x}}".to_string(),
                    block_type: "templated".to_string(),
                }),
            ],
        );
        let duplicates = segment(
            file,
            vec![select.clone(), nl(), select, nl(), unparsable.clone()],
        );
        let many: Vec<Node> = (0..40)
            .map(|i| kw(if i == 39 { "k0" } else { "k" }))
            .collect();
        let many_unique: Vec<Node> = [
            "select_statement",
            "column_reference",
            "from_clause",
            "where_clause",
            "join_clause",
            "table_reference",
            "expression",
            "function",
        ]
        .iter()
        .map(|t| named(t))
        .collect();
        let many_types: Vec<Node> = ["expression", "function", "expression"]
            .iter()
            .cycle()
            .take(20)
            .map(|t| named(t))
            .chain([named("from_clause")])
            .collect();
        vec![
            unique,
            duplicates,
            segment(file, many),
            segment(file, many_unique),
            segment(file, many_types),
            segment(file, vec![]),
            segment(file, vec![comment.clone(), inline, block, ws()]),
            segment(file, vec![unparsable]),
            Node::Empty,
            meta(MetaType::EndOfFile),
            kw("\t\u{1}\u{1f600}"),
            comment,
        ]
    }

    #[test]
    fn the_writer_gives_the_output_of_the_record() {
        for (i, node) in trees().iter().enumerate() {
            let mut sql = String::new();
            text(node, &mut sql);
            let converted = sqll_syntax::from_node(node, sql).expect("the conversion");
            for code_only in [false, true] {
                for include_meta in [false, true] {
                    let options = RecordOptions {
                        code_only,
                        include_meta,
                    };
                    let mut got = Vec::new();
                    let unparsable = write_record_json(
                        &mut got,
                        "d/\u{e9}.sql",
                        Some(&converted.tree),
                        options,
                        false,
                    )
                    .unwrap();
                    let (want, want_unparsable) =
                        oracle::parse_json("d/\u{e9}.sql", Some(node), code_only, include_meta);
                    assert_eq!(
                        String::from_utf8(got).unwrap(),
                        String::from_utf8(want).unwrap(),
                        "tree {i}, code_only {code_only}, include_meta {include_meta}"
                    );
                    assert_eq!(unparsable, want_unparsable, "tree {i}");
                }
            }
        }
        let mut got = Vec::new();
        let options = RecordOptions {
            code_only: false,
            include_meta: false,
        };
        assert!(!write_parse_json(&mut got, "stdin", None, options).unwrap());
        assert_eq!(got, oracle::parse_json("stdin", None, false, false).0);
    }

    /// With the meta segments, the writer also gives the position keys:
    /// the output of the position oracle for each invented tree. With no
    /// source map, the source text is the templated text.
    #[test]
    fn the_writer_gives_the_positions_of_the_record() {
        for (i, node) in trees().iter().enumerate() {
            let mut sql = String::new();
            text(node, &mut sql);
            let tree = sqll_syntax::from_node(node, sql)
                .expect("the conversion")
                .tree;
            for code_only in [false, true] {
                let options = RecordOptions {
                    code_only,
                    include_meta: true,
                };
                let mut got = Vec::new();
                write_parse_json(&mut got, "d/\u{e9}.sql", Some(&tree), options).unwrap();
                let want = position_oracle::parse_json("d/\u{e9}.sql", &tree, code_only);
                assert_eq!(
                    String::from_utf8(got).unwrap(),
                    String::from_utf8(want).unwrap(),
                    "tree {i}, code_only {code_only}"
                );
            }
        }
    }

    /// With no meta segments, a record has no position key.
    #[test]
    fn a_record_with_no_meta_segments_has_no_position_key() {
        let node = &trees()[0];
        let mut sql = String::new();
        text(node, &mut sql);
        let tree = sqll_syntax::from_node(node, sql).unwrap().tree;
        for code_only in [false, true] {
            let options = RecordOptions {
                code_only,
                include_meta: false,
            };
            let mut got = Vec::new();
            write_parse_json(&mut got, "a.sql", Some(&tree), options).unwrap();
            let got = String::from_utf8(got).unwrap();
            assert!(POSITION_KEYS.iter().all(|key| !got.contains(key)), "{got}");
        }
    }

    /// The position of each byte offset of a text: the line and the line
    /// position count code points, only "\n" ends a line, and a "\n" is
    /// the last character of its line.
    #[test]
    fn a_point_is_the_line_the_line_position_and_the_file_position() {
        // "é" has 2 bytes, "😀" has 4 bytes.
        let text = "a\u{e9}\n\u{1f600}\r\nb";
        let keyword = kind(Variant::Raw, "keyword", |d| {
            has(d.instance_types, "keyword")
        });
        let tree = sqll_syntax::from_node(&leaf(keyword, text), text.to_string())
            .unwrap()
            .tree;
        let positions = SourcePositions::new(&tree);
        let points: Vec<(usize, [usize; 3])> = text
            .char_indices()
            .map(|(byte, _)| byte)
            .chain([text.len()])
            .map(|byte| (byte, positions.point(byte)))
            .collect();
        assert_eq!(
            points,
            [
                (0, [1, 1, 0]),
                (1, [1, 2, 1]),
                (3, [1, 3, 2]),
                (4, [2, 1, 3]),
                (8, [2, 2, 4]),
                (9, [2, 3, 5]),
                (10, [3, 1, 6]),
                (11, [3, 2, 7]),
            ]
        );
        let empty = sqll_syntax::from_node(&Node::Empty, String::new())
            .unwrap()
            .tree;
        assert_eq!(SourcePositions::new(&empty).point(0), [1, 1, 0]);
    }

    /// The facts of each kind are those of `Node::is_code` and of the
    /// record of a leaf of the kind.
    #[test]
    fn the_facts_of_each_kind_are_those_of_the_parser_node() {
        let mut leaves = 0;
        for k in SegmentKind::all() {
            let facts = KindFacts::of(k);
            assert_eq!(facts.raw_class, has(k.data().class_types, "raw"), "{k:?}");
            if k.data().variant != Variant::Raw {
                continue;
            }
            leaves += 1;
            let node = leaf(k, "x");
            assert_eq!(facts.leaf_code, node.is_code(), "{k:?}");
            let value = node.as_record(true, true, false);
            let value_code = !matches!(
                value,
                Some(serde_yaml_ng::Value::Mapping(ref m))
                    if m.values().all(serde_yaml_ng::Value::is_null)
            );
            assert_eq!(facts.value_code, value_code, "{k:?}");
        }
        assert!(leaves > 1000);
    }
}

#[cfg(test)]
mod fixture_tests {
    use std::path::{Path, PathBuf};
    use std::sync::Arc;
    use std::time::Instant;

    use sqll_syntax::parse::steps::parse_node;
    use sqll_syntax::{ParseOptions, TemplatedFile};

    use super::*;
    use crate::parse::steps as parse;
    use crate::parse::timings::Timer;

    fn fixture_files() -> Vec<(String, PathBuf)> {
        let dir = Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../../third_party/sqlfluff/test/fixtures/dialects");
        let mut out = Vec::new();
        for entry in std::fs::read_dir(dir).expect("the sqlfluff submodule") {
            let folder = entry.unwrap().path();
            if !folder.is_dir() {
                continue;
            }
            let name = folder.file_name().unwrap().to_str().unwrap().to_string();
            for file in std::fs::read_dir(&folder).unwrap() {
                let path = file.unwrap().path();
                if path.extension().is_some_and(|e| e == "sql") {
                    out.push((name.clone(), path));
                }
            }
        }
        out.sort();
        out
    }

    /// For each dialect fixture file of the pinned sqlfluff (2306 files),
    /// with each option set: the writer over the tree of `sqll parse` gives
    /// the output and the unparsable flag of the record of the parser tree
    /// (Node::as_record, the output of sqll before C9).
    #[test]
    fn the_writer_gives_the_output_of_the_record_for_each_fixture() {
        let files = fixture_files();
        assert_eq!(files.len(), 2306);
        // The settings of the default config (max_parse_depth 600).
        let config = sqll_config::Config::new(Default::default(), &Default::default()).unwrap();
        let options = sqll_config::ParseSettings::new(&config, &config).unwrap();
        let mut unparsable = 0;
        for (name, path) in &files {
            let dialect = parse::dialect(name).expect("a dialect");
            let text = std::fs::read_to_string(path).unwrap();
            let file = Arc::new(TemplatedFile::from(text.clone()));
            let root = parse_node(file, dialect, &ParseOptions::default()).expect("a tree");
            let mut timer = Timer::new(Instant::now());
            let parsed = parse::parse(text, "f.sql", dialect, &options, &mut timer, true)
                .expect("the parse");
            assert!(parsed.errors.is_empty(), "{}", path.display());
            for code_only in [false, true] {
                for include_meta in [false, true] {
                    let record_options = RecordOptions {
                        code_only,
                        include_meta,
                    };
                    let mut got = Vec::new();
                    let flag = write_record_json(
                        &mut got,
                        "f.sql",
                        parsed.tree.as_ref(),
                        record_options,
                        false,
                    )
                    .unwrap();
                    let (want, want_flag) =
                        oracle::parse_json("f.sql", Some(&root), code_only, include_meta);
                    assert!(got == want, "{}", path.display());
                    assert_eq!(flag, want_flag, "{}", path.display());
                    unparsable += usize::from(flag);
                }
                // With the meta segments, the output of the command has the
                // position keys: that of the position oracle.
                let tree = parsed.tree.as_ref().expect("a tree");
                let record_options = RecordOptions {
                    code_only,
                    include_meta: true,
                };
                let mut got = Vec::new();
                write_parse_json(&mut got, "f.sql", Some(tree), record_options).unwrap();
                let want = position_oracle::parse_json("f.sql", tree, code_only);
                assert!(got == want, "{}: positions", path.display());
            }
        }
        // The fixtures have no unparsable segment (S1: 2306 of 2306
        // no_unparsable), so the flag is checked by the trees of the tests
        // module.
        assert_eq!(unparsable, 0);
    }
}

#[cfg(test)]
mod templated_tests {
    //! The positions of a templated file (S6 T9): the source position of a
    //! segment in a templated slice is the source of the slice. The
    //! expected values are the output of the pinned sqlfluff
    //! (scripts/s6/positions.py).

    use std::ops::Range;
    use std::path::Path;

    use serde_json::Value;
    use sqll_source::{RawFileSlice, Slice, TemplatedFile, TemplatedFileSlice};
    use sqll_syntax::{ParseOptions, Parsed};

    use super::*;
    use crate::parse::steps as parse;

    /// The record of the templated files of sqlfluff.
    const RECORD: &str = "../../results/S6/positions-templated.json";
    const RECORD_KIND: &str = "sqll-s6-positions-templated";
    /// The cases of the S6 case files that run "parse -f json -m" (the
    /// placeholder and the python templater of sqlfluff).
    const CASES: usize = 48;
    /// The invented files with the jinja templater of sqlfluff
    /// (EXTRA_CASES of scripts/s6/positions.py).
    const EXTRA_CASES: usize = 3;

    /// A templated file from the data of sqlfluff: the slices (type,
    /// source code points, templated code points), and the type, the start
    /// (a source code point), the block index, and the tag of each raw
    /// slice.
    fn templated_file(
        source: &str,
        templated: &str,
        slices: &[(String, Range<usize>, Range<usize>)],
        raws: &[(String, usize, usize, Option<String>)],
    ) -> TemplatedFile {
        let chars: Vec<char> = source.chars().collect();
        let sliced = slices
            .iter()
            .map(|(ty, o, t)| {
                TemplatedFileSlice::new(ty.clone(), Slice::from(o.clone()), Slice::from(t.clone()))
            })
            .collect();
        let raw_sliced = raws
            .iter()
            .enumerate()
            .map(|(i, (ty, start, block, tag))| {
                let end = raws.get(i + 1).map_or(chars.len(), |r| r.1);
                let text: String = chars[*start..end].iter().collect();
                RawFileSlice::new(text, ty.clone(), *start, Some(*block), tag.clone())
            })
            .collect();
        TemplatedFile::new(
            source.to_string(),
            "case.sql".to_string(),
            Some(templated.to_string()),
            Some(sliced),
            Some(raw_sliced),
        )
    }

    /// The parse of a templated file, and the output and the exit code of
    /// `sqll parse -f json -m` (with -c if code_only) for it.
    fn output(file: &TemplatedFile, dialect: &str, code_only: bool) -> (Vec<u8>, u8) {
        let dialect = parse::dialect(dialect).expect("a dialect");
        let parsed: Parsed =
            sqll_syntax::parse(file, dialect, &ParseOptions::default()).expect("the parse");
        let options = RecordOptions {
            code_only,
            include_meta: true,
        };
        let mut out = Vec::new();
        let unparsable =
            write_parse_json(&mut out, "case.sql", parsed.tree.as_ref(), options).unwrap();
        // The exit code of the command (parse/mod.rs).
        let failed = unparsable || parsed.errors.iter().any(|e| e.node.is_none());
        (out, u8::from(failed))
    }

    /// A leaf of a record with positions: the type, the text, and the 6
    /// position values.
    type Leaf = (String, String, [u64; 6]);

    /// The position values of a record, in the order of POSITION_KEYS.
    fn position(record: &serde_json::Map<String, Value>) -> [u64; 6] {
        POSITION_KEYS.map(|key| record[key].as_u64().expect("a position"))
    }

    /// The leaves of a record with positions, in order.
    fn leaves(record: &Value, out: &mut Vec<Leaf>) {
        let record = record.as_object().expect("a record");
        let mut segments = record
            .iter()
            .filter(|(key, _)| !POSITION_KEYS.contains(&key.as_str()));
        let (ty, value) = segments.next().expect("a segment");
        assert!(segments.next().is_none(), "one segment in a record");
        match value {
            Value::String(text) => out.push((ty.clone(), text.clone(), position(record))),
            Value::Array(children) => children.iter().for_each(|c| leaves(c, out)),
            Value::Object(_) => leaves(value, out),
            other => panic!("the value {other}"),
        }
    }

    /// The position values of the root record of an output, and its leaves.
    fn leaves_of(output: &[u8]) -> ([u64; 6], Vec<Leaf>) {
        let json: Value = serde_json::from_slice(output).expect("JSON");
        let root = &json[0]["segments"];
        let mut out = Vec::new();
        leaves(root, &mut out);
        (position(root.as_object().expect("a record")), out)
    }

    fn rows(rows: &[(&str, &str, [u64; 6])]) -> Vec<Leaf> {
        rows.iter()
            .map(|(ty, text, at)| (ty.to_string(), text.to_string(), *at))
            .collect()
    }

    /// The node test__templater_param_style[colon_simple_substitution] of
    /// test/core/templaters/placeholder_test.py (sqlfluff 4.4.0, MIT): the
    /// source text, the templated text, and the slices that the placeholder
    /// templater of sqlfluff gives (param_style colon, user_id 42,
    /// start_date '2021-10-01').
    const COLON_SOURCE: &str = "\n            SELECT user_mail, city_id\n            FROM \
        users_data\n            WHERE userid = :user_id AND date > :start_date\n            ";
    const COLON_TEMPLATED: &str = "\n            SELECT user_mail, city_id\n            FROM \
        users_data\n            WHERE userid = 42 AND date > '2021-10-01'\n            ";
    const COLON_SLICES: [(&str, Range<usize>, Range<usize>); 5] = [
        ("literal", 0..94, 0..94),
        ("templated", 94..102, 94..96),
        ("literal", 102..114, 96..108),
        ("templated", 114..125, 108..120),
        ("literal", 125..138, 120..133),
    ];

    /// The leaves of "sqlfluff parse -f json -m" for that node: the type,
    /// the text, and the 6 position values. The leaf `42` has the source
    /// range of `:user_id` (94 to 102), and the leaf `'2021-10-01'` that of
    /// `:start_date` (114 to 125).
    const COLON_LEAVES: [(&str, &str, [u64; 6]); 39] = [
        ("newline", "\n", [1, 1, 0, 2, 1, 1]),
        ("whitespace", "            ", [2, 1, 1, 2, 13, 13]),
        ("keyword", "SELECT", [2, 13, 13, 2, 19, 19]),
        ("indent", "", [2, 19, 19, 2, 19, 19]),
        ("whitespace", " ", [2, 19, 19, 2, 20, 20]),
        ("naked_identifier", "user_mail", [2, 20, 20, 2, 29, 29]),
        ("comma", ",", [2, 29, 29, 2, 30, 30]),
        ("whitespace", " ", [2, 30, 30, 2, 31, 31]),
        ("naked_identifier", "city_id", [2, 31, 31, 2, 38, 38]),
        ("dedent", "", [2, 38, 38, 2, 38, 38]),
        ("newline", "\n", [2, 38, 38, 3, 1, 39]),
        ("whitespace", "            ", [3, 1, 39, 3, 13, 51]),
        ("keyword", "FROM", [3, 13, 51, 3, 17, 55]),
        ("whitespace", " ", [3, 17, 55, 3, 18, 56]),
        ("indent", "", [3, 18, 56, 3, 18, 56]),
        ("naked_identifier", "users_data", [3, 18, 56, 3, 28, 66]),
        ("dedent", "", [3, 28, 66, 3, 28, 66]),
        ("newline", "\n", [3, 28, 66, 4, 1, 67]),
        ("whitespace", "            ", [4, 1, 67, 4, 13, 79]),
        ("keyword", "WHERE", [4, 13, 79, 4, 18, 84]),
        ("indent", "", [4, 18, 84, 4, 18, 84]),
        ("whitespace", " ", [4, 18, 84, 4, 19, 85]),
        ("naked_identifier", "userid", [4, 19, 85, 4, 25, 91]),
        ("whitespace", " ", [4, 25, 91, 4, 26, 92]),
        ("raw_comparison_operator", "=", [4, 26, 92, 4, 27, 93]),
        ("whitespace", " ", [4, 27, 93, 4, 28, 94]),
        ("numeric_literal", "42", [4, 28, 94, 4, 36, 102]),
        ("whitespace", " ", [4, 36, 102, 4, 37, 103]),
        ("binary_operator", "AND", [4, 37, 103, 4, 40, 106]),
        ("whitespace", " ", [4, 40, 106, 4, 41, 107]),
        ("naked_identifier", "date", [4, 41, 107, 4, 45, 111]),
        ("whitespace", " ", [4, 45, 111, 4, 46, 112]),
        ("raw_comparison_operator", ">", [4, 46, 112, 4, 47, 113]),
        ("whitespace", " ", [4, 47, 113, 4, 48, 114]),
        ("quoted_literal", "'2021-10-01'", [4, 48, 114, 4, 59, 125]),
        ("dedent", "", [4, 59, 125, 4, 59, 125]),
        ("newline", "\n", [4, 59, 125, 5, 1, 126]),
        ("whitespace", "            ", [5, 1, 126, 5, 13, 138]),
        ("end_of_file", "", [5, 13, 138, 5, 13, 138]),
    ];

    #[test]
    fn a_leaf_of_a_templated_slice_has_the_source_range_of_the_slice() {
        let slices: Vec<(String, Range<usize>, Range<usize>)> = COLON_SLICES
            .iter()
            .map(|(ty, o, t)| (ty.to_string(), o.clone(), t.clone()))
            .collect();
        let raws: Vec<(String, usize, usize, Option<String>)> = COLON_SLICES
            .iter()
            .map(|(ty, o, _)| (ty.to_string(), o.start, 0, None))
            .collect();
        let file = templated_file(COLON_SOURCE, COLON_TEMPLATED, &slices, &raws);
        let (out, exit_code) = output(&file, "ansi", false);
        assert_eq!(exit_code, 0);
        let (root, got) = leaves_of(&out);
        assert_eq!(root, [1, 1, 0, 5, 13, 138]);
        assert_eq!(got, rows(&COLON_LEAVES));
        let literal = got.iter().find(|l| l.1 == "'2021-10-01'").unwrap();
        assert_eq!(literal.2[2..=5], [114, 4, 59, 125]);
    }

    /// "sqlfluff parse -f json -c -m --templater raw --dialect ansi" (4.4.0)
    /// for this text: the positions count code points, also after a
    /// character of 2 or 4 bytes ("é", "😀", "ü").
    #[test]
    fn the_positions_count_code_points() {
        let text = "SELECT '\u{e9}\u{1f600}' AS a,\n  b -- \u{fc}\nFROM t\n";
        let file = TemplatedFile::from(text.to_string());
        let (out, exit_code) = output(&file, "ansi", true);
        assert_eq!(exit_code, 0);
        let (root, got) = leaves_of(&out);
        assert_eq!(root, [1, 1, 0, 4, 1, 34]);
        assert_eq!(
            got,
            rows(&[
                ("keyword", "SELECT", [1, 1, 0, 1, 7, 6]),
                ("quoted_literal", "'\u{e9}\u{1f600}'", [1, 8, 7, 1, 12, 11]),
                ("keyword", "AS", [1, 13, 12, 1, 15, 14]),
                ("naked_identifier", "a", [1, 16, 15, 1, 17, 16]),
                ("comma", ",", [1, 17, 16, 1, 18, 17]),
                ("naked_identifier", "b", [2, 3, 20, 2, 4, 21]),
                ("keyword", "FROM", [3, 1, 27, 3, 5, 31]),
                ("naked_identifier", "t", [3, 6, 32, 3, 7, 33]),
            ])
        );
    }

    fn range(value: &Value, start: usize) -> Range<usize> {
        let at = |i: usize| value[i].as_u64().expect("an offset") as usize;
        at(start)..at(start + 1)
    }

    /// For the templated file of each case of the record (the 48 cases of
    /// the S6 case files that run "parse -f json -m", with the placeholder
    /// and the python templater of sqlfluff, and 3 invented files with the
    /// jinja templater of sqlfluff): sqll gives the stdout and the exit
    /// code of "sqlfluff parse -f json -m" and of "sqlfluff parse -f json
    /// -c -m", byte for byte. sqll runs no templater here: it parses the
    /// templated file that sqlfluff gives.
    #[test]
    fn each_templated_file_gives_the_output_of_sqlfluff() {
        let path = Path::new(env!("CARGO_MANIFEST_DIR")).join(RECORD);
        let record: Value =
            serde_json::from_str(&std::fs::read_to_string(path).expect("the record")).unwrap();
        assert_eq!(record["kind"], RECORD_KIND);
        let cases = record["cases"].as_array().expect("the cases");
        assert_eq!(cases.len(), CASES + EXTRA_CASES);
        let text = |value: &Value| value.as_str().expect("a text").to_string();
        let (mut templated, mut unparsable, mut placeholders) = (0, 0, 0);
        for case in cases {
            let node = text(&case["node"]);
            let slices: Vec<(String, Range<usize>, Range<usize>)> = case["sliced_file"]
                .as_array()
                .unwrap()
                .iter()
                .map(|s| (text(&s[0]), range(s, 1), range(s, 3)))
                .collect();
            let raws: Vec<(String, usize, usize, Option<String>)> = case["raw_sliced"]
                .as_array()
                .unwrap()
                .iter()
                .map(|r| {
                    let number = |i: usize| r[i].as_u64().expect("a number") as usize;
                    (
                        text(&r[0]),
                        number(1),
                        number(2),
                        r[3].as_str().map(str::to_string),
                    )
                })
                .collect();
            let file = templated_file(
                &text(&case["source_str"]),
                &text(&case["templated_str"]),
                &slices,
                &raws,
            );
            templated += usize::from(slices.iter().any(|s| s.0 == "templated"));
            let dialect = text(&case["dialect"]);
            for (run, code_only) in [("meta", false), ("code_only_meta", true)] {
                let want = &case["runs"][run];
                let (got, exit_code) = output(&file, &dialect, code_only);
                let got = String::from_utf8(got).unwrap();
                assert_eq!(got, text(&want["stdout"]), "{node} ({run})");
                assert_eq!(u64::from(exit_code), want["exit_code"], "{node} ({run})");
                unparsable += usize::from(exit_code == 1 && !code_only);
                // A placeholder segment has its source text.
                placeholders += usize::from(got.contains("\"placeholder\": \"{"));
            }
        }
        // 46 of the files have a templated slice, 4 have an unparsable
        // section, and 2 have placeholder segments (a block tag or a
        // comment of Jinja).
        assert_eq!((templated, unparsable, placeholders), (46, 4, 2));
    }
}
