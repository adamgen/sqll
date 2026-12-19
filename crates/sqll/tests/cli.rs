// Parts of this file are a port of sqlfluff 4.4.0 code: process_struct of
// test/conftest.py (the check tuple of a parse tree, and the text of a
// scalar).
// Source: https://github.com/sqlfluff/sqlfluff, tag 4.4.0,
// commit 0348222a3bcdb0226563f7349c5a39beb0641955.
// Copyright (c) 2018-2026 Alan Cruickshank. MIT License: see
// crates/LICENSE-sqlfluffrs.md. See THIRD_PARTY.md.

//! Tests of the sqll command line: the parse record of fixture files, the
//! exit codes, and (S3b C13) the commands lint, fix, rules, and dialects
//! with each output format, against the sqlfluff 4.4.0 runs of
//! results/S3b/C13-cli.json (scripts/s3b/cli_oracle.py).
//!
//! The fixture files are the sqlfluff 4.4.0 dialect fixtures of the
//! submodule (third_party/sqlfluff), read in place.

use std::path::{Path, PathBuf};
use std::process::{Command, Output, Stdio};

use serde_yaml_ng::Value;

const SQLL: &str = env!("CARGO_BIN_EXE_sqll");

fn dialects_dir() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../../third_party/sqlfluff/test/fixtures/dialects")
}

fn sqll(args: &[&str]) -> Output {
    Command::new(SQLL).args(args).output().expect("run sqll")
}

fn sqll_stdin(args: &[&str], input: &str) -> Output {
    use std::io::Write;
    let mut child = Command::new(SQLL)
        .args(args)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("run sqll");
    child
        .stdin
        .take()
        .unwrap()
        .write_all(input.as_bytes())
        .unwrap();
    child.wait_with_output().expect("wait for sqll")
}

fn code(out: &Output) -> i32 {
    out.status.code().expect("an exit code")
}

fn stderr(out: &Output) -> String {
    String::from_utf8_lossy(&out.stderr).into_owned()
}

/// The check tuple of sqlfluff test/conftest.py (process_struct): a mapping
/// is a list of (key, value) pairs, a list of 1-key mappings is the list of
/// their pairs, a scalar is its text.
#[derive(Debug, PartialEq)]
enum Struct {
    Null,
    Text(String),
    Pairs(Vec<(String, Struct)>),
}

fn scalar(value: &Value) -> String {
    match value {
        Value::String(s) => s.clone(),
        Value::Number(n) => n.to_string(),
        Value::Bool(b) => if *b { "True" } else { "False" }.to_string(),
        other => panic!("not a scalar: {other:?}"),
    }
}

fn process_struct(value: &Value) -> Struct {
    match value {
        Value::Null => Struct::Null,
        Value::Mapping(map) => Struct::Pairs(
            map.iter()
                .map(|(k, v)| (scalar(k), process_struct(v)))
                .collect(),
        ),
        Value::Sequence(items) => Struct::Pairs(
            items
                .iter()
                .map(|item| match process_struct(item) {
                    Struct::Pairs(mut pairs) if pairs.len() == 1 => pairs.remove(0),
                    other => panic!("not a 1-key mapping: {other:?}"),
                })
                .collect(),
        ),
        other => Struct::Text(scalar(other)),
    }
}

/// The root (name, children) of the fixture YAML, without its _hash.
fn fixture_tree(yml: &Path) -> (String, Struct) {
    let text = std::fs::read_to_string(yml).expect("read the fixture YAML");
    let mut value: Value = serde_yaml_ng::from_str(&text).expect("YAML");
    value.as_mapping_mut().unwrap().remove("_hash");
    root(process_struct(&value))
}

fn root(s: Struct) -> (String, Struct) {
    match s {
        Struct::Pairs(mut pairs) if !pairs.is_empty() => pairs.remove(0),
        other => panic!("no root segment: {other:?}"),
    }
}

/// The "segments" value of the parse output. JSON is YAML, and the YAML
/// mapping keeps the key order.
fn segments(out: &Output) -> Value {
    let text = String::from_utf8(out.stdout.clone()).expect("UTF-8 output");
    let value: Value = serde_yaml_ng::from_str(&text).expect("JSON output");
    let records = value.as_sequence().expect("a list of records");
    assert_eq!(records.len(), 1);
    records[0]["segments"].clone()
}

/// The raw text of each leaf of a full record, in order.
fn raws(value: &Value, out: &mut String) {
    match value {
        Value::Mapping(map) => {
            for (_, v) in map {
                match v {
                    Value::String(s) => out.push_str(s),
                    other => raws(other, out),
                }
            }
        }
        Value::Sequence(items) => items.iter().for_each(|i| raws(i, out)),
        _ => {}
    }
}

/// Dialect fixtures, with the max_parse_depth of the sqlfluff test
/// (DEEP_PARSE_DEPTH_OVERRIDES in test/conftest.py).
const FIXTURES: &[(&str, &str, Option<&str>)] = &[
    ("ansi", "expression_recursion", Some("2000")),
    ("postgres", "create_table", None),
    ("tsql", "create_table", None),
];

#[test]
fn the_code_only_record_of_3_fixture_files_is_the_fixture_tree() {
    for (dialect, stem, depth) in FIXTURES {
        let sql = dialects_dir().join(dialect).join(format!("{stem}.sql"));
        let mut args = vec!["parse", "-f", "json", "--dialect", dialect, "-c"];
        if let Some(depth) = depth {
            args.extend(["--max-parse-depth", depth]);
        }
        args.push(sql.to_str().unwrap());
        let out = sqll(&args);
        assert_eq!(code(&out), 0, "{stem}: {}", stderr(&out));
        let want = fixture_tree(&sql.with_extension("yml"));
        let got = root(process_struct(&segments(&out)));
        assert_eq!(got.0, "file");
        assert_eq!(got, want, "{dialect}/{stem}");
    }
}

#[test]
fn the_full_record_has_each_byte_of_the_file() {
    for (dialect, stem, depth) in FIXTURES {
        let sql = dialects_dir().join(dialect).join(format!("{stem}.sql"));
        let mut args = vec!["parse", "--dialect", dialect];
        if let Some(depth) = depth {
            args.extend(["--max-parse-depth", depth]);
        }
        args.push(sql.to_str().unwrap());
        let out = sqll(&args);
        assert_eq!(code(&out), 0, "{stem}: {}", stderr(&out));
        let mut text = String::new();
        raws(&segments(&out), &mut text);
        assert_eq!(
            text,
            std::fs::read_to_string(&sql).unwrap(),
            "{dialect}/{stem}"
        );
    }
}

#[test]
fn the_output_is_that_of_python_json_dumps() {
    let out = sqll_stdin(
        &["parse", "--dialect", "ansi", "-c", "-"],
        "select '\u{e9}'\n",
    );
    assert_eq!(code(&out), 0, "{}", stderr(&out));
    let want = concat!(
        r#"[{"filepath": "stdin", "segments": {"file": {"statement": "#,
        r#"{"select_statement": {"select_clause": {"keyword": "select", "#,
        r#""select_clause_element": {"quoted_literal": "'\u00e9'"}}}}}}}]"#,
        "\n"
    );
    assert_eq!(String::from_utf8(out.stdout).unwrap(), want);
}

/// The 6 position keys of a record of "sqlfluff parse -m", as JSON text:
/// the line, the line position, and the file position of the start, then
/// of the end.
fn at(v: [u32; 6]) -> String {
    format!(
        "\"start_line_no\": {}, \"start_line_pos\": {}, \"start_file_pos\": {}, \
         \"end_line_no\": {}, \"end_line_pos\": {}, \"end_file_pos\": {}, ",
        v[0], v[1], v[2], v[3], v[4], v[5]
    )
}

/// With -m, each record has the 6 source position keys of "sqlfluff parse
/// -m", and a segment with 2 or more children has a list of records (S6
/// T9). The expected text is the output of "sqlfluff parse -f json -c -m
/// --templater raw --dialect ansi -" (4.4.0) for the same stdin. Each
/// position counts code points: "é" has 2 bytes in UTF-8 and "😀" has 4,
/// and the literal `'é😀'` is from the file position 7 to 11.
#[test]
fn the_meta_option_gives_the_source_positions_of_sqlfluff() {
    let sql = "select '\u{e9}\u{1f600}', b\n";
    let args = ["parse", "--dialect", "ansi", "--templater", "raw", "-c"];
    let out = sqll_stdin(&[&args[..], &["-m", "-"]].concat(), sql);
    assert_eq!(code(&out), 0, "{}", stderr(&out));
    let line = [1, 1, 0, 1, 15, 14];
    let b = [1, 14, 13, 1, 15, 14];
    let want = [
        r#"[{"filepath": "stdin", "segments": {"#.to_string(),
        at([1, 1, 0, 2, 1, 15]) + r#""file": {"#,
        at(line) + r#""statement": {"#,
        at(line) + r#""select_statement": {"#,
        at(line) + r#""select_clause": [{"#,
        at([1, 1, 0, 1, 7, 6]) + r#""keyword": "select"}, {"#,
        at([1, 8, 7, 1, 12, 11]) + r#""select_clause_element": {"#,
        at([1, 8, 7, 1, 12, 11]) + r#""quoted_literal": "'\u00e9\ud83d\ude00'"}}, {"#,
        at([1, 12, 11, 1, 13, 12]) + r#""comma": ","}, {"#,
        at(b) + r#""select_clause_element": {"#,
        at(b) + r#""column_reference": {"#,
        at(b) + r#""naked_identifier": "b"}}}]}}}}}]"#,
        "\n".to_string(),
    ]
    .concat();
    assert_eq!(String::from_utf8(out.stdout).unwrap(), want);
    // With no -m, a record has no position key.
    let out = sqll_stdin(&[&args[..], &["-"]].concat(), sql);
    assert_eq!(code(&out), 0, "{}", stderr(&out));
    let text = String::from_utf8(out.stdout).unwrap();
    assert!(text.contains("quoted_literal"), "{text}");
    assert!(
        !text.contains("_pos") && !text.contains("_line_no"),
        "{text}"
    );
}

