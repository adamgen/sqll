"""Run the S7 cases through a tool binary (docs/decisions/s7-tests-design.md,
"Case runner").

A cli case runs the CLI of the tool. An api case runs a simple-API function
(lint, fix) through the adapter of the tool, which runs the CLI. Thus each
case runs through a binary (G1.5). A node passes only if all its cases pass.
"""

import configparser
import contextlib
import copy
import json
import subprocess
import tempfile
import tomllib
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import tomli_w
import yaml

from ..adapters import ADAPTERS, Adapter
from ..adapters.base import EmptyHome, Unsupported, isolated_env
from ..adapters.sqlfluff import CONFIG_NAME, sqlfluff_toml
from ..adapters.sqlfluff_rs import _RUST_KEY as RUST_KEY
from ..adapters.sqlfluff_rs import (
    ARENA_WARNING,
    CONFIG_FILES,
    FALLBACK_WARNING,
    RUST_CONFIG,
    RustConfigConflict,
    RustParserNotUsed,
    user_config_folders,
)
from ..adapters.sqruff import sqruff_env
from ..cases import ERROR, FAIL, PASS, UNSUPPORTED
from ..paths import SQLFLUFF_ROOT
from .caseformat import (
    SQLFLUFF_MARK,
    TMP_MARK,
    Case,
    FileContent,
    Node,
    file_bytes,
    file_content,
    is_file_matcher,
    value_path,
)
from .suites import TOOLS

TIMEOUT_S = 600
# The simple API uses the ansi dialect if the call gives no dialect.
API_DIALECT = "ansi"
# The simple API runs all rules if the call gives no rules. "all" is the
# default of the core "rules" setting.
ALL_RULES = ["all"]
# The file name of the SQL of an api case in its temporary folder.
API_SQL_NAME = "case.sql"
# The CLI commands that read a config file (--config). The sqlfluff-rs layer
# goes to these commands.
CONFIG_COMMANDS = frozenset({"lint", "fix", "format", "parse", "render"})
# The suffixes of the default sql_file_exts of sqlfluff (.sql, .sql.j2, .dml,
# .ddl).
SQL_SUFFIXES = frozenset({".sql", ".j2", ".dml", ".ddl"})
# sqlfluff reads the value of a config key that ends with one of these as a
# path from the folder of its config file (sqlfluff.core.config.file,
# RESOLVE_PATH_SUFFIXES; each key of COMMA_SEPARATED_PATH_KEYS ends with
# "_path" too). A copy of the file in another folder gives another path.
PATH_KEY_SUFFIXES = ("_path", "_dir")
REASON_LIMIT = 400


@dataclass
class CaseOutcome:
    name: str
    status: str
    reason: str = ""


@dataclass
class NodeOutcome:
    """The result of one node for one tool: pass only if each case passes;
    error if a case has an error; else fail."""

    id: str
    tool: str
    cases: list[CaseOutcome] = field(default_factory=list)

    @property
    def status(self) -> str:
        statuses = {c.status for c in self.cases}
        if statuses == {PASS}:
            return PASS
        return ERROR if ERROR in statuses else FAIL


class CheckFailed(Exception):
    """The output of a case does not agree with its checks."""


# T21: the files that sqlfluff reads in a folder as config or ignore files.
OUTER_FILES = (*CONFIG_FILES, ".sqlfluffignore")


class OuterConfig(RuntimeError):
    """A folder above the temporary folder of a case in the sqlfluff root has
    a config or ignore file (T21)."""


def outer_config_files(folder: Path) -> list[Path]:
    """The config and ignore files of the folders above a folder (each
    parent, to the root of the file system). For a path in a temporary
    folder and the working folder in the sqlfluff root, sqlfluff reads the
    config files of each folder from their common folder (the root of the
    file system) to the path, so such a file changes the run of a case.
    sqlfluff reads the parents of the path as given, so the parents of the
    path as given and of the resolved path are examined (a link in the path
    gives 2 sets of parents)."""
    parents: dict[Path, None] = {}
    for path in (folder.absolute(), folder.resolve()):
        parents.update(dict.fromkeys(path.parents))
    found = []
    for parent in parents:
        found += [parent / n for n in OUTER_FILES if (parent / n).is_file()]
    return found


