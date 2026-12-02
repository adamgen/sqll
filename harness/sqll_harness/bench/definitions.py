"""Benchmark definitions: harness/sqll_harness/bench/definitions.json.

The definitions are data with no tool entry. They give each benchmark id,
the bytes, lines, and sha256 of each built input, and the sqlfluff reference
of each input (the lint rule codes, and if fix changes the file; made by
"sqll-harness bench reference"). make() makes them from a build; check()
compares a build with the recorded definitions, so a change of a fixture, of
the exclusion list, or of the builder fails closed. check_reference() finds
a missing reference or a reference of another input.

"benchmarks" and "inputs" have the dialect benchmarks (S2) and their inputs.
The templater benchmarks (S6 T10, templaters.py) are in
"templater_benchmarks", and their inputs are in "templated", so that a
reader of "benchmarks" or "inputs" gets the dialects only; every() gives
both lists of benchmarks, and input_records() the record of each input. A
templater group has no start benchmark. "templated" gives the record
(bytes, lines, sha256), the base input, the parameter count, and the sha256
of the settings of each templater input. "reference" has an entry for each
input of the 2 families.
"source" gives the source, version, and license of the fixtures that the
inputs are made from, and "sqlfluff_ref" their commit.
"""

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..suites.dialects import FIXTURE_DIR
from .inputs import (
    ADDED_NEWLINE,
    ADDED_TERMINATOR,
    SIZES,
    SKIP_REASONS,
    START,
    Build,
    Input,
)
from .templaters import is_group

DEFINITIONS = Path(__file__).with_name("definitions.json")
FORMAT = 3
# The source of each input: the fixtures of the pinned sqlfluff (the
# submodule third_party/sqlfluff; THIRD_PARTY.md). "sqlfluff_ref" of the
# definitions is its commit; check() compares it with that of the build.
SOURCE = {
    "project": "sqlfluff",
    "url": "https://github.com/sqlfluff/sqlfluff",
    "version": "4.4.0",
    "license": "MIT",
    "fixtures": FIXTURE_DIR.as_posix(),
}
REFERENCE_TOOL = "sqlfluff"
REFERENCE_FIELDS = ("sha256", "lint_codes", "fix_changes")
# The record of an input.
INPUT_FIELDS = ("bytes", "lines", "sha256")
COMMANDS = ("parse", "lint", "fix")
# The families of benchmarks. Each family has its own baseline (baseline.py).
DIALECTS = "dialects"
TEMPLATERS = "templaters"
FAMILIES = (DIALECTS, TEMPLATERS)


def benchmarks(dialects: list[str]) -> list[dict]:
    """Return the benchmarks of these dialects and templater groups, in run
    order. A templater group has no start benchmark."""
    out = []
    for dialect in dialects:
        if not is_group(dialect):
            out.append(
                {
                    "id": f"start/{dialect}",
                    "command": START,
                    "dialect": dialect,
                    "size": None,
                    "input": START,
                }
            )
        for command in COMMANDS:
            for size in SIZES:
                out.append(
                    {
                        "id": f"{command}/{dialect}/{size}",
                        "command": command,
                        "dialect": dialect,
                        "size": size,
                        "input": f"{dialect}/{size}",
                    }
                )
    return out


def make(result: Build, reference: dict | None = None) -> dict:
    """Return the definitions of a build, with this reference
    ({"sqlfluff_version", "inputs"}; None: an empty one)."""
    sel = result.selection
    used = [p for pieces in sel.pieces.values() for p in pieces]
    groups = [g for g in result.groups if is_group(g)]
    return {
        "format": FORMAT,
        "sqlfluff_ref": result.sqlfluff_ref,
        "source": dict(SOURCE),
        "sizes": dict(SIZES),
        "selection": {
            "files": sel.files,
            "used": len(used),
            "skipped": {r: len(sel.skipped[r]) for r in SKIP_REASONS},
            "terminators_added": sum(ADDED_TERMINATOR in p.added for p in used),
            "newlines_added": sum(ADDED_NEWLINE in p.added for p in used),
        },
        "inputs": {
            name: _record(i)
            for name, i in result.inputs.items()
            if name not in result.templated
        },
        "templated": templated(result),
        "reference": reference or {"sqlfluff_version": None, "inputs": {}},
        "benchmarks": benchmarks(result.dialects),
        "templater_benchmarks": benchmarks(groups),
    }


def every(defs: Mapping[str, Any]) -> list[dict]:
    """Return the dialect benchmarks, then the templater benchmarks."""
    return [*defs["benchmarks"], *defs.get("templater_benchmarks", [])]


def groups(defs: Mapping[str, Any], family: str | None = None) -> list[str]:
    """Return the dialects (family DIALECTS), the templater groups
    (TEMPLATERS), or both (None) of the definitions, sorted."""
    found = set()
    if family in (None, DIALECTS):
        found |= {b["dialect"] for b in defs["benchmarks"]}
    if family in (None, TEMPLATERS):
        found |= {b["dialect"] for b in defs.get("templater_benchmarks", [])}
    return sorted(found)


def _record(i: Input) -> dict:
    return {"bytes": len(i.data), "lines": i.lines, "sha256": i.sha256}


def templated(result: Build) -> dict:
    """Return {input: {bytes, lines, sha256, base, params, settings_sha256}}
    of the templater inputs of a build."""
    return {
        name: {
            **_record(result.inputs[name]),
            "base": t.base,
            "params": t.params,
            "settings_sha256": t.settings_sha256,
        }
        for name, t in result.templated.items()
    }