#[test]
fn exit_code_0_for_a_tree_with_no_error() {
    let out = sqll_stdin(&["parse", "--dialect", "ansi", "-"], "select a from b;\n");
    assert_eq!(code(&out), 0);
    assert!(out.stderr.is_empty());
}

#[test]
fn exit_code_1_for_an_unparsable_segment() {
    let out = sqll_stdin(
        &["parse", "--dialect", "ansi", "-"],
        "select 1 from t where ~~~ x\n",
    );
    assert_eq!(code(&out), 1);
    let mut found = false;
    fn find(v: &Value, found: &mut bool) {
        match v {
            Value::Mapping(m) => m.iter().for_each(|(k, v)| {
                *found |= k.as_str() == Some("unparsable");
                find(v, found)
            }),
            Value::Sequence(s) => s.iter().for_each(|v| find(v, found)),
            _ => {}
        }
    }
    find(&segments(&out), &mut found);
    assert!(found);
}

#[test]
fn exit_code_1_for_a_lex_error() {
    let out = sqll_stdin(&["parse", "--dialect", "ansi", "-"], "select 'abc\n");
    assert_eq!(code(&out), 1);
    assert!(stderr(&out).starts_with("LXR L1 P8: "), "{}", stderr(&out));
    assert!(!segments(&out).is_null());
}

#[test]
fn exit_code_1_and_no_tree_for_a_parse_error() {
    let out = sqll_stdin(
        &["parse", "--dialect", "ansi", "--max-parse-depth", "5", "-"],
        "select (((1)))\n",
    );
    assert_eq!(code(&out), 1);
    assert!(stderr(&out).contains("PRS: Maximum parse depth exceeded"));
    assert!(segments(&out).is_null());
}

#[test]
fn exit_code_2_for_a_usage_or_input_error() {
    let file = dialects_dir().join("ansi/select_simple_a.sql");
    let file = file.to_str().unwrap();
    let cases: &[(&[&str], &str)] = &[
        // The dialect folders of the fixtures have a .sqlfluff file with
        // the dialect (S3b C11: sqll reads it).
        (
            &["parse", "--ignore-local-config", file],
            "No dialect was specified",
        ),
        (
            &["parse", "--dialect", "nope", file],
            "Error loading dialect 'nope'",
        ),
        (&["parse", "--dialect", "ansi"], "Missing argument 'PATH'"),
        (
            &["parse", "--dialect", "ansi", "/no/such/file.sql"],
            "cannot read",
        ),
        (
            &["parse", "--dialect", "ansi", "--bad", file],
            "No such option: --bad",
        ),
        (
            &["parse", "--dialect", "ansi", file, file],
            "unexpected extra argument",
        ),
        (
            &["parse", "--dialect", "ansi", "--max-parse-depth", "x", file],
            "not a valid integer",
        ),
        (&["parse", "--dialect"], "requires an argument"),
        (
            &["parse", "--dialect", "ansi", "-f", "yaml", file],
            "unsupported: format yaml",
        ),
        (&["nope"], "No such command 'nope'"),
        (&["version", "--bad"], "Usage: sqll version"),
    ];
    for (args, message) in cases {
        let out = sqll(args);
        assert_eq!(code(&out), 2, "{args:?}");
        assert!(out.stdout.is_empty(), "{args:?}");
        assert!(stderr(&out).contains(message), "{args:?}: {}", stderr(&out));
    }
    let out = sqll(&["parse", "--dialect=ansi", "--max-parse-depth=0", file]);
    assert_eq!(code(&out), 0, "{}", stderr(&out));
    // The dialect of the .sqlfluff file of the fixture folder.
    let out = sqll(&["parse", file]);
    assert_eq!(code(&out), 0, "{}", stderr(&out));
}

#[test]
fn short_options_can_be_in_a_group() {
    let file = dialects_dir().join("ansi/select_simple_a.sql");
    let file = file.to_str().unwrap();
    let apart = sqll(&["parse", "--dialect", "ansi", "-c", "-m", "-f", "json", file]);
    assert_eq!(code(&apart), 0, "{}", stderr(&apart));
    for group in [&["-cm"][..], &["-mc"], &["-cmfjson"], &["-cmf", "json"]] {
        let mut args = vec!["parse", "--dialect", "ansi"];
        args.extend(group);
        args.push(file);
        let out = sqll(&args);
        assert_eq!(code(&out), 0, "{group:?}: {}", stderr(&out));
        assert_eq!(out.stdout, apart.stdout, "{group:?}");
    }
    let cases: &[(&[&str], &str)] = &[
        (&["-cx"], "No such option: -x"),
        (&["-cf"], "Option '-f' requires an argument"),
        (&["-cfyaml"], "unsupported: format yaml"),
    ];
    for (group, message) in cases {
        let mut args = vec!["parse", "--dialect", "ansi", file];
        args.extend(*group);
        let out = sqll(&args);
        assert_eq!(code(&out), 2, "{group:?}");
        assert!(
            stderr(&out).contains(message),
            "{group:?}: {}",
            stderr(&out)
        );
    }
}

/// As click: all arguments are read first, so an unknown option or a missing
/// value is an error also with "-h". Then the help has priority over each
/// check of a value.
#[test]
fn the_help_comes_after_all_arguments_are_read() {
    let file = dialects_dir().join("ansi/select_simple_a.sql");
    let file = file.to_str().unwrap();
    let errors: &[(&[&str], &str)] = &[
        (&["-hx"], "No such option: -x"),
        (&["-h", "--bad"], "No such option: --bad"),
        (&["--bad", "-h"], "No such option: --bad"),
        (
            &["-h", "--dialect"],
            "Option '--dialect' requires an argument",
        ),
        (&["-hf"], "Option '-f' requires an argument"),
        (&["-fh"], "unsupported: format h"),
    ];
    for (group, message) in errors {
        let mut args = vec!["parse", "--dialect", "ansi"];
        args.extend(*group);
        let out = sqll(&args);
        assert_eq!(code(&out), 2, "{group:?}");
        assert!(out.stdout.is_empty(), "{group:?}");
        assert!(
            stderr(&out).contains(message),
            "{group:?}: {}",
            stderr(&out)
        );
    }
    let helps: &[&[&str]] = &[
        &["-h"],
        &["-ch"],
        &["--help", "-f", "yaml"],
        &["-f", "yaml", "--help"],
        &["--max-parse-depth", "x", "-h"],
        &["--help", file, file],
    ];
    for group in helps {
        let mut args = vec!["parse", "--dialect", "ansi"];
        args.extend(*group);
        let out = sqll(&args);
        assert_eq!(code(&out), 0, "{group:?}: {}", stderr(&out));
        let text = String::from_utf8(out.stdout).unwrap();
        assert!(text.starts_with("Usage: sqll parse"), "{group:?}: {text}");
    }
}

#[test]
fn a_flag_does_not_take_a_value() {
    let file = dialects_dir().join("ansi/select_simple_a.sql");
    let file = file.to_str().unwrap();
    for flag in ["--code-only", "--include-meta", "--help"] {
        let option = format!("{flag}=1");
        let out = sqll(&["parse", "--dialect", "ansi", &option, file]);
        assert_eq!(code(&out), 2, "{flag}");
        assert!(out.stdout.is_empty(), "{flag}");
        assert!(
            stderr(&out).contains(&format!("Option '{flag}' does not take a value.")),
            "{flag}: {}",
            stderr(&out)
        );
    }
}

/// Each line of the options of a help text has the indent of click.
#[test]
fn each_option_line_of_the_help_has_an_indent() {
    for command in ["parse", "lint", "fix", "rules", "dialects"] {
        let out = sqll(&[command, "--help"]);
        assert_eq!(code(&out), 0, "{command}: {}", stderr(&out));
        let text = String::from_utf8(out.stdout).unwrap();
        let (_, options) = text.split_once("\nOptions:\n").expect(command);
        let lines: Vec<&str> = options.lines().collect();
        assert!(lines.len() > 3, "{command}: {text}");
        for line in lines {
            assert!(line.starts_with("  "), "{command}: {line:?}");
        }
        assert!(options.contains("  -h, --help "), "{command}: {text}");
    }
}

fn filepath(out: &Output) -> String {
    let text = String::from_utf8(out.stdout.clone()).expect("UTF-8 output");
    let value: Value = serde_yaml_ng::from_str(&text).expect("JSON output");
    value[0]["filepath"]
        .as_str()
        .expect("a filepath")
        .to_string()
}

/// A new empty folder for the files of one test.
fn scratch(name: &str) -> PathBuf {
    let dir = Path::new(env!("CARGO_TARGET_TMPDIR")).join(name);
    let _ = std::fs::remove_dir_all(&dir);
    std::fs::create_dir_all(dir.join("sub")).unwrap();
    dir
}