# Check evaluation. Each function returns the list of failed checks.


def _short(value: Any) -> str:
    text = repr(value)
    return text if len(text) <= 80 else text[:77] + "..."


def python_text(text: str) -> str:
    """The text of a file as Python open() in text mode reads it (universal
    newlines: "\r\n" and "\r" are "\n"). A source test reads a file so,
    but reads the stdout of CliRunner with no change."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def match_text(
    where: str, text: str, matcher: dict[str, Any], *, is_file: bool = False
) -> list[str]:
    """The failed checks of a text matcher. With is_file, `lines` counts the
    lines of the text as Python open() in text mode reads the file
    (python_text); each other check reads the text as it is."""
    out = []
    if "equals" in matcher and text != matcher["equals"]:
        out.append(f"{where}.equals: the text is {_short(text)}")
    if "startswith" in matcher and not text.startswith(matcher["startswith"]):
        out.append(f"{where}.startswith: the text starts with {_short(text[:80])}")
    for i, part in enumerate(matcher.get("contains", [])):
        if part not in text:
            out.append(f"{where}.contains[{i}]: {_short(part)} is not in the text")
    for i, part in enumerate(matcher.get("not_contains", [])):
        if part in text:
            out.append(f"{where}.not_contains[{i}]: {_short(part)} is in the text")
    if "json" in matcher:
        try:
            value = json.loads(text)
        except ValueError:
            out.append(f"{where}.json: the text is not JSON")
        else:
            if value != matcher["json"]:
                out.append(f"{where}.json: the value is {_short(value)}")
    if "parsed" in matcher:
        try:
            parsed_length(text, matcher["parsed"])
        except CheckFailed as exc:
            out.append(f"{where}.parsed: {exc}")
    if "lines" in matcher:
        count = len((python_text(text) if is_file else text).split("\n"))
        if count != matcher["lines"]:
            out.append(f"{where}.lines: the text has {count} lines")
    return out


def parsed_length(text: str, matcher: dict[str, Any]) -> None:
    """The structural matcher (T21). It does what these Python statements of
    a source test do, and fails where they raise or the assert fails:
    value = json.loads(text) (or yaml.safe_load(text)); then, for the path
    "[*].file", values = [r["file"] for r in value]; with distinct, the set
    of the values; assert len(...) == length. With no [*] in the path, the
    length is that of the value at the path (len(value["runs"])). Each step
    is the Python operation, so a key that is not there, an item that is not
    a mapping, or an unhashable value of a distinct set fails the check."""
    if matcher["format"] == "json":
        try:
            value = json.loads(text)
        except ValueError as exc:
            raise CheckFailed("the text is not JSON") from exc
    else:
        try:
            value = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise CheckFailed("the text is not YAML") from exc
    values = [value]
    each = False
    for kind, arg in value_path(matcher.get("path", "")):
        out: list[Any] = []
        for item in values:
            try:
                out += list(item) if kind == "each" else [item[arg]]
            except (KeyError, IndexError, TypeError) as exc:
                step = "[*]" if kind == "each" else f"[{arg!r}]"
                raise CheckFailed(
                    f"{step} of {_short(item)}: {type(exc).__name__}"
                ) from exc
        values = out
        each = each or kind == "each"
    try:
        if not each:
            length = len(values[0])
        elif matcher.get("distinct", False):
            length = len(set(values))
        else:
            length = len(values)
    except TypeError as exc:
        raise CheckFailed(f"no length: {exc}") from exc
    if length != matcher["length"]:
        raise CheckFailed(f"the length is {length}, not {matcher['length']}")


def _value_matches(actual: Any, want: Any) -> bool:
    if isinstance(want, dict):
        return isinstance(actual, str) and want["contains"] in actual
    return actual == want and type(actual) is type(want)


def _violation_matches(violation: dict[str, Any], want: dict[str, Any]) -> bool:
    return all(
        key in violation and _value_matches(violation[key], value)
        for key, value in want.items()
    )


def check_violations(
    where: str, violations: list[dict[str, Any]], check: dict[str, Any]
) -> list[str]:
    """One violation check: select the violations, then count or compare
    them. records describe all selected violations, in order."""
    select = check.get("select", {})
    chosen = [v for v in violations if _violation_matches(v, select)]
    out = []
    if "count" in check and len(chosen) != check["count"]:
        out.append(f"{where}.count: {len(chosen)} violations, not {check['count']}")
    if "min_count" in check and len(chosen) < check["min_count"]:
        out.append(
            f"{where}.min_count: {len(chosen)} violations, not {check['min_count']}"
            " or more"
        )
    records = check.get("records")
    if records is not None:
        if len(chosen) != len(records):
            out.append(f"{where}.records: {len(chosen)} violations, not {len(records)}")
        for i, (got, want) in enumerate(zip(chosen, records, strict=False)):
            if not _violation_matches(got, want):
                out.append(f"{where}.records[{i}]: the violation is {_short(got)}")
            elif check.get("exact") and set(got) != set(want):
                extra = sorted(set(got) - set(want))
                out.append(f"{where}.records[{i}]: more keys {extra}")
    return out


def violation_keys(checks: dict[str, Any]) -> set[str]:
    """The violation keys that the violation checks read."""
    keys: set[str] = set()
    for check in checks.get("violations", []):
        keys |= set(check.get("select", {}))
        for record in check.get("records", []):
            keys |= set(record)
    return keys


def cli_violations(stdout: str, file: str | None) -> list[dict[str, Any]]:
    """The violations of one file in "lint -f json" output."""
    try:
        records = json.loads(stdout)
        by_file = {r["filepath"]: r["violations"] for r in records}
    except (ValueError, KeyError, TypeError) as exc:
        raise CheckFailed("violations: the stdout is not lint JSON output") from exc
    if file is None:
        if len(by_file) != 1:
            raise CheckFailed(f"violations: {len(by_file)} files in the output, not 1")
        return next(iter(by_file.values()))
    if file not in by_file:
        raise CheckFailed(f"violations: no output for the file {file}")
    return by_file[file]


# The position keys of a segment in "parse -f json -m" output.
POSITION_KEYS = (
    "start_line_no",
    "start_line_pos",
    "start_file_pos",
    "end_line_no",
    "end_line_pos",
    "end_file_pos",
)


@dataclass
class Leaf:
    """A leaf of the parse tree in "parse -f json" output: its type, its raw
    text, and (with -m) its source positions."""

    type: str
    raw: str
    start_file_pos: int | None = None
    end_file_pos: int | None = None


def _leaves(record: Any, out: list[Leaf]) -> None:
    """The leaves of one segment record of "parse -f json", in order. A
    record maps each child type to its value (a text for a leaf, a record,
    or a list of records). With -m, a record also has the position keys and
    one child. A segment with no children has the value null and gives no
    leaf: sqlfluff BaseSegment.structural_simplify gives {type: None} for an
    empty tuple. For example, "parse -f json" of an empty file gives
    {"file": null} (without -m, the end_of_file meta segment is not in the
    tree). A null item in a list is not a segment and fails."""
    if not isinstance(record, dict):
        raise CheckFailed(f"the parse tree has the item {_short(record)}")
    positions = {k: record[k] for k in POSITION_KEYS if k in record}
    children = [(k, v) for k, v in record.items() if k not in POSITION_KEYS]
    if positions and (len(positions) != len(POSITION_KEYS) or len(children) != 1):
        raise CheckFailed(f"a segment with positions is not one segment: {record}")
    for key, value in children:
        if value is None:
            continue
        if isinstance(value, str):
            out.append(
                Leaf(
                    key,
                    value,
                    positions.get("start_file_pos"),
                    positions.get("end_file_pos"),
                )
            )
        elif isinstance(value, list):
            for item in value:
                _leaves(item, out)
        else:
            _leaves(value, out)


def parse_leaves(stdout: str) -> list[Leaf]:
    """The leaves of the one file of "parse -f json" output. CheckFailed if
    the output is not that of one file with a parse tree."""
    try:
        records = json.loads(stdout)
    except ValueError as exc:
        raise CheckFailed("the stdout is not parse JSON output") from exc
    if not isinstance(records, list) or len(records) != 1:
        raise CheckFailed("the stdout is not the parse JSON output of 1 file")
    segments = records[0].get("segments") if isinstance(records[0], dict) else None
    if segments is None:
        raise CheckFailed("the parse output has no parse tree (segments is null)")
    out: list[Leaf] = []
    _leaves(segments, out)
    return out


def tree_failures(checks: dict[str, Any], stdout: str | None) -> list[str]:
    """The failed checks of the parse tree: "templated" (the text of the
    leaves) and "source_slices" ([raw, start_file_pos, end_file_pos] of
    each leaf)."""
    keys = [k for k in ("templated", "source_slices") if k in checks]
    if not keys:
        return []
    try:
        if stdout is None:
            raise CheckFailed("no stdout")
        leaves = parse_leaves(stdout)
    except CheckFailed as exc:
        return [f"{key}: {exc}" for key in keys]
    out = []
    if "templated" in checks:
        text = "".join(leaf.raw for leaf in leaves)
        if text != checks["templated"]:
            out.append(f"templated: the text is {_short(text)}")
    if "source_slices" in checks:
        got = [[x.raw, x.start_file_pos, x.end_file_pos] for x in leaves]
        want = checks["source_slices"]
        if any(x.start_file_pos is None for x in leaves):
            out.append("source_slices: a leaf has no position (no -m)")
        elif len(got) != len(want):
            out.append(f"source_slices: {len(got)} leaves, not {len(want)}")
        elif got != want:
            i = next(
                i
                for i, pair in enumerate(zip(got, want, strict=True))
                if pair[0] != pair[1]
            )
            out.append(f"source_slices[{i}]: the leaf is {_short(got[i])}")
    return out


def read_tree(root: Path) -> dict[str, FileContent]:
    """Each file of a folder with its content in the form of the case format:
    a text, or {base64: ...} for bytes that are not UTF-8 text (T21)."""
    return {
        p.relative_to(root).as_posix(): file_content(p.read_bytes())
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def check_files(case: Case, after: dict[str, FileContent]) -> list[str]:
    """The files of the temporary folder of a case after the run: each
    changed or new file must be in checks.files, with its content or with a
    text matcher on its content (T21); each other file must not change."""
    checks = case.checks.get("files", {})
    want = {**case.files, **checks}
    out = []
    for name in sorted(set(want) | set(after)):
        if name not in after:
            out.append(f"files.{name}: the file does not exist")
        elif name not in want:
            out.append(f"files.{name}: a new file that the case does not give")
        elif is_file_matcher(want[name]):
            if isinstance(after[name], str):
                out += match_text(
                    f"files.{name}", after[name], want[name], is_file=True
                )
            else:
                out.append(f"files.{name}: the content is not UTF-8 text")
        elif after[name] != want[name]:
            what = "changed" if name in checks else "unchanged"
            out.append(f"files.{name}: not the {what} content: {_short(after[name])}")
    return out


# Running the cases.


@dataclass
class ToolRun:
    """The binary, environment, and argv prefix of one tool."""

    name: str
    adapter: Adapter
    binary: Path
    env: dict[str, str]
    layer_file: Path | None = None


def tool_run(name: str, adapter: Adapter, layer_dir: Path) -> ToolRun:
    if name == "sqruff":
        return ToolRun(name, adapter, adapter.binary, sqruff_env(adapter.root))
    run = ToolRun(name, adapter, adapter.binary, isolated_env(EmptyHome.path()))
    if name == "sqlfluff-rs":
        run.layer_file = layer_dir / CONFIG_NAME
        run.layer_file.write_text(sqlfluff_toml(RUST_CONFIG), encoding="utf8")
    return run


def _substitute(argv: list[str], tmp: Path) -> list[str]:
    return [
        a.replace(TMP_MARK, str(tmp)).replace(SQLFLUFF_MARK, str(SQLFLUFF_ROOT))
        for a in argv
    ]


def case_sets_the_layer(case: Case) -> bool:
    """True if the case is a cwd: tmp case whose .sqlfluff file sets each key
    of the sqlfluff-rs layer in its [sqlfluff] section (T8). The trace oracle
    puts the layer under the settings of each test config (force_rust), so
    the layer then changes nothing, and the run gets no layer."""
    text = case.files.get(".sqlfluff") if case.cwd == "tmp" else None
    if not isinstance(text, str):
        return False
    parser = configparser.ConfigParser(interpolation=None)
    parser.optionxform = str  # keep the case of the keys
    try:
        parser.read_string(text)
    except configparser.Error:
        return False
    if not parser.has_section("sqlfluff"):
        return False
    return set(RUST_CONFIG["core"]) <= set(parser["sqlfluff"])


def _check_rust_inputs(case: Case, argv: list[str], cwd: Path) -> bool:
    """Fail if a config file or in-file line that the run can read sets a
    key of the sqlfluff-rs layer. As the adapter: the check reads more
    files than sqlfluff reads, never less. The one exception is the
    .sqlfluff file of a case that sets each key of the layer
    (case_sets_the_layer). Return True if the run gets the layer."""
    if any(a.startswith("--config=") for a in argv) or argv.count("--config") > 1:
        raise RustConfigConflict(
            "the case gives --config in a form that the runner does not know;"
            " the sqlfluff-rs layer needs --config"
        )
    config = _config_file(argv, cwd)
    if config is not None and not config.is_file():
        raise RustConfigConflict(
            f"the --config file {config} of the case does not exist; the"
            " sqlfluff-rs layer needs --config"
        )
    own = (cwd / ".sqlfluff").resolve() if case_sets_the_layer(case) else None
    texts = [case.stdin or ""]
    files: set[Path] = set()
    for arg in [".", *argv[1:]]:
        full = cwd / arg
        if not full.exists():
            continue
        for folder in user_config_folders(Path(arg), cwd, EmptyHome.path()):
            files |= {folder / name for name in CONFIG_FILES}
        if full.is_file():
            files.add(full)
        elif arg != ".":
            # The SQL and config files that the tool can read in the folder.
            files |= {
                p
                for p in full.rglob("*")
                if p.name in CONFIG_FILES or p.suffix in SQL_SUFFIXES
            }
    texts += [
        p.read_bytes().decode("utf8", "replace")
        for p in files
        if p.is_file() and p.resolve() != own
    ]
    # T21: a file that is not UTF-8 text (for example UTF-16 or UTF-32) has a
    # zero byte between the letters of a key.
    texts += [text.replace("\x00", "") for text in texts if "\x00" in text]
    if any(RUST_KEY.search(text) for text in texts):
        raise RustConfigConflict("an input of the case has a sqlfluff-rs layer key")
    return own is None


def _config_file(argv: list[str], cwd: Path) -> Path | None:
    """The file of the --config option of a case (T20), or None."""
    if "--config" not in argv:
        return None
    index = argv.index("--config") + 1
    if index >= len(argv):
        raise RustConfigConflict("the case gives --config with no file")
    return cwd / argv[index]


def _toml_path_keys(config: dict[str, Any], prefix: str = "") -> list[str]:
    """The keys of a TOML config (joined with ":") that sqlfluff reads as a
    path from the folder of the config file (PATH_KEY_SUFFIXES)."""
    out = []
    for key, value in config.items():
        if isinstance(value, dict):
            out += _toml_path_keys(value, f"{prefix}{key}:")
        if key.lower().endswith(PATH_KEY_SUFFIXES):
            out.append(prefix + key)
    return out


def _ini_sections(text: str, source: Path) -> dict[str, dict[str, str]]:
    """The sections of an INI config file with their keys, as sqlfluff reads
    them (sqlfluff.core.config.ini: only "=", no interpolation, and the case
    of the keys stays)."""
    parser = configparser.ConfigParser(delimiters="=", interpolation=None)
    parser.optionxform = str  # keep the case of the keys
    try:
        parser.read_string(text)
    except configparser.Error as exc:
        reason = " ".join(str(exc).split())
        raise RustConfigConflict(
            f"the runner cannot read the --config file {source} as INI"
            f" ({type(exc).__name__}: {reason}); the sqlfluff-rs layer needs"
            " --config"
        ) from exc
    return {name: dict(parser[name]) for name in parser.sections()}


def _refuse_path_keys(source: Path, keys: list[str]) -> None:
    if keys:
        raise RustConfigConflict(
            f"the --config file {source} of the case has the keys {sorted(keys)},"
            " which sqlfluff reads as paths from the folder of the file; the"
            " sqlfluff-rs layer goes in a copy of the file in another folder"
        )


def layered_config(source: Path, folder: Path) -> Path:
    """A copy of the --config file of a case with the sqlfluff-rs layer (T20),
    in folder, with the same name. sqlfluff reads a file named pyproject.toml
    as TOML ([tool.sqlfluff.core]) and each other file as INI ([sqlfluff]).
    _check_rust_inputs checked that the file has no key of the layer, and a
    file with a key that sqlfluff reads as a path from the folder of the
    file (PATH_KEY_SUFFIXES) is refused here: thus the layer and the other
    folder change no setting of the case, as the layer of force_rust in the
    trace oracle, which goes under each test config. RustConfigConflict also
    for a file that the runner cannot read, and for a copy that is not the
    file with only the layer added."""
    text = source.read_bytes().decode("utf8")
    out = folder / source.name
    layer = RUST_CONFIG["core"]
    if source.name == CONFIG_NAME:
        data = tomllib.loads(text)
        tables = [data]
        for name in ("tool", "sqlfluff", "core"):
            table = tables[-1].setdefault(name, {})
            if not isinstance(table, dict):
                raise RustConfigConflict(
                    f"the --config file {source} of the case has a value, not a"
                    f" table, at {name!r} of tool.sqlfluff.core; the sqlfluff-rs"
                    " layer goes in that table"
                )
            tables.append(table)
        _refuse_path_keys(source, _toml_path_keys(tables[2]))
        tables[3].update(layer)
        out.write_text(tomli_w.dumps(data), encoding="utf8")
        return out
    before = _ini_sections(text, source)
    _refuse_path_keys(
        source,
        [
            f"{section}:{key}"
            for section, keys in before.items()
            if section == "sqlfluff" or section.startswith("sqlfluff:")
            for key in keys
            if any(p.lower().endswith(PATH_KEY_SUFFIXES) for p in key.split("."))
        ],
    )
    lines = [f"{key} = {value}" for key, value in layer.items()]
    rows = text.splitlines()
    heads = [i for i, row in enumerate(rows) if row.strip() == "[sqlfluff]"]
    if heads:
        rows[heads[0] + 1 : heads[0] + 1] = lines
    else:
        rows += ["", "[sqlfluff]", *lines]
    layered = "\n".join(rows) + "\n"
    # The copy must be the file with only the layer added (for example, a
    # [sqlfluff] line that is the text of a value is not the section).
    want = {name: dict(keys) for name, keys in before.items()}
    want.setdefault("sqlfluff", {}).update({k: str(v) for k, v in layer.items()})
    if _ini_sections(layered, source) != want:
        raise RustConfigConflict(
            "the runner cannot add the sqlfluff-rs layer to the [sqlfluff]"
            f" section of the --config file {source}"
        )
    out.write_text(layered, encoding="utf8")
    return out


def run_cli(run: ToolRun, case: Case) -> list[str]:
    """Run a cli case. Return the failed checks."""
    if run.name == "sqruff":
        if case.sqruff is None:
            raise Unsupported(
                f"sqlfluff CLI command {case.argv[0]!r} (the case has no sqruff"
                " translation)"
            )
        if "violations" in case.checks:
            raise Unsupported("violations check on the sqruff CLI output")
    with contextlib.ExitStack() as stack:
        tmp = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="sqll-s7-")))
        for rel, content in case.files.items():
            path = tmp / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(file_bytes(content))
        if case.tmp_folder:
            # T21: the case runs in the sqlfluff root with its folder in the
            # argv, so sqlfluff reads the config files of the folders above
            # the folder for a path to lint in it (a file of the case, or
            # the folder: also a case with no files can give it). The trace
            # checks these folders only for the folder of the node; a file
            # above the folder of the runner is an error.
            outer = outer_config_files(tmp)
            if outer:
                raise OuterConfig(
                    "a folder above the temporary folder has a config or ignore"
                    f" file: {', '.join(str(p) for p in outer)}"
                )
        cwd = tmp if case.cwd == "tmp" else SQLFLUFF_ROOT
        argv = _substitute(case.sqruff if run.name == "sqruff" else case.argv, tmp)
        copy_folder: Path | None = None
        if run.layer_file is not None and argv[0] in CONFIG_COMMANDS:
            if _check_rust_inputs(case, argv, cwd):
                config = _config_file(argv, cwd)
                if config is None:
                    argv = [argv[0], "--config", str(run.layer_file), *argv[1:]]
                else:
                    # T20: the case gives --config; the layer goes in a copy
                    # of that file, in a folder that is not a case folder.
                    copy_folder = Path(
                        stack.enter_context(
                            tempfile.TemporaryDirectory(prefix="sqll-s7-layer-")
                        )
                    )
                    layered = layered_config(config, copy_folder)
                    argv = list(argv)
                    argv[argv.index("--config") + 1] = str(layered)
        proc = subprocess.run(
            [str(run.binary), *argv],
            cwd=cwd,
            input=(case.stdin or "").encode("utf8"),
            capture_output=True,
            env=run.env,
            timeout=TIMEOUT_S,
            check=False,
        )
        stdout = proc.stdout.decode("utf8", "replace")
        stderr = proc.stderr.decode("utf8", "replace")
        if copy_folder is not None:
            # sqlfluff names its config file in some messages (for example
            # "Config file '<path>' set an outdated config value"). With the
            # copy, the output has another path than the output of the case.
            for folder in {str(copy_folder), str(copy_folder.resolve())}:
                if folder in stdout + stderr:
                    raise RustConfigConflict(
                        "the output names the copy of the --config file of the"
                        " case, which has the sqlfluff-rs layer; the output of"
                        " the case names the file of the case"
                    )
        if case.has_tmp:
            # The checks give the temporary folder as {tmp}, as the trace
            # oracle does.
            for folder in {str(tmp.resolve()), str(tmp)}:
                stdout = stdout.replace(folder, TMP_MARK)
                stderr = stderr.replace(folder, TMP_MARK)
        if run.layer_file is not None:
            for warning in (FALLBACK_WARNING, ARENA_WARNING):
                if warning in stdout + stderr:
                    raise RustParserNotUsed(f"sqlfluff logged '{warning}'")
        after = read_tree(tmp) if case.has_tmp else {}
    failed = []
    checks = case.checks
    if proc.returncode != checks["exit_code"]:
        failed.append(f"exit_code: {proc.returncode}, not {checks['exit_code']}")
    for stream, text in (("stdout", stdout), ("stderr", stderr)):
        if stream in checks:
            failed += match_text(stream, text, checks[stream])
    if case.has_tmp:
        failed += check_files(case, after)
    for i, check in enumerate(checks.get("violations", [])):
        try:
            found = cli_violations(stdout, check.get("file"))
        except CheckFailed as exc:
            failed.append(f"violations[{i}]: {exc}")
            continue
        failed += check_violations(f"violations[{i}]", found, check)
    failed += tree_failures(checks, stdout)
    return failed


def _api_config(case: Case) -> dict[str, Any] | None:
    config = copy.deepcopy(case.config)
    if case.exclude_rules is not None:
        config = config or {}
        core = config.setdefault("core", {})
        if "exclude_rules" in core:
            raise ValueError("the case gives exclude_rules 2 times")
        core["exclude_rules"] = ",".join(case.exclude_rules)
    return config


def run_api(run: ToolRun, case: Case) -> list[str]:
    """Run an api case through the adapter of the tool. Return the failed
    checks."""
    adapter = run.adapter
    keys = violation_keys(case.checks)
    if adapter.lint_fields is not None and keys - adapter.lint_fields:
        missing = ", ".join(sorted(keys - adapter.lint_fields))
        raise Unsupported(f"output field {missing}")
    rules = case.rules or ALL_RULES
    dialect = case.dialect or API_DIALECT
    config = _api_config(case)
    with tempfile.TemporaryDirectory(prefix="sqll-s7-") as name:
        workdir = Path(name)
        path = workdir / API_SQL_NAME
        path.write_bytes((case.sql or "").encode("utf8"))
        if case.function == "lint":
            result = adapter.lint([path], rules, dialect, config, workdir)
            if result.errors or result.violations is None:
                raise RuntimeError("; ".join(result.errors) or "no lint output")
            found = result.violations[path]
            failed = []
            for i, check in enumerate(case.checks["violations"]):
                failed += check_violations(f"violations[{i}]", found, check)
            return failed
        fixed = adapter.fix(path, rules, dialect, config, workdir)
        if fixed.errors or fixed.fixed is None:
            raise RuntimeError("; ".join(fixed.errors) or "no fix output")
        if fixed.fixed != case.checks["fixed"]:
            return [f"fixed: the text is {_short(fixed.fixed)}"]
        return []


def _clip(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= REASON_LIMIT else text[: REASON_LIMIT - 3] + "..."


def run_case(run: ToolRun, case: Case) -> CaseOutcome:
    try:
        failed = (run_cli if case.run == "cli" else run_api)(run, case)
    except Unsupported as exc:
        return CaseOutcome(case.name, FAIL, _clip(UNSUPPORTED + exc.item))
    except subprocess.TimeoutExpired:
        return CaseOutcome(case.name, ERROR, f"timeout after {TIMEOUT_S} s")
    except (
        RustConfigConflict,
        RustParserNotUsed,
        RuntimeError,
        ValueError,
        OSError,
    ) as exc:
        return CaseOutcome(case.name, ERROR, _clip(f"{type(exc).__name__}: {exc}"))
    if failed:
        return CaseOutcome(case.name, FAIL, _clip("; ".join(failed)))
    return CaseOutcome(case.name, PASS)


def run_nodes(
    nodes: list[Node],
    tools: list[str],
    jobs: int = 1,
    adapters: dict[str, Adapter] | None = None,
    progress: Callable[[NodeOutcome], None] | None = None,
    known_tools: tuple[str, ...] = TOOLS,
) -> dict[str, list[NodeOutcome]]:
    """Run each case of each node for each tool. Return the node results of
    each tool, in the order of nodes. known_tools are the tools of the scope
    (default: the S7 tools)."""
    unknown = [t for t in tools if t not in known_tools]
    if unknown:
        raise ValueError(f"unknown tools {unknown}; the tools are {list(known_tools)}")
    adapters = adapters or {t: ADAPTERS[t]() for t in tools}
    with tempfile.TemporaryDirectory(prefix="sqll-s7-layer-") as layer:
        runs = {t: tool_run(t, adapters[t], Path(layer)) for t in tools}

        def one(item: tuple[str, Node]) -> NodeOutcome:
            tool, node = item
            out = NodeOutcome(
                node.id, tool, [run_case(runs[tool], c) for c in node.cases]
            )
            if progress:
                progress(out)
            return out

        items = [(t, n) for t in tools for n in nodes]
        with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
            results = list(pool.map(one, items))
    by_tool: dict[str, list[NodeOutcome]] = {t: [] for t in tools}
    for result in results:
        by_tool[result.tool].append(result)
    return by_tool
