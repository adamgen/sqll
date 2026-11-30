# The param_style regexes (STYLES) and the replacement of render() in this
# file are a port of sqlfluff 4.4.0 code:
# src/sqlfluff/core/templaters/placeholder.py (KNOWN_STYLES,
# PlaceholderTemplater.process) and src/sqlfluff/core/templaters/python.py
# (PythonTemplater.infer_type). Copyright (c) 2018-2026 Alan Cruickshank.
# MIT License. See THIRD_PARTY.md.
"""The templater benchmarks (harness/bench.md, "Templater benchmarks"; S6
T10).

A templater group is "<dialect>+<variant>", for example
"tsql+placeholder-colon" or "tsql+python". Its inputs are made from the S2
inputs of the base dialect: each literal leaf that the rules below accept
becomes a placeholder, and the settings give the replaced text as the value
of the placeholder. Thus each tool gets the same source file and the same
settings, and the templated text is the S2 input of the base dialect, byte
for byte. build() checks this with a copy of the replacement of the
templater (the sqlfluff regex of the param_style, or str.format), and fails
closed on a difference. The parse check of each tool checks it again: the
leaves of the tree must be the templated text.

Literals: a numeric_literal or integer_literal leaf of 1 to 18 digits, with
one optional decimal part of 1 to 18 digits; or a quoted_literal leaf
'<text>' where <text> is 1 to 64 printable ASCII characters, with no
character of NOT_IN_VALUE and no space at its start or end. The text of the
value must also be the same after the value conversion of the python
templater: str(ast.literal_eval(text)) is the text, or literal_eval refuses
the text (_stable). Thus "1.50" and "1_0" are not placeholders. The parse
check of each tool is the proof for the readers of the config files (INI
and TOML): a changed value gives a tree that is not the templated text.
The character before and after the literal must be white space, one of
"(),;=<>+-*/", or the start or end of the file, so that no regex of a
param_style takes more or less text.
"""

import ast
import hashlib
import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from ..compare import Struct, load_yaml

BASE_DIALECT = "tsql"
SEP = "+"
PLACEHOLDER = "placeholder"
PYTHON = "python"
# The param_style values of sqlfluff 4.4.0 (KNOWN_STYLES of
# src/sqlfluff/core/templaters/placeholder.py), in its order. sqruff 0.41.0
# has each of them (harness/bench.md, "Templater benchmarks").
STYLES: dict[str, str] = {
    "colon": r"(?<![:\w\x5c]):(?P<param_name>\w+)",
    "colon_optional_quotes": (
        r"(?<![:\w\x5c]):(?P<quotation>['\"]?)(?P<param_name>[\w_]+)(?P=quotation)"
    ),
    "colon_nospaces": r"(?<!:):(?P<param_name>\w+)",
    "numeric_colon": r"(?<![:\w\x5c]):(?P<param_name>\d+)",
    "pyformat": r"(?<![:\w\x5c])%\((?P<param_name>[\w_]+)\)s",
    "dollar": r"(?<![:\w\x5c])\${?(?P<param_name>[\w_]+)}?",
    "dollar_surround": r"(?<![:\w\x5c])\$(?P<param_name>[-\w]+)\$",
    "flyway_var": r"\${(?P<param_name>\w+[:\w_]+)}",
    "question_mark": r"(?<![:\w\x5c])\?",
    "numeric_dollar": r"(?<![:\w\x5c])\${?(?P<param_name>[\d]+)}?",
    "percent": r"(?<![:\w\x5c])%s",
    "ampersand": r"(?<!&)&{?(?P<param_name>[\w]+)}?",
}
# The placeholder of literal i (from 1) in each param_style, and the name of
# its parameter ("{i}": a number; a style with no param_name group counts
# the matches from 1, as sqlfluff does).
FORMS: dict[str, tuple[str, str]] = {
    "colon": (":p{i}", "p{i}"),
    "colon_optional_quotes": (":p{i}", "p{i}"),
    "colon_nospaces": (":p{i}", "p{i}"),
    "numeric_colon": (":{i}", "{i}"),
    "pyformat": ("%(p{i})s", "p{i}"),
    "dollar": ("$p{i}", "p{i}"),
    "dollar_surround": ("$p{i}$", "p{i}"),
    "flyway_var": ("${{p{i}}}", "p{i}"),
    "question_mark": ("?", "{i}"),
    "numeric_dollar": ("${i}", "{i}"),
    "percent": ("%s", "{i}"),
    "ampersand": ("&p{i}", "p{i}"),
}
VARIANTS = (*(f"{PLACEHOLDER}-{s}" for s in STYLES), PYTHON)
# The S6 task after which sqll has each templater (status/S6.md, "Tasks").
SQLL_TASK = {
    PLACEHOLDER: "S6 T6: sqll passes the 26 placeholder cases",
    PYTHON: (
        "S6 T8: sqll passes the 24 black-box python nodes that give a templated file"
    ),
}
# The S6 task after which the lint and fix commands of sqll use a templater.
SQLL_LINT_TASK = "S6 T13: lint and fix use the templater of the config"