#[test]
fn the_filepath_is_the_normalized_path_as_sqlfluff_gives_it() {
    let dir = scratch("filepath");
    std::fs::write(dir.join("d.sql"), "select 1\n").unwrap();
    let cases = [
        ("d.sql", "d.sql"),
        ("./d.sql", "d.sql"),
        (".//d.sql", "d.sql"),
        ("sub/../d.sql", "d.sql"),
        ("sub/./../d.sql", "d.sql"),
    ];
    for (path, want) in cases {
        let out = Command::new(SQLL)
            .args(["parse", "--dialect", "ansi", path])
            .current_dir(&dir)
            .output()
            .unwrap();
        assert_eq!(code(&out), 0, "{path}: {}", stderr(&out));
        assert_eq!(filepath(&out), want, "{path}");
    }
    let absolute = format!("{}/sub/../d.sql", dir.display());
    let out = sqll(&["parse", "--dialect", "ansi", &absolute]);
    assert_eq!(filepath(&out), format!("{}/d.sql", dir.display()));
}

#[test]
fn a_file_with_no_sql_extension_gives_an_empty_list() {
    let dir = scratch("extension");
    // Not UTF-8: sqll must not read the file.
    std::fs::write(dir.join("d.txt"), b"\xff\xfe").unwrap();
    std::fs::write(dir.join("d.DDL"), "select 1\n").unwrap();
    std::fs::write(dir.join("d.pkb"), "select 1\n").unwrap();
    let out = sqll(&[
        "parse",
        "--dialect",
        "ansi",
        dir.join("d.txt").to_str().unwrap(),
    ]);
    assert_eq!(code(&out), 0, "{}", stderr(&out));
    assert_eq!(out.stdout, b"[]\n");
    let out = sqll(&[
        "parse",
        "--dialect",
        "ansi",
        dir.join("d.DDL").to_str().unwrap(),
    ]);
    assert_eq!(code(&out), 0, "{}", stderr(&out));
    assert!(filepath(&out).ends_with("/d.DDL"));
    let out = sqll(&[
        "parse",
        "--dialect",
        "ansi",
        dir.join("d.pkb").to_str().unwrap(),
    ]);
    assert_eq!(code(&out), 0, "{}", stderr(&out));
    assert!(filepath(&out).ends_with("/d.pkb"));
    let out = sqll(&[
        "parse",
        "--dialect",
        "ansi",
        dir.join("sub").to_str().unwrap(),
    ]);
    assert_eq!(code(&out), 2);
    assert!(
        stderr(&out).contains("unsupported: folder"),
        "{}",
        stderr(&out)
    );
}

#[test]
fn the_version_is_the_crate_version_and_the_table_manifest_hash() {
    let out = sqll(&["--version"]);
    assert_eq!(code(&out), 0);
    let text = String::from_utf8(out.stdout).unwrap();
    let version = text
        .trim()
        .strip_prefix("sqll, version ")
        .expect("the prefix");
    let (crate_version, tables) = version.split_once("+tables.").expect("+tables.");
    assert_eq!(crate_version, env!("CARGO_PKG_VERSION"));
    assert_eq!(tables.len(), 64);
    let out = sqll(&["version"]);
    assert_eq!(String::from_utf8(out.stdout).unwrap().trim(), version);

    let out = sqll(&["version", "--build"]);
    assert_eq!(code(&out), 0);
    let record: Value = serde_yaml_ng::from_slice(&out.stdout).expect("JSON");
    assert_eq!(record["version"].as_str(), Some(version));
    assert_eq!(record["tables_sha256"].as_str(), Some(tables));
    assert_eq!(record["source_sha256"].as_str().map(str::len), Some(64));
    assert!(record["source_files"].as_u64().unwrap() > 0);
}

#[test]
fn an_argument_that_is_not_utf8_gives_exit_code_2() {
    use std::ffi::OsStr;
    use std::os::unix::ffi::OsStrExt;
    let file = OsStr::from_bytes(b"\xff.sql");
    let dialect = OsStr::from_bytes(b"\xff");
    let cases: [Vec<&OsStr>; 3] = [
        vec![
            "parse".as_ref(),
            "--dialect".as_ref(),
            "ansi".as_ref(),
            file,
        ],
        vec!["parse".as_ref(), "--dialect".as_ref(), dialect, file],
        vec![file],
    ];
    for args in cases {
        let out = Command::new(SQLL).args(&args).output().expect("run sqll");
        assert_eq!(code(&out), 2, "{args:?}");
        assert!(out.stdout.is_empty(), "{args:?}");
        assert!(
            stderr(&out).starts_with("Error: unsupported: non-UTF-8 argument \""),
            "{args:?}: {}",
            stderr(&out)
        );
    }
}

/// The JSON readers of the tests stop at 128 levels, so a deep tree is
/// checked by its start.
fn stdout_starts(out: &Output, prefix: &str) -> bool {
    out.stdout.starts_with(prefix.as_bytes())
}

/// "select" and n nested function calls around 1: "select f(f(1))".
fn nested_calls(n: usize) -> String {
    format!("select {}1{}\n", "f(".repeat(n), ")".repeat(n))
}

/// 474 nested calls need a parse depth of 9986: the deepest nesting that
/// the parse depth limit (10000) lets through. Of the nested forms that were
/// measured (brackets, subqueries, function calls, CASE, bracketed
/// additions, arrays, bracketed joins), it needs the most stack. The parse
/// must give a tree or a parse error, not a stack overflow, for each
/// --max-parse-depth value.
#[test]
fn the_parse_depth_has_a_limit_that_the_stack_can_hold() {
    let deepest = nested_calls(474);
    for depth in ["0", "10000", "100000"] {
        let out = sqll_stdin(
            &[
                "parse",
                "--dialect",
                "ansi",
                "--max-parse-depth",
                depth,
                "-",
            ],
            &deepest,
        );
        assert_eq!(code(&out), 0, "{depth}: {}", stderr(&out));
        assert!(stdout_starts(
            &out,
            r#"[{"filepath": "stdin", "segments": {"file": "#
        ));
    }
    let deeper = nested_calls(475);
    for depth in ["0", "100000"] {
        let out = sqll_stdin(
            &[
                "parse",
                "--dialect",
                "ansi",
                "--max-parse-depth",
                depth,
                "-",
            ],
            &deeper,
        );
        assert_eq!(code(&out), 1, "{depth}: {}", stderr(&out));
        assert!(
            stderr(&out).starts_with("PRS: Maximum parse depth exceeded (limit 10000)."),
            "{depth}: {}",
            stderr(&out)
        );
        assert_eq!(
            out.stdout,
            b"[{\"filepath\": \"stdin\", \"segments\": null}]\n"
        );
    }
    let out = sqll_stdin(
        &[
            "parse",
            "--dialect",
            "ansi",
            "--max-parse-depth",
            "9985",
            "-",
        ],
        &deepest,
    );
    assert_eq!(code(&out), 1, "{}", stderr(&out));
    assert!(stderr(&out).contains("(limit 9985)"), "{}", stderr(&out));
}

/// "select" and n nested brackets around 1.
fn nested_brackets(n: usize) -> String {
    format!("select {}1{}\n", "(".repeat(n), ")".repeat(n))
}

/// sqll counts the parse depth in frames of the Rust parser. sqlfluff 4.4.0
/// (Python parser) stops first at 35 brackets with the depth 600, sqll at 40
/// (harness/sqll.md).
#[test]
fn the_parse_depth_is_that_of_the_rust_parser() {
    let args = [
        "parse",
        "--dialect",
        "ansi",
        "--max-parse-depth",
        "600",
        "-",
    ];
    let out = sqll_stdin(&args, &nested_brackets(39));
    assert_eq!(code(&out), 0, "{}", stderr(&out));
    assert!(stdout_starts(
        &out,
        r#"[{"filepath": "stdin", "segments": {"file": "#
    ));
    let out = sqll_stdin(&args, &nested_brackets(40));
    assert_eq!(code(&out), 1, "{}", stderr(&out));
    assert!(
        stderr(&out).starts_with("PRS: Maximum parse depth exceeded (limit 600)."),
        "{}",
        stderr(&out)
    );
    assert_eq!(
        out.stdout,
        b"[{\"filepath\": \"stdin\", \"segments\": null}]\n"
    );
}

/// "select 1 from" and n nested bracketed joins: "(t join (t join u on true)
/// on true)". The parser matches each level in a probe sub-parse.
fn nested_joins(n: usize) -> String {
    format!(
        "select 1 from {}u{}\n",
        "(t join ".repeat(n),
        " on true)".repeat(n)
    )
}

fn assert_depth_limit(out: &Output, limit: &str) {
    assert_eq!(code(out), 1, "{}", stderr(out));
    assert!(
        stderr(out).starts_with(&format!(
            "PRS: Maximum parse depth exceeded (limit {limit})."
        )),
        "{}",
        stderr(out)
    );
    assert_eq!(
        out.stdout,
        b"[{\"filepath\": \"stdin\", \"segments\": null}]\n"
    );
}

/// A probe sub-parse starts at the parse depth of its caller. sqlfluff
/// 4.4.0 (Python parser) stops first at 37 joins with the depth 600, sqll at
/// 47 (harness/sqll.md).
#[test]
fn the_parse_depth_counts_the_frames_of_probes() {
    let args = ["parse", "--dialect", "ansi", "-"];
    let out = sqll_stdin(&args, &nested_joins(46));
    assert_eq!(code(&out), 0, "{}", stderr(&out));
    assert!(stdout_starts(
        &out,
        r#"[{"filepath": "stdin", "segments": {"file": "#
    ));
    assert_depth_limit(&sqll_stdin(&args, &nested_joins(47)), "600");
}

