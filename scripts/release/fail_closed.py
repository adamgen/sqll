#!/usr/bin/env python3
"""The fail-closed points of sqll and their behavior in the 2 modes (R1 T3;
docs/decisions/r1-release.md, item 1).

A fail-closed point is a place in the code where sqll stops with
"unsupported: ..." and exit code 2. This script has the list of the points
(POINTS), the code sites of each point (SITES), and the cases that show
each point in the strict mode and in the default mode.

    fail_closed.py sites            Print each site that the scan finds.
    fail_closed.py table            Print the table of the design record.
    fail_closed.py record --base BIN --head BIN
        Run each case and each C13 scenario with the 2 binaries and write
        results/R1/fail-closed.json. BASE is the binary of main before
        T3: its strict output is the record. The strict output of HEAD
        must be equal byte for byte, and the default output of HEAD must
        obey the class of its point. One difference is permitted: HEAD
        can have rules that BASE does not have ("rules_after_base" in
        the record). Their codes are removed from each list of the rules
        that sqll does not have in the strict output of BASE. Each pull
        request that adds a rule makes the record again.
    fail_closed.py check --head BIN
        Run each case with HEAD and compare with the record.

The tests: harness/tests/test_r1_fail_closed.py (the scan and the record)
and crates/sqll/tests/cli.rs (each case in the 2 modes).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RECORD_FILE = ROOT / "results" / "R1" / "fail-closed.json"
KIND = "sqll-r1-fail-closed"
FORMAT = 1
BASE_COMMIT = "c652430"
# The BASE binary is a build of scripts/build-sqll at this commit of main.
# `git diff c652430 dc360b7 -- Cargo.toml Cargo.lock rust-toolchain.toml
# LICENSE crates third_party/sqlfluff scripts/build-sqll` is empty: the 2
# commits have the same build inputs.
BUILT_AT = "dc360b7"
DOC = ROOT / "docs" / "decisions" / "r1-release.md"

# The crates that the scan reads. The CLI code and sqll_lint are the scope
# of the list; the binary and the rules also have points.
SCAN_DIRS = (
    "crates/sqll_cli/src",
    "crates/sqll_lint/src",
    "crates/sqll/src",
    "crates/sqll_rules/src",
)
ITEM = re.compile(
    r"^\s*(?:pub(?:\([a-z]+\))? )?"
    r"(?:(?:const )?fn|const|static|enum|macro_rules!|impl(?:<[^>]*>)?) "
    r"(?:[\w:<>']+ for )?(\w+)"
)
SITE = re.compile(r"\bUnsupported\b|(?<![\w.])unsupported\(|\bnot_yet(?:_verbosity)?\(")
# The definitions of the helper functions are not sites.
HELPER = re.compile(
    r"^\s*(?:pub )?(?:const )?fn (?:unsupported|not_yet|not_yet_verbosity)\("
)
MODE = re.compile(r"\bMode::(?:Strict|Default)\b")


def code_lines(path: Path):
    """The lines of a Rust file before its test module, with no comment
    line: (item name, line)."""
    item = ""
    for line in path.read_text("utf8").splitlines():
        text = line.strip()
        if text.startswith("#[cfg(test)]"):
            break
        if text.startswith("//"):
            continue
        m = ITEM.match(line)
        if m and not HELPER.match(line):
            item = m.group(1)
        yield item, line


def scan(root: Path = ROOT) -> dict:
    """Each fail-closed site of the code: {"<file>:<item>": count}."""
    out = {}
    for folder in SCAN_DIRS:
        for path in sorted((root / folder).rglob("*.rs")):
            rel = path.relative_to(root).as_posix()
            for item, line in code_lines(path):
                if HELPER.match(line) or "let unsupported = |" in line:
                    continue
                n = len(SITE.findall(line))
                if n:
                    key = f"{rel}:{item}"
                    out[key] = out.get(key, 0) + n
    return out


def scan_modes(root: Path = ROOT) -> dict:
    """Each place that reads the mode: {"<file>:<item>": count}."""
    out = {}
    for folder in SCAN_DIRS:
        for path in sorted((root / folder).rglob("*.rs")):
            rel = path.relative_to(root).as_posix()
            for item, line in code_lines(path):
                n = len(MODE.findall(line))
                if n:
                    key = f"{rel}:{item}"
                    out[key] = out.get(key, 0) + n
    return out


CFG = "[sqlfluff]\ndialect = ansi\n"
A = "SELECT a from b\n"
RULES = ["--rules", "CP01,CP03,CP04"]
BASE = {".sqlfluff": CFG, "a.sql": A}
JINJA = {
    ".sqlfluff": CFG,
    "a.sql": A,
    "j.sql": "select {{ col }} from b\n",
    "e.sql": "",
}
PROJECT = "SELECT a, B.c as d from Tbl as B\nwhere a = NULL and b = True\n"


def cfg(extra: str, **files) -> dict:
    return {".sqlfluff": CFG + extra, "a.sql": A, **files}


def case(name, args, files=None, *, cwd=".", stdin=None, raw=False) -> dict:
    """A case. With raw, "%FF" in a path, an argument, or a file is the
    byte 0xFF (not UTF-8)."""
    return {
        "name": name,
        "files": BASE if files is None else files,
        "cwd": cwd,
        "args": args,
        "stdin": stdin,
        "raw": raw,
    }


ERROR = "error"
NOT_CHECKED = "not checked"
WARNING = "warning"
NONE = "none"

CLASSES = {
    ERROR: "The 2 modes: `Error: unsupported: ...` on stderr and exit code 2.",
    NOT_CHECKED: (
        "Strict mode: `Error: unsupported: ...` and exit code 2. Default mode: sqll "
        "does not check the rule, names it on stderr (`sqll: not checked: ...`) and "
        "in the key `rules_not_checked`, and continues (exit code 0 or 1)."
    ),
    WARNING: (
        "Strict mode: `Error: unsupported: ...` and exit code 2. Default mode: one "
        "line `sqll: warning: ...` on stderr, and sqll continues (exit code 0 or 1)."
    ),
    NONE: "No fail-closed point: the 2 modes give the same output.",
}


def point(pid, what, klass, sites, cases, *, message="", note="", no_case=""):
    return {
        "id": pid,
        "what": what,
        "class": klass,
        "sites": sites,
        "message": message,
        "note": note,
        "no_case": no_case,
        "cases": cases,
    }


CLI = "crates/sqll_cli/src"
LINT = "crates/sqll_lint/src"

POINTS = [
    point(
        "rule-not-in-sqll",
        "A selected rule that sqll does not have",
        NOT_CHECKED,
        [f"{LINT}/registry.rs:select", f"{CLI}/info.rs:rules_command"],
        [
            case("lint, default rules", ["lint", "a.sql"]),
            case("fix, default rules", ["fix", "a.sql"]),
            case("rules, default rules", ["rules"]),
            case("lint stdin, default rules", ["lint", "-"], stdin=A),
            case("fix stdin, default rules", ["fix", "-"], stdin=A),
            case("lint json, default rules", ["lint", "-f", "json", "a.sql"]),
            case("lint yaml, default rules", ["lint", "-f", "yaml", "a.sql"]),
            case(
                "lint github-annotation, default rules",
                ["lint", "-f", "github-annotation", "a.sql"],
            ),
            case(
                "lint github-annotation-native, default rules",
                ["lint", "-f", "github-annotation-native", "a.sql"],
            ),
            case("lint none, default rules", ["lint", "-f", "none", "a.sql"]),
            case(
                "lint, one rule not in sqll", ["lint", "--rules", "CP01,LT01", "a.sql"]
            ),
            case("lint, only a rule not in sqll", ["lint", "--rules", "LT01", "a.sql"]),
            case("rules, only a rule not in sqll", ["rules"], cfg("rules = LT01\n")),
            case("rules, one rule not in sqll", ["rules"], cfg("rules = CP01,LT01\n")),
            case(
                "lint yaml, default rules and ignore_words_regex",
                ["lint", "-f", "yaml", "a.sql"],
                cfg(
                    "[sqlfluff:rules:capitalisation.keywords]\nignore_words_regex = ^sel\n"
                ),
            ),
            case(
                "lint, a group",
                ["lint", "--rules", "core", "-f", "json", "a.sql"],
            ),
            case(
                "lint json, 2 configs select other rules",
                ["lint", "-f", "json", "."],
                {
                    ".sqlfluff": CFG + "rules = CP01,LT01\n",
                    "a.sql": A,
                    "d/.sqlfluff": "[sqlfluff]\nrules = CP01,AL01,LT02\n",
                    "d/b.sql": A,
                    "e/.sqlfluff": "[sqlfluff]\nrules = CP01\n",
                    "e/c.sql": A,
                },
            ),
            case(
                "lint github-annotation-native, 2 configs select other rules",
                ["lint", "-f", "github-annotation-native", "."],
                {
                    ".sqlfluff": CFG + "rules = CP01,LT01\n",
                    "a.sql": A,
                    "d/.sqlfluff": "[sqlfluff]\nrules = CP01,AL01,LT02\n",
                    "d/b.sql": A,
                },
            ),
            case(
                "lint, the sample of the pull request",
                ["lint", "a.sql"],
                {".sqlfluff": CFG, "a.sql": PROJECT},
            ),
            case(
                "fix, the sample of the pull request",
                ["fix", "a.sql"],
                {".sqlfluff": CFG, "a.sql": PROJECT},
            ),
        ],
        message="unsupported: rules ",
        note="Item 3 of the design record gives the text of the lines.",
    ),
    point(
        "rule-config",
        "A rule that sqll has, with a config that sqll cannot use "
        "(`ignore_words_regex`; a list or a section as the value of a rule setting)",
        NOT_CHECKED,
        [
            f"{LINT}/registry.rs:select_lenient",
            f"{LINT}/config.rs:get_str",
            "crates/sqll_rules/src/capitalisation.rs:settings",
        ],
        [
            case(
                "lint, ignore_words_regex",
                ["lint", *RULES, "a.sql"],
                cfg(
                    "[sqlfluff:rules:capitalisation.keywords]\nignore_words_regex = ^sel\n"
                ),
            ),
            case(
                "fix, ignore_words_regex",
                ["fix", *RULES, "a.sql"],
                cfg(
                    "[sqlfluff:rules:capitalisation.keywords]\nignore_words_regex = ^sel\n"
                ),
            ),
            case(
                "rules, ignore_words_regex",
                ["rules"],
                cfg(
                    "rules = CP01,CP03\n"
                    "[sqlfluff:rules:capitalisation.keywords]\nignore_words_regex = ^sel\n"
                ),
            ),
            case(
                "lint json, ignore_words_regex",
                ["lint", *RULES, "-f", "json", "a.sql"],
                cfg(
                    "[sqlfluff:rules:capitalisation.keywords]\nignore_words_regex = ^sel\n"
                ),
            ),
            case(
                "lint, a list as a rule setting",
                ["lint", *RULES, "a.sql"],
                {
                    "pyproject.toml": '[tool.sqlfluff.core]\ndialect = "ansi"\n'
                    '[tool.sqlfluff.rules.capitalisation.keywords]\nignore_words = ["a", "b"]\n',
                    "a.sql": A,
                },
            ),
        ],
        message="unsupported: setting ignore_words",
    ),
    point(
        "processes",
        "More than 1 process (`core:processes`, `-p`, `--processes`): only speed",
        WARNING,
        [f"{CLI}/strict.rs:speed_or_verbosity"],
        [
            case(
                "lint, processes = 2",
                ["lint", "a.sql", "b.sql"],
                cfg("processes = 2\nrules = CP01\n", **{"b.sql": A}),
            ),
            case(
                "fix, processes = 2",
                ["fix", "a.sql", "b.sql"],
                cfg("processes = 2\nrules = CP01\n", **{"b.sql": A}),
            ),
            case(
                "lint, -p 2",
                ["lint", *RULES, "-p", "2", "a.sql", "b.sql"],
                cfg("", **{"b.sql": A}),
            ),
            case(
                "lint, --processes 0",
                ["lint", *RULES, "--processes", "0", "a.sql", "b.sql"],
                cfg("", **{"b.sql": A}),
            ),
        ],
        message=" processes. sqll lints one file at a time (processes 1).",
        note="One file or processes 1: no point, as on main.",
    ),
    point(
        "verbose-option",
        "The options `-v` and `--verbose` of lint and fix: only verbosity",
        WARNING,
        [f"{CLI}/lint/mod.rs:common_opts", f"{CLI}/args.rs:not_supported"],
        [
            case("lint, -v", ["lint", *RULES, "-v", "a.sql"]),
            case("lint, -vv", ["lint", *RULES, "-vv", "a.sql"]),
            case("fix, --verbose", ["fix", *RULES, "--verbose", "a.sql"]),
        ],
        message="sqll does not have this option of sqlfluff yet (S7).",
        note="With one more option that sqll does not have (for example `--bench`), "
        "that option is the error in the default mode.",
    ),
    point(
        "verbose-setting",
        "`core:verbose` for lint and fix: only verbosity",
        WARNING,
        [f"{CLI}/strict.rs:speed_or_verbosity"],
        [
            case("lint, verbose = 2", ["lint", *RULES, "a.sql"], cfg("verbose = 2\n")),
            case("fix, verbose = 1", ["fix", *RULES, "a.sql"], cfg("verbose = 1\n")),
            case(
                "lint stdin, verbose = 2",
                ["lint", *RULES, "-"],
                cfg("verbose = 2\n"),
                stdin=A,
            ),
        ],
        message="sqll lint and fix write no verbose output (verbose 0 only).",
        note="`sqll parse` with `core:verbose`: the point `config-setting`.",
    ),
    point(
        "option",
        "An option of sqlfluff that sqll does not have yet (`--bench`, `--logger`, "
        "`--library-path`, `--stdin-filename`, `--persist-timing`, `--recursion-limit`, "
        "`--version`, `--show-lint-violations`)",
        ERROR,
        [
            f"{CLI}/args.rs:not_supported",
            f"{CLI}/lint/mod.rs:common_opts",
            f"{CLI}/lint/mod.rs:FIX_OPTS",
            f"{CLI}/info.rs:OPTS",
        ],
        [
            case("lint, --bench", ["lint", *RULES, "--bench", "a.sql"]),
            case("lint, --logger", ["lint", *RULES, "--logger", "lexer", "a.sql"]),
            case(
                "lint, --library-path", ["lint", *RULES, "--library-path", "x", "a.sql"]
            ),
            case(
                "lint, --stdin-filename",
                ["lint", *RULES, "--stdin-filename", "x.sql", "-"],
                stdin=A,
            ),
            case(
                "lint, --persist-timing",
                ["lint", *RULES, "--persist-timing", "t.csv", "a.sql"],
            ),
            case(
                "lint, --recursion-limit",
                ["lint", *RULES, "--recursion-limit", "100", "a.sql"],
            ),
            case("lint, --version", ["lint", "--version"]),
            case(
                "fix, --show-lint-violations",
                ["fix", *RULES, "--show-lint-violations", "a.sql"],
            ),
            case("rules, --version", ["rules", "--version"]),
            case("dialects, --version", ["dialects", "--version"]),
        ],
        message="sqll does not have this option of sqlfluff yet (S7).",
    ),
    point(
        "format",
        "The lint formats `sarif` and `gitlab`",
        ERROR,
        [f"{CLI}/lint/mod.rs:lint_command"],
        [
            case("lint, sarif", ["lint", *RULES, "-f", "sarif", "a.sql"]),
            case("lint, gitlab", ["lint", *RULES, "-f", "gitlab", "a.sql"]),
        ],
        message="sqll lint does not have this format yet (S7).",
    ),
    point(
        "processes-not-int",
        "`core:processes` that is not an int",
        ERROR,
        [f"{CLI}/lint/mod.rs:check_processes"],
        [
            case(
                "lint, processes = abc",
                ["lint", *RULES, "a.sql", "b.sql"],
                cfg("processes = abc\n", **{"b.sql": A}),
            )
        ],
        message="sqll reads only an int.",
    ),
    point(
        "config-setting",
        "A setting or a config value that sqll_config does not read (for example "
        "`encoding`, `recursion_limit`, `library_path`, a TOML date, a "
        "working folder that is not UTF-8; `core:verbose` for `sqll parse`)",
        ERROR,
        [
            f"{CLI}/info.rs:config_error",
            f"{CLI}/lint/file.rs:config_error",
            f"{CLI}/lint/mod.rs:setup",
            f"{CLI}/parse/config.rs:config_error",
            f"{LINT}/lib.rs:from",
        ],
        [
            case(
                "lint, encoding", ["lint", *RULES, "a.sql"], cfg("encoding = latin-1\n")
            ),
            case(
                "fix, encoding", ["fix", *RULES, "a.sql"], cfg("encoding = latin-1\n")
            ),
            case("parse, encoding", ["parse", "a.sql"], cfg("encoding = latin-1\n")),
            case(
                "lint, recursion_limit",
                ["lint", *RULES, "a.sql"],
                cfg("recursion_limit = 100\n"),
            ),
            case(
                "lint, library_path",
                ["lint", *RULES, "a.sql"],
                cfg("library_path = x\n"),
            ),
            case("parse, verbose", ["parse", "a.sql"], cfg("verbose = 2\n")),
            case(
                "lint, a TOML date",
                ["lint", *RULES, "a.sql"],
                {
                    "pyproject.toml": '[tool.sqlfluff.core]\ndialect = "ansi"\nx = 2026-01-01\n',
                    "a.sql": A,
                },
            ),
            case(
                "rules, a TOML date",
                ["rules"],
                {
                    "pyproject.toml": '[tool.sqlfluff.core]\ndialect = "ansi"\nx = 2026-01-01\n'
                },
            ),
            case(
                "dialects, a TOML date",
                ["dialects"],
                {
                    "pyproject.toml": '[tool.sqlfluff.core]\ndialect = "ansi"\nx = 2026-01-01\n'
                },
            ),
            case(
                "parse, a TOML date",
                ["parse", "a.sql"],
                {
                    "pyproject.toml": '[tool.sqlfluff.core]\ndialect = "ansi"\nx = 2026-01-01\n',
                    "a.sql": A,
                },
            ),
            case(
                "lint, a working folder that is not UTF-8",
                ["lint", *RULES, "a.sql"],
                {".sqlfluff": CFG, "d%FF/a.sql": A},
                cwd="d%FF",
                raw=True,
            ),
        ],
        message="unsupported: ",
        note="The points of sqll_config have their tests in that crate. They do not read the mode.",
    ),
    point(
        "templater",
        "The templaters placeholder and python",
        ERROR,
        [f"{CLI}/parse/config.rs:check_templater"],
        [
            case(
                "lint, placeholder",
                ["lint", *RULES, "--templater", "placeholder", "a.sql"],
            ),
            case("lint, python", ["lint", *RULES, "--templater", "python", "a.sql"]),
            case(
                "fix, placeholder",
                ["fix", *RULES, "--templater", "placeholder", "a.sql"],
            ),
            case("parse, python", ["parse", "--templater", "python", "a.sql"]),
        ],
        message="unsupported: setting core:templater = ",
        note="The task of the per-file skips makes it a skip of the file in the default mode (reason `templater`).",
    ),
    point(
        "jinja",
        "The templater jinja for a file with a Jinja tag or an empty file",
        ERROR,
        [f"{CLI}/lint/file.rs:parse", f"{LINT}/linter.rs:parse"],
        [
            case("lint, a Jinja tag", ["lint", *RULES, "j.sql"], JINJA),
            case("fix, a Jinja tag", ["fix", *RULES, "j.sql"], JINJA),
            case("lint, an empty file", ["lint", *RULES, "e.sql"], JINJA),
            case("parse, a Jinja tag", ["parse", "j.sql"], JINJA),
            case(
                "lint, a Jinja tag after a file",
                ["lint", *RULES, "a.sql", "j.sql"],
                JINJA,
            ),
        ],
        message="unsupported: templater jinja for an empty file or a file with a Jinja tag",
        note="The task of the per-file skips makes it a skip of the file in the default mode (reason `jinja`; an empty file is linted).",
    ),
    point(
        "noqa",
        "A `noqa` comment",
        ERROR,
        [f"{LINT}/linter.rs:check_noqa", f"{CLI}/lint/file.rs:lint_error"],
        [
            case(
                "lint, noqa",
                ["lint", *RULES, "n.sql"],
                cfg("", **{"n.sql": "select a from b -- noqa\n"}),
            ),
            case(
                "fix, noqa",
                ["fix", *RULES, "n.sql"],
                cfg("", **{"n.sql": "select a from b -- noqa\n"}),
            ),
            case(
                "lint, noqa after a file",
                ["lint", *RULES, "a.sql", "n.sql"],
                cfg("", **{"n.sql": "select a from b -- noqa\n"}),
            ),
        ],
        message="unsupported: a noqa comment at line 1",
        note="The task of the per-file skips makes it a skip of the file in the default mode (reason `noqa`).",
    ),
    point(
        "inline-config",
        "An in-file config line (`-- sqlfluff:`)",
        ERROR,
        [f"{CLI}/lint/file.rs:lint_text"],
        [
            case(
                "lint, an in-file config line",
                ["lint", *RULES, "c.sql"],
                cfg("", **{"c.sql": "-- sqlfluff:dialect:ansi\nselect a from b\n"}),
            ),
            case(
                "fix, an in-file config line",
                ["fix", *RULES, "c.sql"],
                cfg("", **{"c.sql": "-- sqlfluff:dialect:ansi\nselect a from b\n"}),
            ),
        ],
        message="unsupported: an in-file config line",
        note="The task of the per-file skips makes it a skip of the file in the default mode (reason `inline-config`).",
    ),
    point(
        "char-limit",
        "`large_file_skip_char_limit` (the old name of the byte limit)",
        ERROR,
        [f"{CLI}/lint/file.rs:lint_text"],
        [
            case(
                "lint, large_file_skip_char_limit",
                ["lint", *RULES, "a.sql"],
                cfg("large_file_skip_char_limit = 10\n"),
            )
        ],
        message="large_file_skip_char_limit",
    ),
    point(
        "parse-error-no-position",
        "A parse error with no position (for example a bracket that does not close)",
        ERROR,
        [f"{CLI}/lint/file.rs:lint_text"],
        [
            case(
                "lint, a bracket that does not close",
                ["lint", *RULES, "p.sql"],
                cfg("", **{"p.sql": "select (a from b\n"}),
            )
        ],
        message="unsupported: ",
        note="The task of the per-file skips makes it a skip of the file in the default mode (reason `unsupported`).",
    ),
    point(
        "fix-even-unparsable",
        "`core:fix_even_unparsable`",
        ERROR,
        [f"{LINT}/config.rs:from_config"],
        [
            case(
                "fix, fix_even_unparsable",
                ["fix", *RULES, "a.sql"],
                cfg("fix_even_unparsable = True\n"),
            ),
            case(
                "lint, fix_even_unparsable",
                ["lint", *RULES, "a.sql"],
                cfg("fix_even_unparsable = True\n"),
            ),
        ],
        message="sqll does not fix a file with unparsable sections",
    ),
    point(
        "runaway-limit",
        "`core:runaway_limit` that is not an int",
        ERROR,
        [f"{LINT}/config.rs:from_config"],
        [],
        message="unsupported: setting runaway_limit",
        no_case="The config load of sqll_config refuses the value first (a config error of "
        "sqlfluff, exit code 2 in the 2 modes); the case `lint, runaway_limit` of the "
        "class none shows it.",
    ),
    point(
        "ignore-files",
        "`.sqlfluffignore` files and `ignore_paths`",
        ERROR,
        [f"{CLI}/lint/files.rs:ignore_error"],
        [
            case(
                "lint, .sqlfluffignore",
                ["lint", *RULES, "."],
                cfg("", **{".sqlfluffignore": "b.sql\n", "b.sql": A}),
            ),
            case(
                "lint, ignore_paths",
                ["lint", *RULES, "."],
                cfg("ignore_paths = b.sql\n"),
            ),
            case(
                "fix, .sqlfluffignore",
                ["fix", *RULES, "."],
                cfg("", **{".sqlfluffignore": "b.sql\n", "b.sql": A}),
            ),
        ],
        message="unsupported: ",
    ),
    point(
        "path-not-utf8",
        "A file name, an argument, or a working folder that is not UTF-8",
        ERROR,
        [
            f"{CLI}/lint/files.rs:walk",
            f"{CLI}/lint/mod.rs:expand_paths",
            "crates/sqll/src/main.rs:utf8_args",
        ],
        [
            case(
                "lint, a file name that is not UTF-8",
                ["lint", *RULES, "."],
                {".sqlfluff": CFG, "a.sql": A, "b%FF.sql": A},
                raw=True,
            ),
            case(
                "lint, an argument that is not UTF-8",
                ["lint", *RULES, "b%FF.sql"],
                {".sqlfluff": CFG, "b%FF.sql": A},
                raw=True,
            ),
            case(
                "lint, no path in a working folder that is not UTF-8",
                ["lint", *RULES],
                {".sqlfluff": CFG, "d%FF/a.sql": A},
                cwd="d%FF",
                raw=True,
            ),
        ],
        message="unsupported: ",
        note="For the working folder, sqll_config gives the error first (the point `config-setting`).",
    ),
    point(
        "encoding-of-file",
        "A file that is not UTF-8",
        ERROR,
        [f"{CLI}/lib.rs:read_sql"],
        [
            case(
                "lint, a file that is not UTF-8",
                ["lint", *RULES, "b.sql"],
                {".sqlfluff": CFG, "b.sql": "select '%FF' from b\n"},
                raw=True,
            ),
            case(
                "parse, a file that is not UTF-8",
                ["parse", "b.sql"],
                {".sqlfluff": CFG, "b.sql": "select '%FF' from b\n"},
                raw=True,
            ),
        ],
        message="sqll reads only UTF-8 files.",
        note="The task of the per-file skips makes it a skip of the file in the default mode (reason `unsupported`).",
    ),
    point(
        "file-4-gib",
        "A file of 4 GiB or more",
        ERROR,
        [f"{CLI}/lint/file.rs:new"],
        [],
        message="unsupported: a file of 4 GiB or more. sqll reads smaller files.",
        no_case="A case needs a file of 4 GiB. The point does not read the mode (the test of "
        "the mode sites).",
    ),
    point(
        "output-line-length",
        "`core:output_line_length` of `sqll rules` that is not an int above 25",
        ERROR,
        [f"{CLI}/info.rs:output_line_length"],
        [
            case(
                "rules, output_line_length",
                ["rules"],
                cfg("rules = CP01\noutput_line_length = 20\n"),
            )
        ],
        message="unsupported: setting core:output_line_length = 20",
    ),
    point(
        "parse-format",
        "The format `yaml` of `sqll parse`",
        ERROR,
        [f"{CLI}/parse/mod.rs:parse_args"],
        [case("parse, yaml", ["parse", "-f", "yaml", "a.sql"])],
        message="unsupported: ",
    ),
    point(
        "parse-folder",
        "A folder as the path of `sqll parse`",
        ERROR,
        [f"{CLI}/parse/config.rs:load"],
        [case("parse, a folder", ["parse", "."])],
        message="unsupported: ",
    ),
    point(
        "rule-fix-of-node",
        "A CP01 fix of a node with children (sqlfluff stops the rule with an exception)",
        ERROR,
        [
            "crates/sqll_rules/src/capitalisation.rs:handle_segment",
            f"{CLI}/lint/file.rs:lint_error",
        ],
        [],
        message="which has children (sqlfluff stops the rule with an exception)",
        no_case="No SQL text of a dialect that reaches it is known. The point does not read "
        "the mode (the test of the mode sites).",
        note="The task of the per-file skips makes it a skip of the file in the default mode (reason `unsupported`).",
    ),
    point(
        "rule-cv12-exception",
        "A CV12 fix for which sqlfluff stops the rule with an exception: the new ON "
        "expression starts or ends with a new line or a comment, an alias expression has "
        "no identifier, or a join clause has no table",
        ERROR,
        [
            "crates/sqll_rules/src/cv12.rs:exception",
            f"{CLI}/lint/file.rs:lint_error",
        ],
        [],
        message="(sqlfluff stops the rule with an exception)",
        no_case="BASE does not have CV12, so its strict output cannot be the record of a "
        "case. The tests of `crates/sqll_rules/tests/convention.rs` have SQL texts that "
        "reach it. The point does not read the mode (the test of the mode sites).",
        note="The task of the per-file skips makes it a skip of the file in the default mode (reason `unsupported`).",
    ),
    point(
        "none",
        "No fail-closed point (controls)",
        NONE,
        [],
        [
            case("lint, a violation", ["lint", *RULES, "a.sql"]),
            case("lint json, a violation", ["lint", *RULES, "-f", "json", "a.sql"]),
            case("lint yaml, a violation", ["lint", *RULES, "-f", "yaml", "a.sql"]),
            case(
                "lint github-annotation-native, a violation",
                ["lint", *RULES, "-f", "github-annotation-native", "a.sql"],
            ),
            case("fix", ["fix", *RULES, "a.sql"]),
            case("parse", ["parse", "a.sql"]),
            case("dialects", ["dialects"]),
            case("rules", ["rules"], cfg("rules = CP01,CP03,CP04\n")),
            case(
                "lint, a rule code that sqlfluff does not have",
                ["lint", "--rules", "CP01,XX99", "a.sql"],
            ),
            case(
                "lint, only a rule code that sqlfluff does not have",
                ["lint", "--rules", "XX99", "a.sql"],
            ),
            case(
                "rules, a rule code that sqlfluff does not have",
                ["rules"],
                cfg("rules = XX99\n"),
            ),
            case(
                "lint, an option that sqlfluff does not have",
                ["lint", *RULES, "--nope", "a.sql"],
            ),
            case(
                "lint, templater dbt",
                ["lint", *RULES, "a.sql"],
                cfg("templater = dbt\n"),
            ),
            case(
                "lint, runaway_limit",
                ["lint", *RULES, "a.sql"],
                cfg("runaway_limit = abc\n"),
            ),
            case(
                "lint, a nested config with verbose",
                ["lint", *RULES, "d"],
                {
                    ".sqlfluff": CFG,
                    "d/.sqlfluff": "[sqlfluff]\nverbose = 1\n",
                    "d/a.sql": A,
                },
            ),
            case(
                "lint, processes = 2 and one file",
                ["lint", "a.sql"],
                cfg("processes = 2\nrules = CP01\n"),
            ),
        ],
    ),
    point(
        "sqlfluff-refuses",
        "A value of a rule setting that sqlfluff itself refuses, with the default rules "
        "(a user error of sqlfluff, not a point of sqll)",
        NOT_CHECKED,
        [],
        [
            case(
                "lint, a bad value for a rule that sqll does not have",
                ["lint", "a.sql"],
                cfg(
                    "[sqlfluff:rules:layout.long_lines]\nignore_comment_lines = maybe\n"
                ),
            )
        ],
        message="unsupported: rules ",
        note="Default mode: the error of sqlfluff (`User Error: Invalid option ...`, exit "
        "code 2). The rule is not put in `rules_not_checked`.",
    ),
]

# The sites that are not a point: the error type and its text.
PLUMBING = {
    f"{LINT}/lib.rs:LintError": "The variant `Unsupported` of the error type.",
    f"{LINT}/lib.rs:fmt": "The text of the error (`unsupported: ...`).",
}

# Each place that reads the mode, with what it changes (item 1 of the
# design record: the default mode changes only the rule selection and a
# speed or verbosity setting; the task of the per-file skips adds them).
MODE_SITES = {
    f"{CLI}/args.rs:read_with": "A verbosity option: a warning in the default mode.",
    f"{CLI}/info.rs:rules_command": "The rule selection of `sqll rules`.",
    f"{CLI}/lint/file.rs:lint_text": "The rule selection of a file, and the lines on stderr.",
    f"{CLI}/strict.rs:speed_or_verbosity": "A speed or verbosity setting: an error or a warning.",
    f"{CLI}/strict.rs:mode_of": "The mode from `--strict` and `SQLL_STRICT`.",
}

# The C13 scenarios (results/S3b/C13-cli.json) that the default mode
# changes, with the point of each.
C13_DEFAULT = {
    "lint default rules": "rule-not-in-sqll",
    "lint a rule that sqll does not have": "rule-not-in-sqll",
    "lint a group with rules that sqll does not have": "rule-not-in-sqll",
    "fix default rules": "rule-not-in-sqll",
    "rules default": "rule-not-in-sqll",
    "rules not in sqll": "rule-not-in-sqll",
    "lint processes 2": "processes",
    "lint verbose": "verbose-option",
}


def load_oracle():
    path = ROOT / "scripts" / "s3b" / "cli_oracle.py"
    spec = importlib.util.spec_from_file_location("cli_oracle", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["cli_oracle"] = module
    spec.loader.exec_module(module)
    return module


def raw_bytes(text: str, raw: bool) -> bytes:
    data = text.encode("utf-8")
    return data.replace(b"%FF", b"\xff") if raw else data


def read_tree(root: bytes) -> dict:
    out = {}
    for folder, _, names in os.walk(root):
        for name in names:
            path = os.path.join(folder, name)
            rel = os.path.relpath(path, root)
            if rel.startswith(b"h" + os.sep.encode()):
                continue
            with open(path, "rb") as f:
                out[rel] = f.read()
    return out


def show(data: bytes, root: bytes, mask) -> str:
    """Bytes as text: the folder as <root>, each time value as 0.0, and
    each byte that is not UTF-8 as U+FFFD."""
    return mask(data.replace(root, b"<root>").decode("utf-8", errors="replace"))


COMMANDS = ("parse", "lint", "fix", "rules", "dialects")
HELP: dict = {}


def help_texts(binary: Path) -> dict:
    """The help of each command of a binary."""
    if binary not in HELP:
        HELP[binary] = {}
        for command in COMMANDS:
            proc = subprocess.run(
                [str(binary), command, "--help"],
                env={"PATH": os.environ["PATH"]},
                capture_output=True,
                check=True,
            )
            HELP[binary][command] = proc.stdout.decode("utf-8")
    return HELP[binary]


def mask_help(binary: Path, text: str) -> str:
    """A usage error has the help of its command. T3 changes the help
    (the option --strict), thus the help is a marker in a result."""
    for command, text_of in help_texts(binary).items():
        text = text.replace(text_of, f"<the help of sqll {command}>\n")
    return text


def run_case(binary: Path, c: dict, by: str, co) -> dict:
    """Run a case or a C13 scenario. `by` is "flag", "env", or "default"."""
    raw = c.get("raw", False)
    with tempfile.TemporaryDirectory(prefix="sqll-r1-") as tmp:
        root = os.fsencode(str(Path(tmp).resolve()))
        os.makedirs(os.path.join(root, b"h"))
        for rel, content in c["files"].items():
            path = os.path.join(root, raw_bytes(rel, raw))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(raw_bytes(content, raw))
        cwd = os.path.normpath(os.path.join(root, raw_bytes(c["cwd"], raw)))
        os.makedirs(cwd, exist_ok=True)
        before = read_tree(root)
        env = {
            "PATH": os.environ["PATH"],
            "HOME": os.fsdecode(os.path.join(root, b"h")),
        }
        args = list(c["args"])
        if by == "flag":
            args.insert(1, "--strict")
        elif by == "env":
            env["SQLL_STRICT"] = "1"
        argv = [os.fsencode(str(binary))] + [raw_bytes(a, raw) for a in args]
        if c.get("tty") is not None:
            code, out, err = co.run_tty(argv, cwd, env, c["tty"])
            out, err = out.encode(), err.encode()
        else:
            proc = subprocess.run(
                argv,
                cwd=cwd,
                env=env,
                input=(c["stdin"] or "").encode(),
                capture_output=True,
                check=False,
                timeout=300,
            )
            code, out, err = proc.returncode, proc.stdout, proc.stderr
        after = read_tree(root)
        changed = {
            os.fsdecode(k).replace("\udcff", "%FF"): show(v, root, co.mask_timings)
            for k, v in sorted(after.items())
            if before.get(k) != v
        }
        return {
            "exit_code": code,
            "stdout": show(out, root, co.mask_timings),
            "stderr": mask_help(binary, show(err, root, lambda t: t)),
            "after": changed,
        }


def class_problems(p: dict, c: dict, strict: dict, default: dict) -> list[str]:
    """The problems of a case against the class of its point."""
    out = []
    name = f"{p['id']}: {c['name']}"
    klass = p["class"]
    if klass == NONE:
        if default != strict:
            out.append(f"{name}: the modes differ")
        if "unsupported: " in strict["stderr"]:
            out.append(f"{name}: a fail-closed message")
        return out
    if strict["exit_code"] != 2 or "Error: unsupported: " not in strict["stderr"]:
        out.append(f"{name}: the strict mode must fail closed: {strict}")
    if p["message"] not in strict["stderr"]:
        out.append(f"{name}: no {p['message']!r} in {strict['stderr']!r}")
    if strict["after"]:
        out.append(f"{name}: the strict mode changed a file")
    if klass == ERROR:
        if default != strict:
            out.append(f"{name}: the default mode differs: {default}")
        return out
    if p["id"] == "sqlfluff-refuses":
        if default["exit_code"] != 2 or "User Error: " not in default["stderr"]:
            out.append(
                f"{name}: the default mode must give the sqlfluff error: {default}"
            )
        if "not checked" in default["stderr"]:
            out.append(f"{name}: a not-checked line")
        return out
    marker = "sqll: not checked: " if klass == NOT_CHECKED else "sqll: warning: "
    if default["exit_code"] not in (0, 1):
        out.append(f"{name}: the default mode must continue: {default}")
    lines = default["stderr"].splitlines()
    if not any(line.startswith(marker) for line in lines):
        out.append(f"{name}: no {marker!r} line: {default['stderr']!r}")
    if (
        "unsupported: " in default["stderr"].replace("(setting ", "(")
        and klass == WARNING
    ):
        out.append(f"{name}: a fail-closed message in the default mode")
    if any(line.startswith("Error: ") for line in lines):
        out.append(f"{name}: an error in the default mode: {default['stderr']!r}")
    return out


def run_modes(binary: Path, c: dict, co) -> tuple[dict, dict, dict]:
    return tuple(run_case(binary, c, by, co) for by in ("flag", "env", "default"))


# A list of the rules that sqll does not have, in the strict error of the
# rule selection (crates/sqll_lint/src/registry.rs, select).
RULE_LIST = re.compile(
    r"(?<=unsupported: rules )[A-Z]{2}\d\d(?:, [A-Z]{2}\d\d)*"
    r"(?=: sqll does not have them yet \(S5\))"
)


def rules_not_in(binary: Path, co) -> list[str]:
    """The rules of sqlfluff that a binary does not have: the list of the
    strict error of `sqll rules` with the default config."""
    result = run_case(binary, case("rules", ["rules"]), "flag", co)
    lists = RULE_LIST.findall(result["stderr"])
    if result["exit_code"] != 2 or len(lists) != 1:
        raise SystemExit(f"fail_closed: {binary}: no list of rules: {result}")
    return lists[0].split(", ")


def less_rules(result: dict, codes: list[str]) -> dict:
    """A strict result of BASE, with `codes` removed from each list of the
    rules that sqll does not have. A list that becomes empty is not a
    result that HEAD can give: the case must change."""

    def less(m: re.Match) -> str:
        return ", ".join(c for c in m.group(0).split(", ") if c not in codes)

    return {**result, "stderr": RULE_LIST.sub(less, result["stderr"])}


def build_info(binary: Path) -> dict:
    """The sha256 of a binary, and the tables of its build record
    (scripts/build-sqll)."""
    import hashlib

    out = {"sha256": hashlib.sha256(binary.read_bytes()).hexdigest()}
    for info in (binary.parent.parent / "build.json", binary.parent / "build.json"):
        if info.is_file():
            build = json.loads(info.read_text("utf8"))
            out["manifest_sha256"] = build["manifest_sha256"]
            out["sqlfluff"] = build["sqlfluff"]
            break
    return out


def record(base: Path, head: Path) -> int:
    co = load_oracle()
    problems = []
    not_in_base, not_in_head = rules_not_in(base, co), rules_not_in(head, co)
    after = [c for c in not_in_base if c not in not_in_head]
    if not set(not_in_head) <= set(not_in_base):
        problems.append(f"BASE has rules that HEAD does not have: {not_in_head}")
    points = []
    n_cases = 0
    for p in POINTS:
        cases = []
        for c in p["cases"]:
            n_cases += 1
            name = f"{p['id']}: {c['name']}"
            b_flag, b_env, b_default = run_modes(base, c, co)
            h_flag, h_env, h_default = run_modes(head, c, co)
            if b_flag != b_env:
                problems.append(f"{name}: BASE: --strict and SQLL_STRICT=1 differ")
            if b_default != b_flag:
                problems.append(f"{name}: BASE: the default mode differs (T2)")
            b_flag = less_rules(b_flag, after)
            for by, got in (("--strict", h_flag), ("SQLL_STRICT=1", h_env)):
                if got != b_flag:
                    problems.append(
                        f"{name}: HEAD {by} is not BASE:\n  got  {got}\n  want {b_flag}"
                    )
            problems += class_problems(p, c, h_flag, h_default)
            cases.append(
                {
                    **c,
                    "strict": b_flag,
                    "default": "strict" if h_default == h_flag else h_default,
                }
            )
        points.append({**p, "cases": cases})
    c13 = json.loads((ROOT / "results" / "S3b" / "C13-cli.json").read_text("utf8"))
    scenarios = []
    equal = 0
    for s in c13["scenarios"]:
        b_flag, b_env, b_default = run_modes(base, s, co)
        h_flag, h_env, h_default = run_modes(head, s, co)
        name = f"C13: {s['name']}"
        if not (b_flag == b_env == b_default):
            problems.append(f"{name}: BASE: the 3 runs differ")
        b_flag = less_rules(b_flag, after)
        if h_flag == b_flag and h_env == b_flag:
            equal += 1
        else:
            problems.append(
                f"{name}: HEAD strict is not BASE:\n  got  {h_flag}\n  want {b_flag}"
            )
        changed = h_default != h_flag
        if changed != (s["name"] in C13_DEFAULT):
            problems.append(f"{name}: the default mode: changed {changed}")
        if s["sqll"] is not None or changed:
            scenarios.append(
                {
                    "name": s["name"],
                    "mark": s["sqll"],
                    "point": C13_DEFAULT.get(s["name"]),
                    "strict": b_flag,
                    "default": h_default if changed else "strict",
                }
            )
    data = {
        "kind": KIND,
        "format": FORMAT,
        "command": "uv run --frozen --project harness python scripts/release/fail_closed.py "
        "record --base BASE --head HEAD",
        "base": {
            "commit": BASE_COMMIT,
            "built_at": BUILT_AT,
            "build": build_info(base),
        },
        "strict": "The strict result of each case and of each C13 scenario is the output of "
        "the BASE binary with --strict; SQLL_STRICT=1 and (on BASE) no option gave the same "
        "bytes. The HEAD binary gave the same bytes in the strict mode. One difference: "
        "HEAD has the rules of rules_after_base, and BASE does not have them. Their codes "
        "are not in the lists of the rules that sqll does not have.",
        "rules_after_base": after,
        "classes": CLASSES,
        "sites": scan(),
        "plumbing": PLUMBING,
        "mode_sites": MODE_SITES,
        "points": points,
        "cases": n_cases,
        "c13": {
            "record": "results/S3b/C13-cli.json",
            "count": len(c13["scenarios"]),
            "strict_equal_to_base": equal,
            "default": C13_DEFAULT,
            "scenarios": scenarios,
        },
    }
    for line in problems:
        print(f"fail_closed: {line}", file=sys.stderr)
    if problems:
        return 1
    RECORD_FILE.parent.mkdir(parents=True, exist_ok=True)
    RECORD_FILE.write_text(dumps(data), "utf8")
    print(
        f"fail_closed: {n_cases} cases and {equal} of {len(c13['scenarios'])} C13 scenarios: "
        f"HEAD strict is BASE strict (the rules after BASE: {', '.join(after) or 'none'}); "
        f"wrote {RECORD_FILE.relative_to(ROOT)}"
    )
    return 0


def dumps(data: dict) -> str:
    return json.dumps(data, indent=1, ensure_ascii=False) + "\n"


def check(head: Path) -> int:
    """Run each case and each recorded C13 scenario with HEAD: the record."""
    co = load_oracle()
    rec = json.loads(RECORD_FILE.read_text("utf8"))
    problems = []
    n = 0
    items = [
        (f"{p['id']}: {c['name']}", c, c) for p in rec["points"] for c in p["cases"]
    ]
    c13 = json.loads((ROOT / "results" / "S3b" / "C13-cli.json").read_text("utf8"))
    by_name = {s["name"]: s for s in c13["scenarios"]}
    items += [
        (f"C13: {s['name']}", by_name[s["name"]], s) for s in rec["c13"]["scenarios"]
    ]
    for name, c, want in items:
        n += 1
        flag, env, default = run_modes(head, c, co)
        want_default = (
            want["strict"] if want["default"] == "strict" else want["default"]
        )
        for what, got, exp in (
            ("--strict", flag, want["strict"]),
            ("SQLL_STRICT=1", env, want["strict"]),
            ("default", default, want_default),
        ):
            if got != exp:
                problems.append(f"{name}: {what}:\n  got  {got}\n  want {exp}")
    for line in problems:
        print(f"fail_closed: {line}", file=sys.stderr)
    print(f"fail_closed: {n} cases, {len(problems)} problems")
    return 1 if problems else 0


def site_points() -> dict:
    """{"<file>:<item>": [point ids]} from POINTS."""
    out = {}
    for p in POINTS:
        for s in p["sites"]:
            out.setdefault(s, []).append(p["id"])
    return out


def table() -> str:
    """The Markdown table of the design record."""
    default_text = {
        ERROR: "The same error, exit code 2",
        NOT_CHECKED: "The rule is not checked and is named; sqll continues",
        WARNING: "A warning on stderr; sqll continues",
    }
    lines = [
        "| Point | What | Code sites | Strict mode | Default mode | Cases |",
        "|---|---|---|---|---|---|",
    ]
    for p in POINTS:
        if p["class"] == NONE:
            continue
        sites = (
            ", ".join(f"`{s.removeprefix('crates/')}`" for s in p["sites"]) or "none"
        )
        default = default_text[p["class"]]
        if p["id"] == "sqlfluff-refuses":
            default = "The user error of sqlfluff, exit code 2"
        note = f" {p['note']}" if p["note"] else ""
        cases = str(len(p["cases"])) if p["cases"] else f"0. {p['no_case']}"
        lines.append(
            f"| `{p['id']}` | {p['what']} | {sites} | Error, exit code 2 | {default}.{note} | {cases} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("sites")
    sub.add_parser("table")
    r = sub.add_parser("record")
    r.add_argument("--base", type=Path, required=True)
    r.add_argument("--head", type=Path, required=True)
    c = sub.add_parser("check")
    c.add_argument("--head", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "sites":
        points = site_points()
        for key, n in scan().items():
            print(
                f"{key}: {n}: {', '.join(points.get(key, [])) or PLUMBING.get(key, 'NOT IN THE LIST')}"
            )
        return 0
    if args.command == "table":
        sys.stdout.write(table())
        return 0
    if args.command == "record":
        return record(args.base.resolve(), args.head.resolve())
    return check(args.head.resolve())


if __name__ == "__main__":
    sys.exit(main())