NUMERIC = re.compile(r"[0-9]{1,18}(?:\.[0-9]{1,18})?")
QUOTED = re.compile(r"'([!-&(-~](?:[ !-&(-~]{0,62}[!-&(-~])?)'")
# Characters that a value must not have: comment and interpolation
# characters of INI readers, quotes, braces, and the escape character.
NOT_IN_VALUE = frozenset("#;%'\"{}\\")
NUMERIC_TYPES = ("numeric_literal", "integer_literal")
QUOTED_TYPES = ("quoted_literal",)
BOUNDARY = frozenset(" \t\r\n(),;=<>+-*/")


class TemplaterBuildError(Exception):
    """A templater input cannot be built as harness/bench.md specifies."""


def groups(dialect: str = BASE_DIALECT) -> list[str]:
    return sorted(f"{dialect}{SEP}{v}" for v in VARIANTS)


def is_group(name: str) -> bool:
    return SEP in name


def split(group: str) -> tuple[str, str]:
    """Return (dialect, variant) of a templater group."""
    dialect, _, variant = group.partition(SEP)
    if variant not in VARIANTS or not dialect:
        raise ValueError(f"not a templater group: {group!r}")
    return dialect, variant


def templater_of(variant: str) -> str:
    return PYTHON if variant == PYTHON else PLACEHOLDER


def sqll_tasks(name: str, command: str) -> str | None:
    """Return the S6 tasks that remove the "unsupported" result of sqll on a
    benchmark of this templater and command, or None for another
    templater. lint and fix need the templater and SQLL_LINT_TASK."""
    task = SQLL_TASK.get(name)
    if task is None or command == "parse":
        return task
    return f"{task}; and {SQLL_LINT_TASK}"


@dataclass(frozen=True)
class Literal:
    start: int  # offset in the input
    text: str
    kind: str  # "numeric" or "quoted"


def _code_leaves(tree: Struct) -> Iterator[tuple[str, str]]:
    stack = [tree]
    while stack:
        name, value = stack.pop()
        if isinstance(value, str):
            yield name, value
        elif isinstance(value, tuple):
            stack.extend(reversed(value))


def eval_value(text: str):
    """The value that the python templater of sqlfluff gives a context text
    (PythonTemplater.infer_type)."""
    try:
        return ast.literal_eval(text)
    except (SyntaxError, ValueError):
        return text


def _stable(text: str) -> bool:
    """True if the text of a value is the same after each conversion of the
    tools: it has no character of NOT_IN_VALUE, and str() of its python
    templater value is the text."""
    if any(c in NOT_IN_VALUE for c in text):
        return False
    try:
        return str(eval_value(text)) == text
    except Exception:  # noqa: BLE001 - another error of literal_eval: not stable.
        return False


def _kind(name: str, raw: str) -> str | None:
    """Return "numeric" or "quoted" for a literal leaf that the rules
    accept, else None."""
    if name in NUMERIC_TYPES and NUMERIC.fullmatch(raw) and _stable(raw):
        return "numeric"
    m = QUOTED.fullmatch(raw) if name in QUOTED_TYPES else None
    if m and _stable(m[1]):
        return "quoted"
    return None