/// 36000 nested joins (612 KB) overflowed the stack of a release build when
/// the depth of each probe started at 0. Now they stop at the depth limit.
#[test]
fn deep_nesting_through_probes_stops_at_the_depth_limit() {
    let sql = nested_joins(36000);
    let out = sqll_stdin(&["parse", "--dialect", "ansi", "-"], &sql);
    assert_depth_limit(&out, "600");
    let out = sqll_stdin(
        &["parse", "--dialect", "ansi", "--max-parse-depth", "0", "-"],
        &sql,
    );
    assert_depth_limit(&out, "10000");
    let out = sqll_stdin(
        &["parse", "--dialect", "ansi", "--max-parse-depth", "0", "-"],
        &nested_joins(829),
    );
    assert_eq!(code(&out), 0, "{}", stderr(&out));
    assert!(stdout_starts(
        &out,
        r#"[{"filepath": "stdin", "segments": {"file": "#
    ));
    let out = sqll_stdin(
        &["parse", "--dialect", "ansi", "--max-parse-depth", "0", "-"],
        &nested_joins(830),
    );
    assert_depth_limit(&out, "10000");
}

/// "select a=a=a...": n comparisons. sqlfluff 4.4.0 (Python parser) gives a
/// tree for each n. The Rust parser stops above rust_parser_max_iterations
/// (3000000): first at n = 7853 (15715 bytes), in the main parse.
fn comparisons(n: usize) -> String {
    format!("select a{}\n", "=a".repeat(n))
}

/// "... order by a=a=a...": the limit is first at n = 7854 (15735 bytes), in
/// a probe for a terminator. A probe drops its error, but the parse must stop.
fn order_by_comparisons(n: usize) -> String {
    format!("select a from t order by a{}\n", "=a".repeat(n))
}

fn assert_iteration_limit(sql: &str, limit: bool) {
    let out = sqll_stdin(&["parse", "--dialect", "ansi", "-"], sql);
    if !limit {
        assert_eq!(code(&out), 0, "{}", stderr(&out));
        assert!(stdout_starts(
            &out,
            r#"[{"filepath": "stdin", "segments": {"file": "#
        ));
        return;
    }
    assert_eq!(code(&out), 1, "{}", stderr(&out));
    assert_eq!(
        stderr(&out),
        "PRS: Parser exceeded maximum iteration limit (3000000). This may be \
         caused by runaway parser logic or a very complex SQL query.\n"
    );
    assert_eq!(
        out.stdout,
        b"[{\"filepath\": \"stdin\", \"segments\": null}]\n"
    );
}

#[test]
fn the_parser_iteration_limit_gives_a_parse_error() {
    assert_iteration_limit(&comparisons(7852), false);
    assert_iteration_limit(&comparisons(7853), true);
}

#[test]
fn the_parser_iteration_limit_in_a_terminator_probe_gives_a_parse_error() {
    assert_iteration_limit(&order_by_comparisons(7853), false);
    assert_iteration_limit(&order_by_comparisons(7854), true);
    assert_iteration_limit(&order_by_comparisons(8200), true);
}

/// --timings adds one JSON line to the end of stderr. The output and the
/// exit code do not change.
#[test]
fn timings_add_only_the_last_stderr_line() {
    let inputs = [
        ("select a from b;\n", 0),
        ("select 1 from t where ~~~ x\n", 1),
        ("select 'abc\n", 1),
    ];
    for (sql, want) in inputs {
        let plain = sqll_stdin(&["parse", "--dialect", "ansi", "-"], sql);
        let timed = sqll_stdin(&["parse", "--dialect", "ansi", "--timings", "-"], sql);
        assert_eq!(code(&plain), want, "{sql}");
        assert_eq!(code(&timed), want, "{sql}");
        assert_eq!(plain.stdout, timed.stdout, "{sql}");
        let text = stderr(&timed);
        let (before, last) = match text.trim_end_matches('\n').rsplit_once('\n') {
            Some((before, last)) => (format!("{before}\n"), last.to_string()),
            None => (String::new(), text.trim_end_matches('\n').to_string()),
        };
        assert_eq!(before, stderr(&plain), "{sql}");
        let record: serde_json::Value = serde_json::from_str(&last).expect("a JSON line");
        let keys = [
            "init_s", "setup_s", "lex_s", "parse_s", "record_s", "write_s", "free_s",
        ];
        // The keys in the order of the phases (serde_json sorts the keys).
        let order: Vec<&str> = last.split('"').skip(1).step_by(2).collect::<Vec<_>>();
        assert_eq!(order[..7], keys, "{sql}");
        assert_eq!(order[7..], ["total_s", "tokens"], "{sql}");
        assert_eq!(record.as_object().unwrap().len(), 9, "{sql}");
        let sum: f64 = keys.iter().map(|k| record[*k].as_f64().unwrap()).sum();
        let total = record["total_s"].as_f64().unwrap();
        assert!((sum - total).abs() < 1e-5, "{sql}: {sum} {total}");
        assert!(record["tokens"].as_u64().unwrap() > 0, "{sql}");
    }
}

// S3b C13: lint, fix, rules, and dialects against the sqlfluff runs.

fn repo() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../..")
}

fn cli_record() -> serde_json::Value {
    let text = std::fs::read_to_string(repo().join("results/S3b/C13-cli.json"))
        .expect("read results/S3b/C13-cli.json");
    serde_json::from_str(&text).expect("the record is JSON")
}

/// Each time value of a json or yaml lint record as 0.0
/// (scripts/s3b/cli_oracle.py, mask_timings).
fn mask_timings(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    let mut rest = text;
    while let Some(i) = rest.find("\"timings\": {") {
        let start = i + "\"timings\": {".len();
        let end = start + rest[start..].find('}').expect("the end of the timings");
        out.push_str(&rest[..start]);
        let mut first = true;
        for item in rest[start..end].split(", ") {
            if item.is_empty() {
                continue;
            }
            let (key, _) = item.rsplit_once(": ").expect("a key and a time");
            if !first {
                out.push_str(", ");
            }
            first = false;
            out.push_str(key);
            out.push_str(": 0.0");
        }
        rest = &rest[end..];
    }
    out.push_str(rest);
    let mut lines = Vec::new();
    let mut in_timings = false;
    for line in out.split('\n') {
        if in_timings && line.starts_with("    ") {
            let (key, value) = line.rsplit_once(": ").expect("a key and a time");
            assert!(value.parse::<f64>().is_ok(), "a time: {line}");
            lines.push(format!("{key}: 0.0"));
        } else {
            in_timings = line == "  timings:";
            lines.push(line.to_string());
        }
    }
    lines.join("\n")
}

/// A new empty folder. The tests of this file run at the same time, thus
/// each call has its own folder.
fn c13_root(i: usize) -> PathBuf {
    static CALLS: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
    let call = CALLS.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    let dir = std::env::temp_dir().join(format!("sqll-c13-cli-{}-{i}-{call}", std::process::id()));
    let _ = std::fs::remove_dir_all(&dir);
    std::fs::create_dir_all(&dir).expect("create a folder");
    std::fs::canonicalize(&dir).expect("the real path")
}

fn read_files(root: &Path, dir: &Path, out: &mut std::collections::BTreeMap<String, String>) {
    for entry in std::fs::read_dir(dir).unwrap() {
        let path = entry.unwrap().path();
        let rel = path
            .strip_prefix(root)
            .unwrap()
            .to_str()
            .unwrap()
            .to_string();
        if rel == "h" {
            continue;
        }
        if path.is_dir() {
            read_files(root, &path, out);
        } else {
            out.insert(
                rel,
                String::from_utf8(std::fs::read(&path).unwrap()).unwrap(),
            );
        }
    }
}

/// How a run gives the strict option (R1 T2; docs/decisions/r1-release.md,
/// item 1).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum StrictBy {
    /// No `--strict`, and no `SQLL_STRICT` in the environment.
    Nothing,
    /// `--strict` after the command name.
    Flag,
    /// `SQLL_STRICT=1` in the environment.
    Env,
}

/// Set the strict option of a command: `args` start with the command name.
fn strict_command(args: &[&str], by: StrictBy) -> Command {
    let mut args = args.to_vec();
    if by == StrictBy::Flag {
        args.insert(1, "--strict");
    }
    let mut cmd = Command::new(SQLL);
    cmd.args(&args);
    match by {
        StrictBy::Env => cmd.env("SQLL_STRICT", "1"),
        _ => cmd.env_remove("SQLL_STRICT"),
    };
    cmd
}

fn scenario_command(root: &Path, sc: &serde_json::Value, by: StrictBy) -> Command {
    let args: Vec<&str> = sc["args"]
        .as_array()
        .unwrap()
        .iter()
        .map(|a| a.as_str().unwrap())
        .collect();
    let mut cmd = strict_command(&args, by);
    cmd.current_dir(root.join(sc["cwd"].as_str().unwrap()))
        .env("HOME", root.join("h"))
        .env_remove("XDG_CONFIG_HOME")
        .env_remove("NO_COLOR")
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    cmd
}