def input_records(defs: Mapping[str, Any]) -> dict[str, dict]:
    """Return the record {bytes, lines, sha256} of each input of the
    definitions: the dialect inputs ("inputs"), then the templater inputs
    ("templated")."""
    out = {name: dict(entry) for name, entry in defs["inputs"].items()}
    for name, entry in (defs.get("templated") or {}).items():
        if name in out:
            raise ValueError(f"input {name}: in inputs and in templated")
        out[name] = {k: entry[k] for k in INPUT_FIELDS}
    return out


def render(defs: dict) -> str:
    """Return the file text: one line for each input and each benchmark."""

    def one(obj) -> str:
        return json.dumps(obj, separators=(", ", ": "))

    lines = ["{"]
    for key in ("format", "sqlfluff_ref", "source", "sizes", "selection"):
        lines.append(f" {json.dumps(key)}: {one(defs[key])},")
    lines.append(' "inputs": {')
    items = [f"  {json.dumps(k)}: {one(v)}" for k, v in defs["inputs"].items()]
    lines.append(",\n".join(items))
    lines.append(" },")
    lines.append(' "templated": {')
    items = [f"  {json.dumps(k)}: {one(v)}" for k, v in defs["templated"].items()]
    lines.append(",\n".join(items))
    lines.append(" },")
    ref = defs["reference"]
    lines.append(' "reference": {')
    lines.append(f'  "sqlfluff_version": {one(ref["sqlfluff_version"])},')
    lines.append('  "inputs": {')
    items = [f"   {json.dumps(k)}: {one(v)}" for k, v in ref["inputs"].items()]
    lines.append(",\n".join(items))
    lines.append("  }")
    lines.append(" },")
    lines.append(' "benchmarks": [')
    lines.append(",\n".join(f"  {one(b)}" for b in defs["benchmarks"]))
    lines.append(" ],")
    lines.append(' "templater_benchmarks": [')
    lines.append(",\n".join(f"  {one(b)}" for b in defs["templater_benchmarks"]))
    lines.append(" ]")
    lines.append("}")
    return "\n".join(lines) + "\n"


def load(path: Path = DEFINITIONS) -> dict:
    return json.loads(path.read_text(encoding="utf8"))


def check(recorded: dict, result: Build) -> list[str]:
    """Return each difference between the recorded definitions and a build."""
    new = make(result)
    errors = []
    for key in ("format", "sqlfluff_ref", "source", "sizes", "selection"):
        if recorded.get(key) != new[key]:
            errors.append(f"{key}: recorded {recorded.get(key)!r}, built {new[key]!r}")
    old_inputs = recorded.get("inputs", {})
    for name in sorted(set(old_inputs) | set(new["inputs"])):
        old, cur = old_inputs.get(name), new["inputs"].get(name)
        if old is None:
            errors.append(f"input {name}: built, but not in the definitions")
        elif cur is None:
            errors.append(f"input {name}: in the definitions, but not built")
        elif old != cur:
            errors.append(f"input {name}: recorded {old}, built {cur}")
    if recorded.get("templated") != new["templated"]:
        old_t, cur_t = recorded.get("templated") or {}, new["templated"]
        names = sorted(
            n for n in set(old_t) | set(cur_t) if old_t.get(n) != cur_t.get(n)
        )
        errors.append(f"templated: {len(names)} inputs differ: {names[:5]}")
    for key in ("benchmarks", "templater_benchmarks"):
        if recorded.get(key) == new[key]:
            continue
        old_ids = [b.get("id") for b in recorded.get(key, [])]
        new_ids = [b["id"] for b in new[key]]
        errors.append(
            f"{key} differ: "
            f"missing {sorted(set(new_ids) - set(old_ids))}, "
            f"extra {sorted(set(old_ids) - set(new_ids))}"
            + (
                " (same ids, other fields or order)"
                if set(old_ids) == set(new_ids)
                else ""
            )
        )
    return errors


def check_reference(defs: dict) -> list[str]:
    """Return each error of the sqlfluff reference of the definitions: each
    input (not start) needs an entry for its sha256."""
    ref = defs.get("reference")
    if not isinstance(ref, dict) or set(ref) != {"sqlfluff_version", "inputs"}:
        return ["reference: not an object with sqlfluff_version and inputs"]
    errors = []
    if not isinstance(ref["sqlfluff_version"], str) or not ref["sqlfluff_version"]:
        errors.append("reference: no sqlfluff_version")
    entries = ref.get("inputs") or {}
    records = input_records(defs)
    names = [n for n in records if n != START]
    for name in names:
        entry = entries.get(name)
        if entry is None:
            errors.append(f"reference {name}: missing")
        elif not isinstance(entry, dict) or tuple(entry) != REFERENCE_FIELDS:
            errors.append(f"reference {name}: the fields are not {REFERENCE_FIELDS}")
        elif entry["sha256"] != records[name]["sha256"]:
            errors.append(f"reference {name}: made for another input (sha256)")
        elif not _good_entry(entry):
            errors.append(f"reference {name}: bad value {entry}")
    for name in sorted(set(entries) - set(names)):
        errors.append(f"reference {name}: not an input")
    return errors


def _good_entry(entry: dict) -> bool:
    codes = entry["lint_codes"]
    return (
        isinstance(entry["fix_changes"], bool)
        and isinstance(codes, list)
        and all(isinstance(c, str) for c in codes)
        and codes == sorted(set(codes))
    )