def literals(data: str, tree: Struct | None) -> list[Literal]:
    """Return the literals of one fixture file that the rules accept.

    The tree of the fixture has only the code leaves. Each leaf is found in
    order from the end of the leaf before it.
    """
    out = []
    pos = 0
    for name, raw in _code_leaves(tree) if tree is not None else ():
        at = data.find(raw, pos)
        if at < 0:
            raise TemplaterBuildError(f"leaf {raw!r} not found after offset {pos}")
        pos = at + len(raw)
        kind = _kind(name, raw)
        if kind is None:
            continue
        before = data[at - 1] if at else " "
        after = data[pos] if pos < len(data) else " "
        if before in BOUNDARY and after in BOUNDARY:
            out.append(Literal(at, raw, kind))
    return out


@dataclass(frozen=True)
class TemplaterInput:
    name: str  # "<group>/<size>"
    base: str  # the S2 input: "<dialect>/<size>"
    data: bytes  # the source file
    settings: dict  # the settings of the templater, sqlfluff structure
    params: int

    @property
    def settings_sha256(self) -> str:
        return hashlib.sha256(settings_text(self.settings).encode()).hexdigest()


def settings_text(settings: dict) -> str:
    return json.dumps(settings, sort_keys=True, separators=(",", ":"))


def make(group: str, base: str, text: str, found: list[Literal]) -> TemplaterInput:
    """Return the templater input of group made from the S2 input base
    (text) and its literals (offsets in text, in order)."""
    _, variant = split(group)
    size = base.split("/")[1]
    parts: list[str] = []
    params: dict[str, str] = {}
    pos = 0
    python = variant == PYTHON
    style = None if python else variant.split("-", 1)[1]

    def plain(s: str) -> str:
        return s.replace("{", "{{").replace("}", "}}") if python else s

    for i, lit in enumerate(found, 1):
        parts.append(plain(text[pos : lit.start]))
        if python:
            key = f"p{i}"
            if lit.kind == "quoted":
                parts.append(f"'{{{key}}}'")
                params[key] = lit.text[1:-1]
            else:
                parts.append(f"{{{key}}}")
                params[key] = lit.text
        else:
            form, key = FORMS[style]
            parts.append(form.format(i=i))
            params[key.format(i=i)] = lit.text
        pos = lit.start + len(lit.text)
    parts.append(plain(text[pos:]))
    source = "".join(parts)
    if python:
        section = {PYTHON: {"context": params}}
    else:
        section = {PLACEHOLDER: {"param_style": style, **params}}
    settings = {"core": {"templater": templater_of(variant)}, "templater": section}
    rendered = render(variant, source, params)
    if rendered != text:
        raise TemplaterBuildError(
            f"{group}/{size}: the templated text is not the input {base}"
        )
    return TemplaterInput(
        f"{group}/{size}", base, source.encode("utf8"), settings, len(params)
    )


def render(variant: str, source: str, params: dict[str, str]) -> str:
    """Return the templated text of source, as the templater of the pinned
    sqlfluff makes it. Each match of the param_style regex must be a
    parameter of params."""
    if variant == PYTHON:
        return source.format_map({k: eval_value(v) for k, v in params.items()})
    style = variant.split("-", 1)[1]
    regex = re.compile(STYLES[style])
    out = []
    pos = 0
    counter = 1
    for m in regex.finditer(source):
        groups_ = m.groupdict()
        if "param_name" in groups_:
            name = groups_["param_name"]
        else:
            name = str(counter)
            counter += 1
        if name not in params:
            raise TemplaterBuildError(
                f"the {style} regex finds {m.group(0)!r} at offset {m.start()}, "
                "which is not a placeholder of the input"
            )
        out.append(source[pos : m.start()])
        out.append(str(params[name]))
        pos = m.end()
    out.append(source[pos:])
    return "".join(out)


def tree_of(sql: Path) -> Struct | None:
    _, tree = load_yaml(sql.with_suffix(".yml"))
    return tree