/// A pseudo terminal: the master and the slave file.
fn open_pty() -> (std::fs::File, std::fs::File) {
    use std::os::fd::FromRawFd;
    // SAFETY: posix_openpt, grantpt, unlockpt, and ptsname_r on a new fd.
    unsafe {
        let master = libc::posix_openpt(libc::O_RDWR | libc::O_NOCTTY);
        assert!(master >= 0, "posix_openpt");
        assert_eq!(libc::grantpt(master), 0);
        assert_eq!(libc::unlockpt(master), 0);
        let mut name = [0 as libc::c_char; 128];
        assert_eq!(libc::ptsname_r(master, name.as_mut_ptr(), name.len()), 0);
        let name = std::ffi::CStr::from_ptr(name.as_ptr())
            .to_str()
            .unwrap()
            .to_string();
        let slave = std::fs::OpenOptions::new()
            .read(true)
            .write(true)
            .open(name)
            .unwrap();
        (std::fs::File::from_raw_fd(master), slave)
    }
}

/// Run with stdin a pseudo terminal; type the answer when sqll waits for a
/// key in raw mode after the prompt (scripts/s3b/cli_oracle.py, run_tty).
fn run_tty(mut cmd: Command, answer: &str) -> Output {
    use std::io::{Read, Write};
    use std::os::fd::AsRawFd;
    let (mut master, slave) = open_pty();
    let slave_fd = slave.as_raw_fd();
    let mut child = cmd
        .stdin(Stdio::from(slave.try_clone().unwrap()))
        .spawn()
        .expect("run sqll");
    let mut stdout = child.stdout.take().unwrap();
    let mut stderr = child.stderr.take().unwrap();
    let err = std::thread::spawn(move || {
        let mut v = Vec::new();
        stderr.read_to_end(&mut v).unwrap();
        v
    });
    let (tx, rx) = std::sync::mpsc::channel::<Vec<u8>>();
    std::thread::spawn(move || {
        let mut buf = [0u8; 4096];
        loop {
            match stdout.read(&mut buf) {
                Ok(0) | Err(_) => break,
                Ok(n) => tx.send(buf[..n].to_vec()).unwrap(),
            }
        }
    });
    let mut out = Vec::new();
    let mut typed = false;
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(300);
    loop {
        match rx.recv_timeout(std::time::Duration::from_millis(20)) {
            Ok(chunk) => out.extend(chunk),
            Err(std::sync::mpsc::RecvTimeoutError::Disconnected) => break,
            Err(std::sync::mpsc::RecvTimeoutError::Timeout) => {}
        }
        if !typed && String::from_utf8_lossy(&out).contains("[Y/n] ") {
            // SAFETY: termios is plain data; tcgetattr fills it.
            let mut t: libc::termios = unsafe { std::mem::zeroed() };
            assert_eq!(unsafe { libc::tcgetattr(slave_fd, &mut t) }, 0);
            if t.c_lflag & libc::ICANON == 0 {
                master.write_all(answer.as_bytes()).unwrap();
                typed = true;
            }
        }
        assert!(std::time::Instant::now() < deadline, "sqll does not end");
    }
    let status = child.wait().unwrap();
    Output {
        status,
        stdout: out,
        stderr: err.join().unwrap(),
    }
}

fn run_scenario(root: &Path, sc: &serde_json::Value, by: StrictBy) -> Output {
    use std::io::Write;
    let mut cmd = scenario_command(root, sc, by);
    if let Some(answer) = sc["tty"].as_str() {
        return run_tty(cmd, answer);
    }
    let mut child = cmd.stdin(Stdio::piped()).spawn().expect("run sqll");
    let input = sc["stdin"].as_str().unwrap_or("").to_string();
    let mut pipe = child.stdin.take().unwrap();
    let writer = std::thread::spawn(move || {
        let _ = pipe.write_all(input.as_bytes());
    });
    let out = child.wait_with_output().expect("wait for sqll");
    writer.join().unwrap();
    out
}

/// sqll lint, fix, rules, and dialects on each scenario of the record:
/// the sqlfluff stdout, stderr, exit code, and changed files ("sqll":
/// null), or what the mark of the scenario says. The runs are in the
/// strict mode (`SQLL_STRICT=1`, as each run of the harness): a scenario
/// with the mark "unsupported" fails closed. The default mode of each
/// scenario: `each_c13_scenario_in_the_default_mode_is_the_strict_mode_or_its_record`.
#[test]
fn each_c13_scenario_gives_the_sqlfluff_result() {
    let rec = cli_record();
    assert_eq!(rec["sqlfluff"]["version"], "4.4.0");
    let scenarios = rec["scenarios"].as_array().unwrap();
    assert_eq!(scenarios.len(), rec["count"].as_u64().unwrap() as usize);
    let mut problems = Vec::new();
    let mut marks = std::collections::BTreeMap::new();
    for (i, sc) in scenarios.iter().enumerate() {
        let name = sc["name"].as_str().unwrap();
        let root = c13_root(i);
        for (rel, content) in sc["files"].as_object().unwrap() {
            let path = root.join(rel);
            std::fs::create_dir_all(path.parent().unwrap()).unwrap();
            std::fs::write(&path, content.as_str().unwrap()).unwrap();
        }
        for folder in [sc["cwd"].as_str().unwrap(), "h"] {
            std::fs::create_dir_all(root.join(folder)).unwrap();
        }
        let mut before = std::collections::BTreeMap::new();
        read_files(&root, &root, &mut before);
        let out = run_scenario(&root, sc, StrictBy::Env);
        let mut after = std::collections::BTreeMap::new();
        read_files(&root, &root, &mut after);
        let changed: serde_json::Map<String, serde_json::Value> = after
            .into_iter()
            .filter(|(k, v)| before.get(k) != Some(v))
            .map(|(k, v)| (k, serde_json::Value::String(mask_timings(&v))))
            .collect();
        let r = root.to_str().unwrap();
        let code = out.status.code().expect("an exit code");
        let stdout = mask_timings(&String::from_utf8_lossy(&out.stdout).replace(r, "<root>"));
        let stderr = String::from_utf8_lossy(&out.stderr).replace(r, "<root>");
        let want_code = sc["exit_code"].as_i64().unwrap() as i32;
        let mark = sc["sqll"].as_str().unwrap_or("same");
        *marks.entry(mark).or_insert(0) += 1;
        let mut check = |what: &str, got: &str, want: &str| {
            if got != want {
                problems.push(format!("{name}: {what}:\n  got  {got:?}\n  want {want:?}"));
            }
        };
        match mark {
            "same" => {
                check("exit code", &code.to_string(), &want_code.to_string());
                check("stdout", &stdout, sc["stdout"].as_str().unwrap());
                check("stderr", &stderr, sc["stderr"].as_str().unwrap());
                check(
                    "files",
                    &serde_json::Value::Object(changed).to_string(),
                    &sc["after"].to_string(),
                );
            }
            "unsupported" => {
                if code != 2 || !stderr.contains("unsupported: ") || !changed.is_empty() {
                    problems.push(format!("{name}: sqll must fail closed: {code} {stderr}"));
                }
            }
            "usage" => {
                if code != 2 || want_code != 2 || !stderr.starts_with("Error: ") {
                    problems.push(format!("{name}: a usage error: {code} {stderr}"));
                }
            }
            other => panic!("{name}: an unknown mark {other}"),
        }
        let _ = std::fs::remove_dir_all(&root);
    }
    assert!(problems.is_empty(), "{}", problems.join("\n"));
    eprintln!(
        "cli: {} of {} C13 scenarios as the record ({marks:?})",
        scenarios.len(),
        scenarios.len()
    );
}

/// The rules table of sqll for each of the 79 sqlfluff rules is the
/// `sqlfluff rules` output of the record (the text wrap of each rule).
#[test]
fn the_rules_table_is_that_of_sqlfluff_for_each_sqlfluff_rule() {
    let rec = cli_record();
    let sc = rec["scenarios"]
        .as_array()
        .unwrap()
        .iter()
        .find(|s| s["name"] == "rules default")
        .expect("the scenario rules default");
    let codes: Vec<&str> = sqll_lint::RULES.iter().map(|r| r.code).collect();
    assert_eq!(codes.len(), 79);
    let plain = sqll_cli::color::Painter { plain: true };
    let got = sqll_cli::info::format_rules(&plain, &codes, 80) + "\n";
    assert_eq!(got, sc["stdout"].as_str().unwrap());
}

/// `sqll fix` writes each file when its lint ends, as sqlfluff
/// (`lint_paths` with `apply_fixes`). A later file that fails closed stops
/// the command with exit code 2; the files before it stay fixed
/// (harness/sqll.md, "Fail closed"). sqlfluff fixes both files here, so
/// the record of cli_oracle.py has no such scenario.
#[test]
fn a_file_that_fails_closed_stops_the_fix_after_the_earlier_files() {
    let dir = scratch("fail-closed-after-fix");
    std::fs::create_dir_all(dir.join("x")).unwrap();
    std::fs::create_dir_all(dir.join("y")).unwrap();
    std::fs::write(dir.join("x/a.sql"), "select a FROM t\n").unwrap();
    std::fs::write(dir.join("y/b.sql"), "select a FROM t -- noqa\n").unwrap();
    let run = |args: &[&str]| {
        Command::new(SQLL)
            .args(args)
            .current_dir(&dir)
            .env("HOME", &dir)
            .env_remove("XDG_CONFIG_HOME")
            .output()
            .expect("run sqll")
    };
    let lint = run(&["lint", "--dialect", "ansi", "--rules", "CP01", "x", "y"]);
    assert_eq!(code(&lint), 2);
    assert!(
        stderr(&lint).contains("unsupported: a noqa comment"),
        "{}",
        stderr(&lint)
    );
    assert!(String::from_utf8_lossy(&lint.stdout).contains("== [x/a.sql] FAIL"));
    let fix = run(&["fix", "--dialect", "ansi", "--rules", "CP01", "x", "y"]);
    assert_eq!(code(&fix), 2);
    assert!(
        stderr(&fix).contains("unsupported: a noqa comment"),
        "{}",
        stderr(&fix)
    );
    let read = |p: &str| std::fs::read_to_string(dir.join(p)).unwrap();
    assert_eq!(read("x/a.sql"), "select a from t\n");
    assert_eq!(read("y/b.sql"), "select a FROM t -- noqa\n");
}

// R1 T2 and T3: the 2 modes (docs/decisions/r1-release.md, item 1).
// `--strict` and `SQLL_STRICT=1` give the strict mode: the fail-closed
// output of main before T3, byte for byte (results/R1/fail-closed.json has
// the output of that binary). The default mode changes only the rule
// selection and a speed or verbosity setting.

const MODES: [StrictBy; 3] = [StrictBy::Nothing, StrictBy::Flag, StrictBy::Env];

/// The result of a run: the exit code, stdout, stderr, and the changed files.
type RunResult = (i32, String, String, serde_json::Value);

fn fail_closed_record() -> serde_json::Value {
    let text = std::fs::read_to_string(repo().join("results/R1/fail-closed.json"))
        .expect("read results/R1/fail-closed.json");
    serde_json::from_str(&text).expect("the record is JSON")
}

/// The result that a record gives: `{"exit_code", "stdout", "stderr",
/// "after"}`.
fn recorded(result: &serde_json::Value) -> RunResult {
    (
        result["exit_code"].as_i64().unwrap() as i32,
        result["stdout"].as_str().unwrap().to_string(),
        result["stderr"].as_str().unwrap().to_string(),
        result["after"].clone(),
    )
}

/// A usage error has the help of its command. T3 changes the help (the
/// option `--strict`), thus the help is a marker in a result
/// (scripts/release/fail_closed.py, mask_help).
fn mask_help(text: &str) -> String {
    static HELP: std::sync::OnceLock<Vec<(String, String)>> = std::sync::OnceLock::new();
    let help = HELP.get_or_init(|| {
        ["parse", "lint", "fix", "rules", "dialects"]
            .iter()
            .map(|command| {
                let out = sqll(&[command, "--help"]);
                assert_eq!(code(&out), 0, "{command} --help");
                (command.to_string(), String::from_utf8(out.stdout).unwrap())
            })
            .collect()
    });
    let mut text = text.to_string();
    for (command, help) in help {
        text = text.replace(help, &format!("<the help of sqll {command}>\n"));
    }
    text
}

/// Run a C13 scenario in a new folder: its result, with the folder as
/// `<root>`, each time value as 0.0, and the help of a command as a marker.
fn scenario_result(i: usize, sc: &serde_json::Value, by: StrictBy) -> RunResult {
    let root = c13_root(i);
    for (rel, content) in sc["files"].as_object().unwrap() {
        let path = root.join(rel);
        std::fs::create_dir_all(path.parent().unwrap()).unwrap();
        std::fs::write(&path, content.as_str().unwrap()).unwrap();
    }
    for folder in [sc["cwd"].as_str().unwrap(), "h"] {
        std::fs::create_dir_all(root.join(folder)).unwrap();
    }
    let mut before = std::collections::BTreeMap::new();
    read_files(&root, &root, &mut before);
    let out = run_scenario(&root, sc, by);
    let mut after = std::collections::BTreeMap::new();
    read_files(&root, &root, &mut after);
    let changed: serde_json::Map<String, serde_json::Value> = after
        .into_iter()
        .filter(|(k, v)| before.get(k) != Some(v))
        .map(|(k, v)| (k, serde_json::Value::String(mask_timings(&v))))
        .collect();
    let r = root.to_str().unwrap();
    let result = (
        out.status.code().expect("an exit code"),
        mask_timings(&String::from_utf8_lossy(&out.stdout).replace(r, "<root>")),
        mask_help(&String::from_utf8_lossy(&out.stderr).replace(r, "<root>")),
        serde_json::Value::Object(changed),
    );
    let _ = std::fs::remove_dir_all(&root);
    result
}

/// Each of the 144 C13 scenarios of lint, fix, rules, and dialects (each
/// output format, the fail-closed scenarios, and the usage errors) gives
/// the same exit code, stdout, stderr, and changed files with `--strict`
/// and with `SQLL_STRICT=1`. For each scenario that is not the sqlfluff
/// result (22 fail closed, 2 usage errors), the result is that of main
/// before T3 (the record). The other 120 are the sqlfluff result
/// (`each_c13_scenario_gives_the_sqlfluff_result`), as on main.
#[test]
fn the_strict_mode_of_a_c13_scenario_is_the_output_of_main() {
    let rec = cli_record();
    let list = fail_closed_record();
    assert_eq!(list["base"]["commit"], "c652430");
    let main_result: std::collections::BTreeMap<&str, RunResult> = list["c13"]["scenarios"]
        .as_array()
        .unwrap()
        .iter()
        .map(|s| (s["name"].as_str().unwrap(), recorded(&s["strict"])))
        .collect();
    let scenarios = rec["scenarios"].as_array().unwrap();
    let mut problems = Vec::new();
    let mut fail_closed = 0;
    let mut as_main = 0;
    for (i, sc) in scenarios.iter().enumerate() {
        let name = sc["name"].as_str().unwrap();
        let flag = scenario_result(i, sc, StrictBy::Flag);
        let env = scenario_result(i, sc, StrictBy::Env);
        if env != flag {
            problems.push(format!(
                "{name}: SQLL_STRICT=1:\n  got  {env:?}\n  want {flag:?}"
            ));
        }
        if sc["sqll"] == "unsupported" {
            assert_eq!(flag.0, 2, "{name}: a fail-closed scenario: {}", flag.2);
            assert!(flag.2.contains("unsupported: "), "{name}: {}", flag.2);
            fail_closed += 1;
        }
        match main_result.get(name) {
            Some(want) => {
                as_main += 1;
                if &flag != want {
                    problems.push(format!("{name}: main:\n  got  {flag:?}\n  want {want:?}"));
                }
            }
            None => assert!(sc["sqll"].is_null(), "{name}: no result of main"),
        }
    }
    assert!(problems.is_empty(), "{}", problems.join("\n"));
    assert_eq!(scenarios.len(), 144);
    assert_eq!(fail_closed, 22);
    assert_eq!(as_main, 24);
    assert_eq!(list["c13"]["strict_equal_to_base"], 144);
    eprintln!(
        "strict: {} of {} C13 scenarios ({fail_closed} fail closed) the same with --strict and \
         SQLL_STRICT=1; {as_main} of {as_main} as the record of main",
        scenarios.len(),
        scenarios.len()
    );
}

/// The default mode of each C13 scenario gives the result of the strict
/// mode. The 8 exceptions are in the record (results/R1/fail-closed.json,
/// "c13"): a selected rule that sqll does not have is not checked and is
/// named, and more than 1 process or `-v` gives a warning. Each has its
/// recorded result: exit code 0 or 1.
#[test]
fn each_c13_scenario_in_the_default_mode_is_the_strict_mode_or_its_record() {
    let rec = cli_record();
    let list = fail_closed_record();
    let lenient: std::collections::BTreeMap<&str, &serde_json::Value> = list["c13"]["scenarios"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|s| s["default"] != "strict")
        .map(|s| (s["name"].as_str().unwrap(), s))
        .collect();
    assert_eq!(lenient.len(), 8);
    assert_eq!(list["c13"]["default"].as_object().unwrap().len(), 8);
    let scenarios = rec["scenarios"].as_array().unwrap();
    let mut problems = Vec::new();
    let mut changed = 0;
    for (i, sc) in scenarios.iter().enumerate() {
        let name = sc["name"].as_str().unwrap();
        let default = scenario_result(i, sc, StrictBy::Nothing);
        let want = match lenient.get(name) {
            Some(s) => {
                changed += 1;
                assert_eq!(sc["sqll"], "unsupported", "{name}");
                let want = recorded(&s["default"]);
                assert!(want.0 == 0 || want.0 == 1, "{name}: {want:?}");
                let marker = match list["c13"]["default"][name].as_str().unwrap() {
                    "rule-not-in-sqll" => "sqll: not checked: ",
                    _ => "sqll: warning: ",
                };
                assert!(want.2.starts_with(marker), "{name}: {}", want.2);
                assert!(want.2.ends_with(" Use --strict to stop instead.\n"));
                want
            }
            None => scenario_result(i, sc, StrictBy::Env),
        };
        if default != want {
            problems.push(format!("{name}:\n  got  {default:?}\n  want {want:?}"));
        }
    }
    assert!(problems.is_empty(), "{}", problems.join("\n"));
    assert_eq!(changed, 8);
    eprintln!(
        "default: {} of {} C13 scenarios as the strict mode, {changed} as the record",
        scenarios.len() - changed,
        scenarios.len()
    );
}

/// Run sqll in a folder with each mode. `--strict` and `SQLL_STRICT=1` must
/// give the same result (each time value as 0.0). Returns the result of the
/// strict mode and the result of the default mode.
fn in_each_mode(dir: &Path, files: &[(&str, &str)], args: &[&str]) -> (RunResult, RunResult) {
    let mut results = Vec::new();
    for by in MODES {
        let _ = std::fs::remove_dir_all(dir);
        std::fs::create_dir_all(dir.join("h")).unwrap();
        for (name, text) in files {
            std::fs::write(dir.join(name), text).unwrap();
        }
        let out = strict_command(args, by)
            .current_dir(dir)
            .env("HOME", dir.join("h"))
            .env_remove("XDG_CONFIG_HOME")
            .env_remove("NO_COLOR")
            .output()
            .expect("run sqll");
        let mut after = Vec::new();
        for (name, _) in files {
            after.push(std::fs::read_to_string(dir.join(name)).unwrap());
        }
        results.push((
            code(&out),
            mask_timings(&String::from_utf8(out.stdout.clone()).unwrap()),
            stderr(&out),
            serde_json::json!(after),
        ));
    }
    assert_eq!(results[2], results[1], "{args:?}: SQLL_STRICT=1");
    let strict = results.swap_remove(1);
    (strict, results.swap_remove(0))
}

/// The codes of the rules of a `sqll rules` table: a rule line is
/// "CP01: [name] ...".
fn table_codes(stdout: &str) -> Vec<&str> {
    stdout
        .lines()
        .filter_map(|line| line.split_once(": ").map(|(code, _)| code))
        .filter(|code| {
            let b = code.as_bytes();
            b.len() == 4
                && b[..2].iter().all(u8::is_ascii_uppercase)
                && b[2..].iter().all(u8::is_ascii_digit)
        })
        .collect()
}

/// The fail-closed points of the start data of R1 (status/R1.md, "Start
/// data", point 3): each gives exit code 2 and its message in the strict
/// mode. In the default mode, only the default rules (`rules = all`) and
/// 2 processes do not stop sqll; each other point gives the result of the
/// strict mode (T4 changes the per-file points). Also a lint with a
/// violation, a fix, a parse, and the dialects, which do not fail closed.
///
/// The test calculates the rules that sqll does not have: the 79 codes of
/// `RULES` less the rules of the `sqll rules` table. Thus a new rule does
/// not change this test.
#[test]
fn the_strict_mode_keeps_each_fail_closed_point_of_the_start_data() {
    let dir = scratch("strict-fail-closed");
    let config = (".sqlfluff", "[sqlfluff]\ndialect = ansi\n");
    let all: Vec<&str> = sqll_lint::RULES.iter().map(|r| r.code).collect();
    assert_eq!(all.len(), 79);
    let (_, table) = in_each_mode(&dir, &[config], &["rules"]);
    let has = table_codes(&table.1);
    // The table has only sqlfluff rules, in the code order, each one time,
    // and the rules of the start data.
    let in_order: Vec<&str> = all.iter().copied().filter(|c| has.contains(c)).collect();
    assert_eq!(has, in_order, "{}", table.1);
    for code in ["CP01", "CP03", "CP04"] {
        assert!(has.contains(&code), "{code}: {}", table.1);
    }
    let missing: Vec<&str> = all.iter().copied().filter(|c| !has.contains(c)).collect();
    assert!(
        !missing.is_empty(),
        "sqll has each rule: the default rules are not a fail-closed point"
    );
    let unsupported = format!(
        "Error: unsupported: rules {}: sqll does not have them yet (S5)\n",
        missing.join(", ")
    );
    let not_checked = format!(
        "sqll: not checked: {} of {} selected rules (sqll does not have them yet): {}. \
         Use --strict to stop instead.\n",
        missing.len(),
        all.len(),
        missing.join(", ")
    );
    let rules = ["--rules", "CP01,CP03,CP04"];
    let with_rules = |command: &str, file: &str| -> Vec<String> {
        let mut v = vec![command.to_string()];
        v.extend(rules.iter().map(|s| s.to_string()));
        v.push(file.to_string());
        v
    };
    let files: Vec<(&str, &str)> = vec![
        config,
        ("a.sql", "SELECT a from b\n"),
        ("j.sql", "select {{ col }} from b\n"),
        ("e.sql", ""),
        ("n.sql", "select a from b -- noqa\n"),
        ("c.sql", "-- sqlfluff:dialect:ansi\nselect a from b\n"),
    ];
    let jinja = "unsupported: templater jinja for an empty file or a file with a Jinja tag";
    // The exit code of the default mode, if it is not the result of the
    // strict mode.
    let cases: Vec<(Vec<String>, i32, &str, Option<i32>)> = vec![
        // The default config: rules = all.
        (vec!["rules".into()], 2, &unsupported, Some(0)),
        (
            vec!["lint".into(), "a.sql".into()],
            2,
            &unsupported,
            Some(1),
        ),
        (vec!["fix".into(), "a.sql".into()], 2, &unsupported, Some(0)),
        // A Jinja tag and an empty file with the templater jinja.
        (with_rules("lint", "j.sql"), 2, jinja, None),
        (with_rules("fix", "j.sql"), 2, jinja, None),
        (with_rules("lint", "e.sql"), 2, jinja, None),
        (vec!["parse".into(), "j.sql".into()], 2, jinja, None),
        // A noqa comment and an in-file config line.
        (
            with_rules("lint", "n.sql"),
            2,
            "unsupported: a noqa comment at line 1",
            None,
        ),
        (
            with_rules("fix", "n.sql"),
            2,
            "unsupported: a noqa comment at line 1",
            None,
        ),
        (
            with_rules("lint", "c.sql"),
            2,
            "unsupported: an in-file config line",
            None,
        ),
        // The templaters that sqll does not have.
        (
            [
                with_rules("lint", "a.sql"),
                vec!["--templater".into(), "placeholder".into()],
            ]
            .concat(),
            2,
            "unsupported: setting core:templater = 'placeholder'",
            None,
        ),
        (
            [
                with_rules("lint", "a.sql"),
                vec!["--templater".into(), "python".into()],
            ]
            .concat(),
            2,
            "unsupported: setting core:templater = 'python'",
            None,
        ),
        // One file that fails closed stops the lint of all files.
        (
            [with_rules("lint", "a.sql"), vec!["n.sql".into()]].concat(),
            2,
            "unsupported: a noqa comment",
            None,
        ),
        // No fail-closed point: the same output in each mode.
        (with_rules("lint", "a.sql"), 1, "== [a.sql] FAIL", None),
        (
            [
                with_rules("lint", "a.sql"),
                vec!["-f".into(), "json".into()],
            ]
            .concat(),
            1,
            "\"code\": \"CP01\"",
            None,
        ),
        (with_rules("fix", "a.sql"), 0, "== [a.sql] FIXED", None),
        (
            vec!["parse".into(), "a.sql".into()],
            0,
            "\"filepath\": \"a.sql\"",
            None,
        ),
        (vec!["dialects".into()], 0, "ansi", None),
    ];
    for (args, want_code, want_text, default_code) in &cases {
        let args: Vec<&str> = args.iter().map(String::as_str).collect();
        let (strict, default) = in_each_mode(&dir, &files, &args);
        let (got_code, stdout, stderr, _) = &strict;
        assert_eq!(got_code, want_code, "{args:?}: {stdout}{stderr}");
        let text = format!("{stdout}{stderr}");
        assert!(text.contains(want_text), "{args:?}: {text}");
        if *want_code == 2 {
            assert!(stderr.starts_with("Error: "), "{args:?}: {stderr}");
        }
        match default_code {
            None => assert_eq!(default, strict, "{args:?}: the default mode"),
            Some(c) => {
                assert_eq!(default.0, *c, "{args:?}: {}{}", default.1, default.2);
                // One line: the count and the code of each rule that sqll
                // does not have.
                assert_eq!(default.2, not_checked, "{args:?}");
                assert_eq!(strict.2, unsupported, "{args:?}");
            }
        }
    }
    // A setting that changes only the speed (processes = 2) stays an error
    // in the strict mode. In the default mode, it gives a warning.
    let processes = [
        (
            ".sqlfluff",
            "[sqlfluff]\ndialect = ansi\nprocesses = 2\nrules = CP01\n",
        ),
        ("a.sql", "select a from b\n"),
        ("b.sql", "select a from b\n"),
    ];
    let (strict, default) = in_each_mode(&dir, &processes, &["lint", "a.sql", "b.sql"]);
    assert_eq!(strict.0, 2, "{}", strict.2);
    assert_eq!(
        strict.2,
        "Error: unsupported: 2 processes. sqll lints one file at a time (processes 1).\n"
    );
    assert_eq!(default.0, 0, "{}{}", default.1, default.2);
    assert_eq!(default.1, "All Finished!\n");
    assert_eq!(
        default.2,
        "sqll: warning: 2 processes. sqll lints one file at a time (processes 1). Use --strict to \
         stop instead.\n"
    );
}

/// "%FF" in a raw case is the byte 0xFF (not UTF-8).
#[cfg(unix)]
fn case_bytes(text: &str, raw: bool) -> Vec<u8> {
    if !raw {
        return text.as_bytes().to_vec();
    }
    let mut out = Vec::new();
    let mut rest = text.as_bytes();
    while let Some(i) = rest.windows(3).position(|w| w == b"%FF") {
        out.extend_from_slice(&rest[..i]);
        out.push(0xFF);
        rest = &rest[i + 3..];
    }
    out.extend_from_slice(rest);
    out
}

#[cfg(unix)]
fn read_tree(root: &Path, dir: &Path, out: &mut std::collections::BTreeMap<Vec<u8>, Vec<u8>>) {
    use std::os::unix::ffi::OsStrExt;
    for entry in std::fs::read_dir(dir).unwrap() {
        let path = entry.unwrap().path();
        let rel = path.strip_prefix(root).unwrap().as_os_str().as_bytes();
        if rel == b"h" {
            continue;
        }
        if path.is_dir() {
            read_tree(root, &path, out);
        } else {
            out.insert(rel.to_vec(), std::fs::read(&path).unwrap());
        }
    }
}

/// Run a case of the fail-closed list (results/R1/fail-closed.json) in a
/// new folder: its result as scripts/release/fail_closed.py gives it.
#[cfg(unix)]
fn list_case_result(i: usize, case: &serde_json::Value, by: StrictBy) -> RunResult {
    use std::ffi::OsString;
    use std::io::Write;
    use std::os::unix::ffi::OsStringExt;
    let raw = case["raw"].as_bool().unwrap();
    let os = |text: &str| OsString::from_vec(case_bytes(text, raw));
    let root = c13_root(i);
    std::fs::create_dir_all(root.join("h")).unwrap();
    for (rel, content) in case["files"].as_object().unwrap() {
        let path = root.join(os(rel));
        std::fs::create_dir_all(path.parent().unwrap()).unwrap();
        std::fs::write(&path, case_bytes(content.as_str().unwrap(), raw)).unwrap();
    }
    let cwd = root.join(os(case["cwd"].as_str().unwrap()));
    std::fs::create_dir_all(&cwd).unwrap();
    let mut before = std::collections::BTreeMap::new();
    read_tree(&root, &root, &mut before);
    let mut args: Vec<OsString> = case["args"]
        .as_array()
        .unwrap()
        .iter()
        .map(|a| os(a.as_str().unwrap()))
        .collect();
    if by == StrictBy::Flag {
        args.insert(1, "--strict".into());
    }
    let mut cmd = Command::new(SQLL);
    cmd.args(&args)
        .current_dir(&cwd)
        .env("HOME", root.join("h"))
        .env_remove("XDG_CONFIG_HOME")
        .env_remove("NO_COLOR")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    match by {
        StrictBy::Env => cmd.env("SQLL_STRICT", "1"),
        _ => cmd.env_remove("SQLL_STRICT"),
    };
    let mut child = cmd.spawn().expect("run sqll");
    let input = case["stdin"].as_str().unwrap_or("").to_string();
    let mut pipe = child.stdin.take().unwrap();
    let writer = std::thread::spawn(move || {
        let _ = pipe.write_all(input.as_bytes());
    });
    let out = child.wait_with_output().expect("wait for sqll");
    writer.join().unwrap();
    let mut after = std::collections::BTreeMap::new();
    read_tree(&root, &root, &mut after);
    let r = root.to_str().unwrap();
    let show = |data: &[u8]| String::from_utf8_lossy(data).replace(r, "<root>");
    let changed: serde_json::Map<String, serde_json::Value> = after
        .into_iter()
        .filter(|(k, v)| before.get(k) != Some(v))
        .map(|(k, v)| {
            let name: Vec<u8> = k
                .iter()
                .flat_map(|b| match b {
                    0xFF => b"%FF".to_vec(),
                    b => vec![*b],
                })
                .collect();
            (
                String::from_utf8(name).unwrap(),
                serde_json::Value::String(mask_timings(&show(&v))),
            )
        })
        .collect();
    let result = (
        out.status.code().expect("an exit code"),
        mask_timings(&show(&out.stdout)),
        mask_help(&show(&out.stderr)),
        serde_json::Value::Object(changed),
    );
    let _ = std::fs::remove_dir_all(&root);
    result
}

/// Each case of the list of the fail-closed points (R1 T3;
/// results/R1/fail-closed.json; the table of docs/decisions/r1-release.md)
/// in the 2 modes. Strict mode, with `--strict` and with `SQLL_STRICT=1`:
/// the recorded output of main before T3, byte for byte; each point gives
/// exit code 2 and its message. Default mode: the class of the point. A
/// point of the class "error" gives the result of the strict mode; a rule
/// that is "not checked" is named and sqll continues; a speed or verbosity
/// setting gives a "warning" and sqll continues.
#[cfg(unix)]
#[test]
fn each_case_of_the_fail_closed_list_gives_its_record_in_each_mode() {
    let list = fail_closed_record();
    assert_eq!(list["kind"], "sqll-r1-fail-closed");
    assert_eq!(list["base"]["commit"], "c652430");
    let mut problems = Vec::new();
    let mut counts = std::collections::BTreeMap::new();
    let mut i = 0;
    for point in list["points"].as_array().unwrap() {
        let id = point["id"].as_str().unwrap();
        let class = point["class"].as_str().unwrap();
        let message = point["message"].as_str().unwrap();
        for case in point["cases"].as_array().unwrap() {
            i += 1;
            let name = format!("{id}: {}", case["name"].as_str().unwrap());
            let want_strict = recorded(&case["strict"]);
            let strict_is_default = case["default"] == "strict";
            let want_default = match strict_is_default {
                true => want_strict.clone(),
                false => recorded(&case["default"]),
            };
            // What the class of the point says about the record.
            let lines: Vec<&str> = want_default.2.lines().collect();
            let stops = want_strict.0 == 2 && want_strict.2.contains("Error: unsupported: ");
            let class_ok = match class {
                "none" => strict_is_default && !want_strict.2.contains("unsupported: "),
                "error" => stops && strict_is_default && want_strict.2.contains(message),
                // A value that sqlfluff refuses stays its user error.
                "not checked" if id == "sqlfluff-refuses" => {
                    stops && want_default.0 == 2 && want_default.2.contains("User Error: ")
                }
                "not checked" | "warning" => {
                    let marker = match class {
                        "warning" => "sqll: warning: ",
                        _ => "sqll: not checked: ",
                    };
                    stops
                        && want_strict.2.contains(message)
                        && (want_default.0 == 0 || want_default.0 == 1)
                        && lines.iter().any(|l| l.starts_with(marker))
                        && !lines.iter().any(|l| l.starts_with("Error: "))
                }
                other => panic!("{name}: an unknown class {other}"),
            };
            if !class_ok {
                problems.push(format!("{name}: the record is not of the class {class}"));
            }
            *counts.entry(class).or_insert(0) += 1;
            for (by, want) in [
                (StrictBy::Flag, &want_strict),
                (StrictBy::Env, &want_strict),
                (StrictBy::Nothing, &want_default),
            ] {
                let got = list_case_result(i, case, by);
                if &got != want {
                    problems.push(format!("{name}: {by:?}:\n  got  {got:?}\n  want {want:?}"));
                }
            }
        }
    }
    assert!(problems.is_empty(), "{}", problems.join("\n"));
    assert_eq!(i as u64, list["cases"].as_u64().unwrap());
    eprintln!("fail-closed list: {i} cases in 3 runs as the record ({counts:?})");
}

/// SQLL_STRICT is 1, 0, or empty. Each other value stops each command with
/// exit code 2, also with `--strict`. A flag takes no value, and the help of
/// each command has the option.
#[test]
fn the_strict_variable_has_only_the_values_1_and_0() {
    let dir = scratch("strict-values");
    std::fs::write(
        dir.join(".sqlfluff"),
        "[sqlfluff]\ndialect = ansi\nrules = CP01\n",
    )
    .unwrap();
    std::fs::write(dir.join("a.sql"), "select a from b\n").unwrap();
    let commands: [&[&str]; 5] = [
        &["parse", "a.sql"],
        &["lint", "a.sql"],
        &["fix", "a.sql"],
        &["rules"],
        &["dialects"],
    ];
    let run = |args: &[&str], value: Option<&str>| {
        let mut cmd = Command::new(SQLL);
        cmd.args(args)
            .current_dir(&dir)
            .env("HOME", &dir)
            .env_remove("XDG_CONFIG_HOME");
        match value {
            Some(v) => cmd.env("SQLL_STRICT", v),
            None => cmd.env_remove("SQLL_STRICT"),
        };
        cmd.output().expect("run sqll")
    };
    for args in commands {
        let command = args[0];
        // The fix of "fix" changes a.sql: write it again before each run.
        let fresh = |args: &[&str], value: Option<&str>| {
            std::fs::write(dir.join("a.sql"), "select a from b\n").unwrap();
            run(args, value)
        };
        let plain = fresh(args, None);
        for value in ["", "0", "1"] {
            let out = fresh(args, Some(value));
            assert_eq!(code(&out), code(&plain), "{command} {value:?}");
            assert_eq!(out.stdout, plain.stdout, "{command} {value:?}");
            assert_eq!(out.stderr, plain.stderr, "{command} {value:?}");
        }
        let mut strict = args.to_vec();
        strict.insert(1, "--strict");
        for value in ["yes", "true", "2", " 1", "01"] {
            for a in [args, &strict[..]] {
                let out = fresh(a, Some(value));
                assert_eq!(code(&out), 2, "{a:?} {value:?}");
                assert!(out.stdout.is_empty(), "{a:?} {value:?}");
                assert_eq!(
                    stderr(&out),
                    format!("Error: SQLL_STRICT must be 1 or 0, not '{value}'.\n"),
                    "{a:?}"
                );
            }
        }
        let out = fresh(&[command, "--strict=1"], None);
        assert_eq!(code(&out), 2, "{command}");
        assert!(
            stderr(&out).contains("Option '--strict' does not take a value."),
            "{command}: {}",
            stderr(&out)
        );
        let out = run(&[command, "--help"], Some("yes"));
        assert_eq!(code(&out), 0, "{command}");
        let help = String::from_utf8(out.stdout).unwrap();
        assert!(help.contains("\n  --strict "), "{command}: {help}");
        assert!(help.contains("SQLL_STRICT=1"), "{command}: {help}");
    }
}
