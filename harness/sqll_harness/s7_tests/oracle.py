"""The checks of the S7 trace oracle (docs/decisions/s7-tests-design.md,
"Trace oracle").

scripts/s7-tests/trace-nodes runs the original pytest nodes with the pinned
sqlfluff (or with sqlfluff[rs]) and records each CLI call, simple-API call,
Linter path call, Linter string call, test helper call, and error call with
its inputs and outputs. This module reads that trace only; sqlfluff is not a
module of the harness.
map_call gives the cases of each traced call (the maps of the design
record). For each tool it checks:

1. The inputs of each case are the inputs of its case of the traced calls,
   in order.
2. The checks of each case, on the traced outputs, give the pytest outcome
   of the node: pass if the node passed, fail if it failed.
3. The pytest outcome of each node is the status of the node in the runner
   report.
4. A check of a case cites each assert of the source test (asserts.py), or
   the not-reproduced record has it. The record can have no row before the
   pointer section of harness/not-reproduced.md exists (decision 4).

The templater map (S6, templater parity; docs/decisions/s6-templaters.md,
"Black-box form"; trace-nodes --templaters) gives the CLI cases of a
process() call of the placeholder or python templater: the SQL file
case.sql and the .sqlfluff file of the context and the config. The trace
runs these cases and proves that the templater result of each run is the
result of the call.

T19 (trace oracle and case runner, extension 4) maps an error of a
FluffConfig construction (FluffConfig, from_kwargs, from_string with
overrides) to "lint [options] -" with the .sqlfluff file of its inputs, if
the CLI run gives the same error first, and a simple-API parse with a config
to "parse -f json -", if the parse tree of the CLI run is the tree of the
call. Each other config call is an error.

T20 (trace oracle and case runner, extension 5) maps a sqlfluff command that a
node runs without CliRunner.invoke (Command.main) to the CLI case of its argv,
with its exit code and the files of its temporary folder (no stdout or
stderr), and a get_config call that returns to "lint [options] -", if each
get_config call of the CLI run of the trace gives the same config. Each other
command or get_config call is an error.

T21 (trace oracle and case runner, extension 6) maps a CLI or command call in
the sqlfluff root with a temporary folder that the case cannot run in the
folder (other arguments are paths in the root, or a config file in the folder
gives other outputs there) to a cwd: sqlfluff case with the folder
(tmp_folder), a file that is not UTF-8 text to its bytes, and a CLI call that
starts the worker processes of the sqlfluff runner (for example "lint
--processes 2") to the CLI case of its argv. Each other process is an error.

A node of the class python-internal must pass and have no traced CLI,
simple-API, command, or get_config call; a Linter or test helper call is
allowed only in a mock or spy node (decision 3), and with the tool sqlfluff
the node can skip with no Rust parser (T8). The oracle fails closed (an
error, not a status) on a process that it cannot trace, on an untraced call,
on a call or a node outside the requested nodes, on a node that the report
has and the trace does not, and on an input that it cannot map to a case.
"""

import json
import posixpath
import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from ..cases import FAIL, PASS
from ..paths import REPO_ROOT
from .asserts import AssertSourceError, find_asserts
from .caseformat import SQLFLUFF_VERSION, TMP_MARK, Case, Node
from .runner import (
    API_DIALECT,
    CheckFailed,
    check_files,
    check_violations,
    cli_violations,
    match_text,
    tree_failures,
)

KIND = "sqll-s7-tests-oracle"
FORMAT = 1
TRACE_KIND = "sqll-s7-tests-trace"
TRACE_FORMAT = 1
TOOLS = ("sqlfluff", "sqlfluff-rs")
RUST_TOOL = "sqlfluff-rs"
INTERNAL = "python-internal"
ROOT_MARK = "{sqlfluff}"
OUTCOMES = {"passed": PASS, "failed": FAIL}
NOT_REPRODUCED = REPO_ROOT / "docs" / "decisions" / "s7-tests-not-reproduced.md"
HARNESS_NOT_REPRODUCED = REPO_ROOT / "harness" / "not-reproduced.md"
# The section of harness/not-reproduced.md that makes the S7 record a part
# of the record of PROCESS.md rule 7 (decision 4).
POINTER_SECTION = "## S7 test conversion"
_ROW = re.compile(r"^\|\s*`([^`]+)`\s*\|\s*`([^`]+)`\s*\|(.+)\|\s*$")


class OracleError(Exception):
    """The oracle cannot map a traced call to a case, or a check to an
    output."""


@dataclass
class Record:
    """A row of the not-reproduced record: an assert that no check cites."""

    node: str
    assert_id: str
    reason: str


@dataclass
class NotReproduced:
    records: list[Record]
    pointer: bool  # harness/not-reproduced.md points to the record
    errors: list[str] = field(default_factory=list)


def load_not_reproduced(
    path: Path = NOT_REPRODUCED, harness_file: Path = HARNESS_NOT_REPRODUCED
) -> NotReproduced:
    """Read the rows of the "## Records" section. A line of the section that
    starts with "|" and is not the header, the rule, or a row of 3 cells is
    an error."""
    text = path.read_text(encoding="utf8")
    errors = []
    records = []
    lines = text.splitlines()
    try:
        start = lines.index("## Records") + 1
    except ValueError:
        errors.append(f"{path.name}: no '## Records' section")
        start = len(lines)
    for line in lines[start:]:
        if line.startswith("## "):
            break
        if not line.startswith("|"):
            continue
        if line.startswith("| Node |") or set(line) <= set("|- "):
            continue
        match = _ROW.match(line)
        if match is None:
            errors.append(f"{path.name}: not a record row: {line}")
            continue
        records.append(Record(match[1], match[2], match[3].strip()))
    pointer = has_pointer(harness_file.read_text(encoding="utf8"), path.name)
    return NotReproduced(records, pointer, errors)


def has_pointer(text: str, name: str) -> bool:
    """True if the text has the section POINTER_SECTION with a Markdown link
    to the record file name (decision 4)."""
    lines = text.splitlines()
    if POINTER_SECTION not in lines:
        return False
    body = []
    for line in lines[lines.index(POINTER_SECTION) + 1 :]:
        if line.startswith("## "):
            break
        body.append(line)
    link = re.compile(r"\]\(([^)\s]*/)?" + re.escape(name) + r"\)")
    return link.search(" ".join(body)) is not None


# Inputs.

# The .sqlfluff file of a case that maps a Linter string call, and the names
# of the files that the CLI reads as config or ignore files in a folder.
CONFIG_FILE = ".sqlfluff"
CONFIG_FILES = frozenset(
    {
        ".sqlfluff",
        "setup.cfg",
        "tox.ini",
        "pep8.ini",
        "pyproject.toml",
        ".sqlfluffignore",
    }
)
# The file name of a Linter string call with no name, and the name that the
# CLI gives to stdin.
STRING_FNAME = "<string input>"
STDIN_FNAME = "stdin"
# The options of a Linter string method that the map allows: only these
# values (and any fix).
STRING_OPTIONS = {
    "lint_string": {"fname": STRING_FNAME, "config": None, "encoding": "utf8"},
    "lint_string_wrapped": {"fname": STRING_FNAME, "stdin_filename": None},
}
# The lint options that give an override of a Linter config to a Linter path
# call (sqlfluff.cli.commands.get_config: the options are overrides).
OVERRIDE_OPTIONS = {
    "dialect": "--dialect",
    "rules": "--rules",
    "exclude_rules": "--exclude-rules",
}
# The Linter arguments that FluffConfig.from_kwargs makes into these
# overrides (a list of rules becomes a text with commas).
LINTER_KWARGS = tuple(OVERRIDE_OPTIONS)
# The test helpers of sqlfluff.utils.testing.rules that the oracle maps: the
# kind and the method of the one inner call of each, and the helper argument
# that is the path and the config of that call.
HELPER_CALLS = {
    "assert_rule_raises_violations_in_file": {
        "kind": "linter",
        "method": "lint_path",
        "path": "fpath",
        "config": "fluff_config",
    },
}
# The functions of the CLI that load and check its config: each command loads
# it with FluffConfig.from_root (require_dialect=False) and checks the dialect
# later with FluffConfig.verify_dialect_specified (T19).
CONFIG_CHECKS = ("FluffConfig.from_root", "FluffConfig.verify_dialect_specified")
# The functions whose error the oracle maps to a CLI case, if the CLI run of
# the trace gives the same error (an error call), each with the functions of
# the CLI run that can give it. A config string of FluffConfig.from_string is
# its .sqlfluff file (T8), and its overrides are lint options (T19). The
# configs and overrides of FluffConfig are a .sqlfluff file, and the arguments
# of FluffConfig.from_kwargs are lint options (T19: trace oracle and case
# runner, extension 4).
ERROR_FUNCTIONS = {
    "RuleSet.get_rulepack": ("RuleSet.get_rulepack",),
    "Linter": ("Linter",),
    "FluffConfig.from_string": CONFIG_CHECKS,
    "FluffConfig": CONFIG_CHECKS,
    "FluffConfig.from_kwargs": CONFIG_CHECKS,
}
# The names that FluffConfig gives to its configs and overrides in an error
# message (validate_config_dict). The CLI loads them from the .sqlfluff file
# of the case, so its message names that file (T19).
INPUT_NAMES = ("<provided configs>", "<provided overrides>")
# The skip reason of a node that needs sqlfluffrs (the Rust dispatch tests).
# A python-internal node can have it with the tool sqlfluff (T8).
RUST_ONLY_SKIP = "Skipped: Rust parser not available"


@dataclass
class Mapped:
    """One case of a traced call: the case inputs, and the outputs in the
    form that failed_checks reads. A cli case has the outputs exit_code,
    stdout, stderr, records (the lint records, if not from stdout), files
    (the files of the temporary folder after the call), and exception.

    A case of a templater call that returned also has: required, the parse
    tree check that the case must have ("templated" or "source_slices"),
    and templated, the templated text that the call returned. The value of
    a "templated" check must be that text."""

    what: str
    inputs: dict[str, Any]
    outputs: dict[str, Any] | None = None
    raised: str | None = None
    outputs_error: str | None = None
    required: str | None = None
    templated: str | None = None
    # Why the case of a call in the sqlfluff root with a temporary folder
    # runs in the root and not in the folder (T21): the error of a cwd: tmp
    # case of the call.
    in_root: str | None = None


def case_inputs(case: Case) -> dict[str, Any]:
    """The inputs of a case, in the form of the traced inputs."""
    if case.run == "cli":
        return {
            "run": "cli",
            "argv": list(case.argv),
            "stdin": case.stdin or "",
            "cwd": case.cwd,
            "tmp_folder": case.tmp_folder,
            "files": dict(case.files),
        }
    return {
        "run": "api",
        "function": case.function,
        "sql": case.sql,
        "dialect": case.dialect or API_DIALECT,
        "rules": case.rules,
        "exclude_rules": case.exclude_rules,
        "config": case.config,
    }


def _mapped(what: str, call: dict[str, Any], inputs: dict[str, Any], outputs):
    """A Mapped case; outputs(call outputs) gives its outputs."""
    item = Mapped(what, inputs, raised=call.get("raised"))
    item.outputs_error = call.get("outputs_error")
    if "outputs" in call:
        item.outputs = outputs(call["outputs"])
    return item


def _linter_args(linter: dict[str, Any] | None) -> None:
    """The arguments of a Linter: a config, or dialect, rules, and
    exclude_rules. The trace proves that the config of a Linter with these
    arguments is FluffConfig(overrides=<them>) (FluffConfig.from_kwargs);
    the maps then use that config as the config of the Linter."""
    linter = linter or {}
    known = ("config", "kwargs_config", *LINTER_KWARGS)
    others = {k: v for k, v in linter.items() if k not in known and v is not None}
    if others:
        raise OracleError(
            f"Linter arguments {sorted(others)} other than config, dialect, rules,"
            " and exclude_rules"
        )
    given = {k: linter[k] for k in LINTER_KWARGS if linter.get(k) is not None}
    if not given:
        return
    if linter.get("config") is not None:
        raise OracleError(f"a Linter with a config and the arguments {sorted(given)}")
    model = linter.get("kwargs_config")
    if model is None:
        raise OracleError(
            f"a Linter with the arguments {sorted(given)}: the trace has no proof"
            " of its config"
        )
    want = {}
    for key, value in given.items():
        if key == "dialect":
            ok = isinstance(value, str)
        else:
            ok = isinstance(value, list) and all(isinstance(v, str) for v in value)
            value = ",".join(value) if ok else value
        if not ok:
            raise OracleError(f"the Linter argument {key}={value!r}")
        if value:
            want[key] = value
    if model["values"] != want:
        raise OracleError(
            f"the Linter arguments {given} give the overrides {model['values']},"
            f" not {want}"
        )
    _override_options(model)


def _cli_outputs(out: dict[str, Any]) -> dict[str, Any]:
    return {
        "exit_code": out["exit_code"],
        "stdout": out["stdout"],
        "stderr": out["stderr"],
        "records": None,
        "files": out.get("files"),
        "exception": out.get("exception"),
    }


# The kinds of a new Python process that starts in a CLI call (T21;
# scripts/s7-tests/trace/s7trace.py): a worker process of a multiprocessing
# pool, and the resource tracker of multiprocessing, which the first pool of
# a Python process starts.
WORKER = "worker"
TRACKER = "tracker"


def _pool_processes(call: dict[str, Any]) -> None:
    """The new Python processes of a CLI call (T21). The sqlfluff runner
    makes a pool of worker processes for more than one process (for example
    "lint --processes 2"); they are a part of the command, as in a run of
    the binary. The trace records the size of each such pool of the call
    (pools) and the kind of each new Python process that started in the call
    (processes). The map holds only if each process is a pool worker or the
    resource tracker, and the call has no more workers than its pools have
    (a worker that the pool stops before it starts Python has no record).
    Thus a process of the node that is not of the command is an error."""
    processes = call.get("processes") or []
    if not processes:
        return
    kinds = [p.get("kind") if isinstance(p, dict) else None for p in processes]
    other = [k for k in kinds if k not in (WORKER, TRACKER)]
    if other:
        raise OracleError(
            f"the CLI call starts {len(other)} Python processes that are not"
            " worker processes of a pool of the sqlfluff runner"
        )
    pools = call.get("pools") or []
    if not isinstance(pools, list) or not all(type(n) is int and n > 0 for n in pools):
        raise OracleError(f"the worker pools {pools!r} of the CLI call")
    workers = kinds.count(WORKER)
    if workers > sum(pools):
        raise OracleError(
            f"the CLI call starts {workers} worker processes, but the pools of the"
            f" sqlfluff runner in the call have {sum(pools)} processes"
        )
    if kinds.count(TRACKER) > 1:
        raise OracleError(
            f"the CLI call starts {kinds.count(TRACKER)} resource trackers, not 1"
        )


def _cli(call: dict[str, Any], what: str = "CLI call", outputs=_cli_outputs):
    """A CLI call. In the sqlfluff root it is a cwd: sqlfluff case. With a
    temporary folder of the node (in an argument or as the working folder)
    it is a cwd: tmp case with the files of the folder, or (T21) a cwd:
    sqlfluff case with the folder (tmp_folder), if the call ran in the root
    and the case cannot run in the folder."""
    inputs = call["inputs"]
    if inputs["unsupported"]:
        raise OracleError("; ".join(inputs["unsupported"]))
    _pool_processes(call)
    cwd = inputs["cwd"]
    mapped = {
        "run": "cli",
        "argv": inputs["argv"],
        "stdin": inputs["stdin"] or "",
        "cwd": "sqlfluff" if cwd == ROOT_MARK else cwd,
        "files": {},
    }
    tmp = inputs.get("tmp")
    in_root = None
    if tmp is not None:
        if tmp["outer_config"]:
            raise OracleError(
                "a folder above the temporary folder has a sqlfluff config"
                f" {tmp['outer_config']}"
            )
        if cwd == ROOT_MARK:
            in_root = _in_root(call, tmp)
        elif cwd != TMP_MARK:
            raise OracleError(f"a CLI call in the folder {cwd} with a temporary folder")
        if in_root is None:
            mapped["cwd"] = "tmp"
        else:
            mapped["tmp_folder"] = True
        mapped["files"] = dict(tmp["files"])
    item = _mapped(what, call, mapped, outputs)
    item.in_root = in_root
    return [item]


def _in_root(call: dict[str, Any], tmp: dict[str, Any]) -> str | None:
    """For a CLI call in the sqlfluff root with a temporary folder: None if
    the case runs in the folder (cwd: tmp), else the reason why it runs in
    the sqlfluff root with the folder (tmp_folder, T21). The reason is the
    error of a cwd: tmp case of the call (check_node).

    The case runs in the folder only if that run is the call: no other
    argument is a path in the sqlfluff root, and, if the folder has a config
    or ignore file, the run of the call in the folder gives each output of
    the call (T18, _cwd_proof: the CLI reads a config file in the working
    folder for each file, and a config file in another folder only for the
    files in it). Else the case is the call as it ran: in the sqlfluff root,
    with the folder as {tmp} in its argv.

    The run in the folder is no proof for a call with a worker pool of the
    sqlfluff runner: the order of the files in its output can change between
    2 runs. Such a call with a config or ignore file in the folder is always
    a case in the sqlfluff root."""
    if tmp["cwd_paths"]:
        return (
            f"the arguments {tmp['cwd_paths']} are paths in the sqlfluff root; the"
            " case runs in the temporary folder"
        )
    configs = sorted(n for n in tmp["files"] if PurePosixPath(n).name in CONFIG_FILES)
    if configs:
        if call.get("pools"):
            return (
                f"the temporary folder has the config or ignore files {configs},"
                " and the call has a worker pool: the order of the files in its"
                " output can change between 2 runs, so the run of the call in the"
                " folder is no proof of a case in the folder"
            )
        try:
            _cwd_proof(call, configs)
        except OracleError as exc:
            return str(exc)
    return None


def _command_outputs(out: dict[str, Any]) -> dict[str, Any]:
    """The outputs of a command call (T20): the exit code of its SystemExit,
    the files of its temporary folder, and an exception. The command wrote
    to the streams of the node, which the trace does not read: the case has
    no stdout and no stderr (a check of them is an error)."""
    if out.get("returned"):
        raise OracleError(
            "the command returned with no SystemExit; the map knows only a"
            " command that exits, as the binary does"
        )
    return {
        "exit_code": out["exit_code"],
        "stdout": None,
        "stderr": None,
        "records": None,
        "files": out.get("files"),
        "exception": out.get("exception"),
    }


def _command(call: dict[str, Any]) -> list[Mapped]:
    """A sqlfluff command that a node runs without CliRunner.invoke (T20:
    Command.main, for example lint([...]) or fix([...])) as the CLI case of
    its argv, with the rules of a CLI call (_cli). The trace marks each input
    that the case cannot give (unsupported): no args, other arguments of
    Command.main, the argument "-" (the stdin of the node), the environment
    variable NO_COLOR, and a unittest.mock patch of the node."""
    if call["inputs"].get("stdin") is not None:
        raise OracleError("a command call with a stdin")
    return _cli(call, "command call", _command_outputs)


CWD_OUTPUTS = ("exit_code", "stdout", "stderr", "files", "exception")


def _cwd_proof(call: dict[str, Any], configs: list[str]) -> None:
    """A CLI call in the sqlfluff root with config or ignore files in its
    temporary folder (T18). The trace ran the call again in a copy of the
    folder, with the copy as the working folder (cwd_outputs). The case runs
    so; the map holds only if that run gives each output of the call."""
    where = f"the temporary folder has the config or ignore files {configs}"
    if "outputs" not in call:
        raise OracleError(f"{where}, and the call has no outputs")
    outputs = call["outputs"]
    proof = outputs.get("cwd_outputs")
    if proof is None:
        raise OracleError(
            f"{where}; the case runs in the folder, the call did not, and the"
            " trace has no run of the call in the folder"
        )
    if "error" in proof:
        raise OracleError(
            f"{where}; the run of the call in the folder: {proof['error']}"
        )
    different = [k for k in CWD_OUTPUTS if outputs.get(k) != proof.get(k)]
    if different:
        raise OracleError(
            f"{where}; the run of the call in the folder gives other outputs:"
            f" {different}"
        )


def _linter_path(call: dict[str, Any]) -> list[Mapped]:
    """A Linter path call as the CLI case that it is: "lint -f json PATH...".

    The mapping holds for a Linter made with
    FluffConfig.from_path(<folder of the path>) and no other argument, or
    with a config from overrides only (the overrides become lint options),
    and for a path method with no option. Else OracleError.
    """
    inputs = call["inputs"]
    paths = inputs["paths"]
    if inputs["options"]:
        raise OracleError(f"Linter.{inputs['method']} options {inputs['options']}")
    linter = inputs["linter"] or {}
    _linter_args(linter)
    source = linter.get("config") or {}
    options: list[str] = []
    if source.get("method") == "from_path" and set(source["args"]) == {"path"}:
        folder = source["args"]["path"]
        if len(paths) != 1 or posixpath.dirname(paths[0]) != folder:
            raise OracleError(
                f"Linter config from_path({folder!r}) is not the folder of {paths}"
            )
    elif "overrides" in inputs and source.get("method") != "from_path":
        options = _override_options(inputs["overrides"])
    else:
        raise OracleError(
            f"a Linter config from {source}; the oracle maps only"
            " FluffConfig.from_path(<folder>) and a config from overrides"
        )
    mapped = {
        "run": "cli",
        "argv": ["lint", "-f", "json", *options, *paths],
        "stdin": "",
        "cwd": "sqlfluff" if inputs["cwd"] == ROOT_MARK else inputs["cwd"],
        "files": {},
    }

    def outputs(out: dict[str, Any]) -> dict[str, Any]:
        return {
            "exit_code": out["exit_code"],
            "stdout": None,
            "stderr": None,
            "records": out["records"],
            "files": None,
        }

    return [_mapped("Linter call", call, mapped, outputs)]


def _override_options(model: dict[str, Any]) -> list[str]:
    """The lint options of the overrides of a Linter config. The trace
    proves that the config is FluffConfig(overrides=<them>)."""
    if model["extra_config_path"] is not None or model["ignore_local_config"]:
        raise OracleError(
            "a Linter config with extra_config_path or ignore_local_config"
        )
    if model["proof"]:
        raise OracleError(
            "the Linter config is not FluffConfig(overrides=<its overrides>):"
            f" the keys {model['proof']} are different"
        )
    values = model["values"]
    unknown = sorted(set(values) - set(OVERRIDE_OPTIONS))
    if unknown:
        raise OracleError(
            f"the overrides {unknown}; the map knows only {list(OVERRIDE_OPTIONS)}"
        )
    options = []
    for key, option in OVERRIDE_OPTIONS.items():
        if key in values:
            if not isinstance(values[key], str) or not values[key]:
                raise OracleError(f"the override {key}={values[key]!r} is not a text")
            options += [option, values[key]]
    return options


def _stdin_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if len(records) != 1 or records[0]["filepath"] != STRING_FNAME:
        raise OracleError(f"{len(records)} lint records, not 1 of {STRING_FNAME!r}")
    return [{**records[0], "filepath": STDIN_FNAME}]


def _without_fixes(records: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    return [
        [
            {k: v for k, v in violation.items() if k != "fixes"}
            for violation in r["violations"]
        ]
        for r in records
    ]


def _linter_string(
    call: dict[str, Any], parts: tuple[str, ...]
) -> list[Mapped | OracleError]:
    """A Linter string call (Linter.lint_string, lint_string_wrapped) as CLI
    cases on stdin in a temporary folder with the .sqlfluff file of the
    config model. parts: "lint" ("lint -f json -") and "fix" ("fix -")."""
    inputs = call["inputs"]
    method = inputs["method"]
    if method not in STRING_OPTIONS:
        raise OracleError(f"the Linter method {method!r}")
    _linter_args(inputs["linter"])
    options = dict(inputs["options"])
    fix = options.pop("fix")
    if not isinstance(fix, bool):
        raise OracleError(f"Linter.{method} fix={fix!r}")
    allowed = STRING_OPTIONS[method]
    for key, value in options.items():
        if key not in allowed or allowed[key] != value:
            raise OracleError(
                f"Linter.{method} option {key}={value!r}; the oracle maps only"
                " the default"
            )
    if inputs["cwd"] != ROOT_MARK:
        raise OracleError(f"a Linter string call in the folder {inputs['cwd']}")
    if inputs["config_changed"]:
        raise OracleError("the config of the Linter changed after the Linter was made")
    model = inputs["config_file"]
    if "error" in model:
        raise OracleError(f"the config of the Linter: {model['error']}")
    if inputs["config_proof"]:
        raise OracleError(
            f"the CLI config from the {CONFIG_FILE} file is not the config of the"
            f" Linter: the keys {inputs['config_proof']} are different"
        )
    sql = inputs["sql"]
    if "\r" in sql:
        raise OracleError("the SQL has a carriage return; the CLI reads stdin as text")
    files = {CONFIG_FILE: model["text"]} if model["text"] else {}
    base = {"run": "cli", "stdin": sql, "cwd": "tmp", "files": files}

    def lint_outputs(out: dict[str, Any]) -> dict[str, Any]:
        lint = out["lint"] if fix else out
        if fix and _without_fixes(out["records"]) != _without_fixes(lint["records"]):
            raise OracleError(
                "the violations of the fix run are not the violations of a lint"
                " run; the lint command cannot show them"
            )
        return {
            "exit_code": 1 if lint["violations"] > 0 else 0,
            "stdout": None,
            "stderr": None,
            "records": _stdin_records(lint["records"]),
            "files": files,
        }

    def fix_outputs(out: dict[str, Any]) -> dict[str, Any]:
        # sqlfluff.cli.commands._stdin_fix with no templater or parse error.
        if out["tmp_prs"]:
            raise OracleError(
                f"{out['tmp_prs']} templater or parse errors; the fix command"
                " does not apply the fixes"
            )
        return {
            "exit_code": 1 if out["unfixable"] else 0,
            "stdout": out["fixed"] if out["fixable"] else sql,
            "stderr": None,
            "records": None,
            "files": files,
        }

    out: list[Mapped | OracleError] = []
    for part in parts:
        if part == "fix" and not fix:
            raise OracleError(f"Linter.{method} with no fix has no fixed SQL")
        argv, outputs = (
            (["lint", "-f", "json", "-"], lint_outputs)
            if part == "lint"
            else (["fix", "-"], fix_outputs)
        )
        try:
            out.append(
                _mapped("Linter string call", call, {**base, "argv": argv}, outputs)
            )
        except OracleError as exc:
            out.append(exc)
    return out


def _api(call: dict[str, Any]) -> list[Mapped | OracleError]:
    inputs = call["inputs"]
    if inputs["cwd"] != ROOT_MARK:
        raise OracleError(f"a simple-API call in the folder {inputs['cwd']}")
    if inputs.get("config") is not None:
        if inputs["function"] == "parse":
            return _api_parse(call)
        return _api_config(call)
    for key in ("config_path", "fix_even_unparsable"):
        if inputs.get(key) is not None:
            raise OracleError(
                f"simple-API argument {key}={inputs[key]!r}; the oracle"
                " maps only the default"
            )
    mapped = {
        "run": "api",
        "function": inputs["function"],
        "sql": inputs["sql"],
        "dialect": inputs["dialect"] or API_DIALECT,
        "rules": inputs["rules"],
        "exclude_rules": inputs["exclude_rules"],
        "config": None,
    }
    return [_mapped("simple-API call", call, mapped, lambda out: out)]


def _api_config(call: dict[str, Any]) -> list[Mapped | OracleError]:
    """A simple-API lint or fix with a config. sqlfluff.api.simple then uses
    only the config (not dialect, rules, exclude_rules, or config_path) and
    calls Linter(config=config).lint_string_wrapped(sql, fix=<fix>). The
    trace records that inner call; the case is its lint or fix case."""
    inputs = call["inputs"]
    function = inputs["function"]
    for key in ("config_path", "fix_even_unparsable"):
        if inputs.get(key) is not None:
            raise OracleError(
                f"simple-API argument {key}={inputs[key]!r} with a config; the"
                " oracle maps only the default"
            )
    if function not in ("lint", "fix"):
        raise OracleError(f"the simple-API function {function} with a config")
    inner = call.get("inner") or []
    if "raised" in call and not inner:
        return [Mapped("simple-API call", {}, raised=call["raised"])]
    if len(inner) != 1 or inner[0]["kind"] != "linter_string":
        raise OracleError(
            f"a simple-API call with a config has {len(inner)} inner calls, not 1"
            " Linter string call"
        )
    sub = inner[0]
    sub_inputs = sub.get("inputs", {})
    fix = function == "fix"
    if (
        sub_inputs.get("method") != "lint_string_wrapped"
        or sub_inputs.get("sql") != inputs["sql"]
        or sub_inputs.get("options", {}).get("fix") is not fix
    ):
        raise OracleError("the inner Linter call is not the call of the simple API")
    part = "fix" if fix else "lint"
    mapped = _linter_string(sub, (part,))[0]
    if isinstance(mapped, OracleError):
        raise mapped
    mapped.what = "simple-API call"
    if "raised" in call:
        mapped.raised = call["raised"]
    elif mapped.outputs is not None and "outputs" in call:
        got = call["outputs"]
        want = (
            mapped.outputs["stdout"]
            if fix
            else mapped.outputs["records"][0]["violations"]
        )
        if got != want:
            raise OracleError(
                f"the simple-API {function} gives {got!r}, not the {part} output"
                " of the CLI model"
            )
    return [mapped]


# The argv of the case of a simple-API parse with a config (T19).
PARSE_ARGV = ("parse", "-f", "json", "-")


def _api_parse(call: dict[str, Any]) -> list[Mapped]:
    """A simple-API parse with a config (T19: trace oracle and case runner,
    extension 4). sqlfluff.api.simple then uses only the config (not dialect
    or config_path) and calls Linter(config=config).parse_string(sql). The
    case is "parse -f json -" with the SQL on stdin in a temporary folder with
    the .sqlfluff file of the config model. The trace ran that case in
    process (cli); the map holds only if the config model maps the config,
    the CLI loads that file as the same config, the call returned, and the
    parse tree of the CLI run is the tree that the call returned."""
    inputs = call["inputs"]
    if inputs.get("config_path") is not None:
        raise OracleError(
            f"simple-API argument config_path={inputs['config_path']!r} with a"
            " config; the oracle maps only the default"
        )
    model = inputs.get("config_file")
    if model is None:
        raise OracleError("a simple-API parse with a config has no config model")
    if "error" in model:
        raise OracleError(f"the config of the simple-API parse: {model['error']}")
    if inputs["config_proof"]:
        raise OracleError(
            f"the CLI config from the {CONFIG_FILE} file is not the config of the"
            f" call: the keys {inputs['config_proof']} are different"
        )
    sql = inputs["sql"]
    if not isinstance(sql, str) or "\r" in sql:
        raise OracleError(
            "the SQL is not text with no carriage return; the CLI reads stdin as text"
        )
    if "raised" in call:
        raise OracleError(
            f"the simple-API parse with a config raised {call['raised']}; the"
            " parse command shows no such error"
        )
    proof = call.get("cli")
    if proof is None or "outputs" not in call:
        raise OracleError("the trace has no CLI run of the simple-API parse")
    if "error" in proof:
        raise OracleError(f"the CLI run of the simple-API parse: {proof['error']}")
    files = {CONFIG_FILE: model["text"]} if model["text"] else {}
    if proof["argv"] != list(PARSE_ARGV) or proof["files"] != files:
        raise OracleError(
            f"the trace ran {proof['argv']} with the files {sorted(proof['files'])},"
            f" not the case of the map"
        )
    want = [{"filepath": STDIN_FNAME, "segments": call["outputs"]}]
    try:
        got = json.loads(proof["stdout"])
    except ValueError:
        got = None
    if proof.get("exception") or proof["stdin"] != sql or got != want:
        raise OracleError(
            "the parse tree of the CLI run is not the parse tree that the"
            " simple-API parse returned"
        )
    mapped = {
        "run": "cli",
        "argv": list(PARSE_ARGV),
        "stdin": sql,
        "cwd": "tmp",
        "files": files,
    }
    outputs = {
        "exit_code": proof["exit_code"],
        "stdout": proof["stdout"],
        "stderr": proof["stderr"],
        "records": None,
        "files": proof["files_after"],
        "exception": None,
    }
    return [Mapped("simple-API call", mapped, outputs)]


# The templater map. The templaters that the map knows, the SQL file of a
# case, and the argv of the cases of each result of a process() call
# (scripts/s7-tests/trace-nodes has the same table): a call that returns
# gives the templated text case and the source slices case; a templater
# error gives the TMP violation of lint; a large file skip and each other
# error give the stderr and the exit code of parse.
TEMPLATERS = ("placeholder", "python")
TEMPLATER_SQL = "case.sql"
TEMPLATER_CASES = {
    "returned": (
        ("parse", "-f", "json", TEMPLATER_SQL),
        ("parse", "-f", "json", "-m", TEMPLATER_SQL),
    ),
    "templater_error": (("lint", "-f", "json", TEMPLATER_SQL),),
    "skip_file": (("parse", "-f", "json", TEMPLATER_SQL),),
    "other_error": (("parse", "-f", "json", TEMPLATER_SQL),),
}
# The parse tree check that each case of a call that returns must have, in
# the order of TEMPLATER_CASES["returned"]. Without it, a case of the call
# would not test the templated text or the source slices.
TEMPLATER_TREE_CHECKS = ("templated", "source_slices")


def _templater(call: dict[str, Any]) -> list[Mapped]:
    """A process() call of a templater as its CLI cases: cwd tmp, the files
    .sqlfluff (the config model of the call) and case.sql (in_str), and the
    argv of the result of the call. The outputs are those of the CLI runs of
    the trace. Fail closed (OracleError) on a templater that the map does
    not know, on an input that the trace marks, on a config that the model
    does not map, and on each difference of the proof."""
    inputs = call["inputs"]
    name = inputs["templater"]
    if name not in TEMPLATERS:
        raise OracleError(
            f"a process() call of the templater {name!r}; the map knows only"
            f" {list(TEMPLATERS)}"
        )
    if inputs["unsupported"]:
        raise OracleError("; ".join(inputs["unsupported"]))
    model = inputs["config_file"]
    if "error" in model:
        raise OracleError(f"the config of the templater call: {model['error']}")
    if call.get("proof_error"):
        raise OracleError(f"the trace could not prove the map: {call['proof_error']}")
    kind = call.get("error_kind", "returned") if "raised" in call else "returned"
    if kind not in TEMPLATER_CASES:
        raise OracleError(f"a templater call with the result {kind!r}")
    want = [list(argv) for argv in TEMPLATER_CASES[kind]]
    runs = call.get("cases") or []
    if [r["argv"] for r in runs] != want:
        raise OracleError(
            f"the trace ran the cases {[r['argv'] for r in runs]}, not the cases"
            f" {want} of the map"
        )
    if call.get("proof") is None or call["proof"]:
        raise OracleError(
            "the templater result of the CLI case is not the result of the call:"
            f" {call.get('proof')}"
        )
    files = {CONFIG_FILE: model["text"], TEMPLATER_SQL: inputs["in_str"]}
    required: tuple[str | None, ...] = (None,) * len(runs)
    templated = None
    if kind == "returned":
        templated = (call.get("outputs") or {}).get("templated")
        if not isinstance(templated, str):
            raise OracleError("a templater call that returned has no templated text")
        required = TEMPLATER_TREE_CHECKS
    out = []
    for run, argv, check in zip(runs, want, required, strict=True):
        if run["outer_config"]:
            raise OracleError(
                "a folder above the case folder has a sqlfluff config"
                f" {run['outer_config']}"
            )
        # An uncaught exception of the CLI is the expected result only if
        # the call raised it too (other_error); the proof compares them.
        exception = None if kind == "other_error" else run.get("exception")
        inputs_of = {"run": "cli", "argv": argv, "stdin": "", "cwd": "tmp"}
        out.append(
            Mapped(
                "templater call",
                {**inputs_of, "files": dict(files)},
                outputs={
                    "exit_code": run["exit_code"],
                    "stdout": run["stdout"],
                    "stderr": run["stderr"],
                    "records": None,
                    "files": run["files"],
                    "exception": exception,
                },
                required=check,
                templated=templated,
            )
        )
    return out


def _helper(call: dict[str, Any]) -> list[Mapped | OracleError]:
    """A test helper call (HELPER_CALLS) as the case of its one inner call.
    The inner call must have the path and the config of the helper
    arguments. The asserts finder gives the checks of the helper; the case
    checks are a model of them (limit 3 of the design record)."""
    inputs = call["inputs"]
    name = inputs["function"]
    helper = HELPER_CALLS.get(name)
    if helper is None:
        raise OracleError(
            f"the test helper {name}; the oracle maps only {sorted(HELPER_CALLS)}"
        )
    if inputs["cwd"] != ROOT_MARK:
        raise OracleError(f"a test helper call in the folder {inputs['cwd']}")
    inner = call.get("inner") or []
    if "raised" in call and not inner:
        raise OracleError(f"the test helper {name} raised {call['raised']}")
    if len(inner) != 1 or inner[0]["kind"] != helper["kind"]:
        raise OracleError(
            f"the test helper {name} has {len(inner)} inner calls, not 1 call of"
            f" the kind {helper['kind']}"
        )
    sub = inner[0]
    sub_inputs = sub.get("inputs", {})
    args = inputs["args"]
    if (
        sub_inputs.get("method") != helper["method"]
        or sub_inputs.get("paths") != [args[helper["path"]]]
        or (sub_inputs.get("linter") or {}).get("config") != args[helper["config"]]
    ):
        raise OracleError(f"the inner Linter call is not the call of the helper {name}")
    out = map_call(sub)
    for item in out:
        if isinstance(item, Mapped):
            item.what = "test helper call"
    return out


def _same_error(function: str, error: str, cli_error: Any) -> bool:
    """True if the CLI run gives the error of the test: the same type and
    message. For a FluffConfig construction (T19), the message of the CLI can
    name its config file ({tmp}/.sqlfluff) where the message of the test names
    the configs or the overrides (INPUT_NAMES): the case gives them in that
    file."""
    if cli_error == error:
        return True
    if function != "FluffConfig" or not isinstance(cli_error, str):
        return False
    case_file = f"'{TMP_MARK}/{CONFIG_FILE}'"
    return any(
        f"'{name}'" in error and error.replace(f"'{name}'", case_file, 1) == cli_error
        for name in INPUT_NAMES
    )


def _error(call: dict[str, Any]) -> list[Mapped | OracleError]:
    """An error call: a function of ERROR_FUNCTIONS that raised outside each
    traced call (for example in pytest.raises). It is the CLI case "lint
    [options] -" with an empty stdin in a temporary folder with the
    .sqlfluff file of the config, only if the first error of the CLI run of
    the trace is the same error (type and message, _same_error) of a CLI
    function of ERROR_FUNCTIONS for that function."""
    inputs = call["inputs"]
    function = inputs["function"]
    error = call["error"]
    if function not in ERROR_FUNCTIONS:
        reason = inputs.get("no_cli_input")
        raise OracleError(
            f"the error {error!r} of {function}; the oracle maps only an error"
            f" of {list(ERROR_FUNCTIONS)}" + (f" ({reason})" if reason else "")
        )
    if inputs["cwd"] != ROOT_MARK:
        raise OracleError(f"an error call in the folder {inputs['cwd']}")
    proof = call.get("cli")
    if proof is None:
        reason = inputs.get("no_cli_input", "the trace has no CLI run")
        raise OracleError(f"the error {error!r} of {function}: {reason}")
    errors = proof["errors"]
    first = errors[0] if errors else {}
    if first.get("function") not in ERROR_FUNCTIONS[function] or not _same_error(
        function, error, first.get("error")
    ):
        raise OracleError(
            f"the CLI does not give the same error: the test gets {error!r} from"
            f" {function}, the CLI run gets {errors}"
        )
    mapped = {
        "run": "cli",
        "argv": proof["argv"],
        "stdin": proof["stdin"],
        "cwd": "tmp",
        "files": dict(proof["files"]),
    }
    outputs = {
        "exit_code": proof["exit_code"],
        "stdout": proof["stdout"],
        "stderr": proof["stderr"],
        "records": None,
        "files": proof["files_after"],
        "exception": proof.get("exception"),
    }
    return [Mapped("error call", mapped, outputs)]


# The lint options of the arguments of a get_config call (T20;
# scripts/s7-tests/trace-nodes has the same table): a flag for a bool value,
# an option with a text value, "-v" for each level of verbose.
GET_CONFIG_FLAGS = {"nocolor": {True: "--nocolor", False: "--color"}}
GET_CONFIG_TEXTS = {
    "dialect": "--dialect",
    "templater": "--templater",
    "rules": "--rules",
    "exclude_rules": "--exclude-rules",
}


def get_config_argv(inputs: dict[str, Any]) -> list[str]:
    """The argv of the case of a get_config call: "lint [options] -". Each
    CLI command loads its config with get_config and require_dialect=False.
    OracleError for an argument that no option gives."""
    options: list[str] = []
    extra = inputs["extra_config_path"]
    if extra is not None:
        if not isinstance(extra, str) or extra.startswith(TMP_MARK):
            raise OracleError(f"get_config extra_config_path={extra!r}")
        options += ["--config", extra]
    ignore = inputs["ignore_local_config"]
    if ignore is True:
        options.append("--ignore-local-config")
    elif ignore is not False:
        raise OracleError(f"get_config ignore_local_config={ignore!r}")
    kwargs = inputs["kwargs"]
    if kwargs.get("require_dialect", True) is not False:
        raise OracleError(
            "get_config with require_dialect=True: each CLI command loads its"
            " config with require_dialect=False"
        )
    for key, value in kwargs.items():
        if key == "require_dialect" or value is None:
            continue
        if key in GET_CONFIG_FLAGS and type(value) is bool:
            options.append(GET_CONFIG_FLAGS[key][value])
        elif key == "verbose" and type(value) is int and value > 0:
            options.append("-" + "v" * value)
        elif key in GET_CONFIG_TEXTS and isinstance(value, str) and value:
            options += [GET_CONFIG_TEXTS[key], value]
        else:
            raise OracleError(
                f"the get_config argument {key}={value!r}: no lint option of the"
                " map gives it"
            )
    return ["lint", *options, "-"]


def _config_text(config: Any) -> str:
    """A config as a text with its keys in order. 2 configs are the same only
    if their texts are the same: thus True is not 1, and 1 is not 1.0 (in
    Python they are equal)."""
    return json.dumps(config, sort_keys=True)


def _config_differences(got: dict[str, Any], want: dict[str, Any]) -> list[str]:
    """The keys (joined with ":") whose values are different (_config_text).
    The list can be empty for 2 configs that are not the same (2 keys with
    ":" that give the same joined key)."""

    def leaves(value: Any, prefix: str = "") -> dict[str, str]:
        if isinstance(value, dict) and value:
            out: dict[str, str] = {}
            for key, item in value.items():
                out.update(leaves(item, f"{prefix}{key}:"))
            return out
        return {prefix.rstrip(":"): _config_text(value)}

    left, right = leaves(got), leaves(want)
    return sorted(k for k in set(left) | set(right) if left.get(k) != right.get(k))


def _config(call: dict[str, Any]) -> list[Mapped]:
    """A get_config call of a node (T20) as the CLI case "lint [options] -"
    with an empty stdin in the sqlfluff root (get_config_argv). The trace ran
    that case in process (cli) and recorded the config of each get_config
    call of the run; the map holds only if the call returned, the run has a
    get_config call, and each config of the run is the config that the call
    returned (the values, the overrides, extra_config_path, and
    ignore_local_config). The outputs of the case are those of that run."""
    inputs = call["inputs"]
    if "raised" in call:
        raise OracleError(
            f"the get_config call raised {call['raised']}; the map knows only a"
            " call that returns"
        )
    if inputs["cwd"] != ROOT_MARK:
        raise OracleError(f"a get_config call in the folder {inputs['cwd']}")
    argv = get_config_argv(inputs)
    if "outputs" not in call:
        reason = call.get("outputs_error", "the trace has no config of the call")
        raise OracleError(f"the trace could not read the config of the call: {reason}")
    proof = call.get("cli")
    if proof is None:
        reason = inputs.get("no_cli_input", "the trace has no CLI run")
        raise OracleError(f"the get_config call: {reason}")
    if "error" in proof:
        raise OracleError(f"the CLI run of the get_config call: {proof['error']}")
    if proof["argv"] != argv or proof["stdin"] != "":
        raise OracleError(
            f"the trace ran {proof['argv']} with the stdin {proof['stdin']!r}, not"
            f" the case {argv} of the map with an empty stdin"
        )
    if proof.get("exception"):
        raise OracleError(
            f"the CLI run of the get_config call raised {proof['exception']}"
        )
    configs = proof.get("configs") or []
    if not configs:
        raise OracleError("the CLI run of the get_config call has no get_config call")
    for i, config in enumerate(configs):
        if _config_text(config) != _config_text(call["outputs"]):
            different = _config_differences(config, call["outputs"])
            raise OracleError(
                f"get_config call {i} of the CLI run gives another config than the"
                f" call of the node: the keys {different[:10]} are different"
            )
    mapped = {"run": "cli", "argv": argv, "stdin": "", "cwd": "sqlfluff", "files": {}}
    outputs = {
        "exit_code": proof["exit_code"],
        "stdout": proof["stdout"],
        "stderr": proof["stderr"],
        "records": None,
        "files": None,
        "exception": None,
    }
    return [Mapped("get_config call", mapped, outputs)]


# The reads of the result of a fix run with other violations than a lint run
# that the map allows (T22): fix_string, which gives the fixed SQL of the fix
# case. Each other read (for example violations, check_tuples, or
# __iter__) can read the violations of the fix run.
FIX_ONLY_READS = frozenset({"fix_string"})


def _fix_only(call: dict[str, Any]) -> bool:
    """True if a Linter string call with fix=True maps only to its fix case
    (T22): the violations of the fix run are not the violations of a lint run
    (the lint command cannot show them), the call is Linter.lint_string, and
    the trace shows that the node reads only FIX_ONLY_READS of the result
    after the call. False if the violations are the same (or the call has no
    outputs). OracleError for each other call."""
    out = call.get("outputs")
    if out is None or "lint" not in out:
        return False
    if _without_fixes(out["records"]) == _without_fixes(out["lint"]["records"]):
        return False
    where = (
        "the violations of the fix run are not the violations of a lint run;"
        " the lint command cannot show them"
    )
    method = call["inputs"]["method"]
    if method != "lint_string":
        raise OracleError(
            f"{where}, and the trace watches the reads only of the result of"
            f" Linter.lint_string, not of Linter.{method}"
        )
    reads = call.get("reads")
    if not isinstance(reads, list):
        raise OracleError(f"{where}, and the trace has no reads of the result")
    other = sorted(set(reads) - FIX_ONLY_READS)
    if other:
        raise OracleError(
            f"{where}, and the node reads {other} of the result; the map allows"
            f" only {sorted(FIX_ONLY_READS)}"
        )
    return True


def map_call(call: dict[str, Any]) -> list[Mapped | OracleError]:
    """The cases of a traced call, in order. A Linter string call with fix
    gives 2 cases (lint, then fix), or only the fix case (_fix_only, T22);
    each other call gives 1. An item that is an OracleError is a case that
    the oracle cannot map."""
    if "inputs_error" in call:
        raise OracleError(
            f"the trace could not read the inputs: {call['inputs_error']}"
        )
    kind = call["kind"]
    if kind == "cli":
        return _cli(call)
    if kind == "linter":
        return _linter_path(call)
    if kind == "linter_string":
        if not call["inputs"]["options"].get("fix"):
            return _linter_string(call, ("lint",))
        if _fix_only(call):
            return _linter_string(call, ("fix",))
        return _linter_string(call, ("lint", "fix"))
    if kind == "api":
        return _api(call)
    if kind == "templater":
        return _templater(call)
    if kind == "helper":
        return _helper(call)
    if kind == "error":
        return _error(call)
    if kind == "command":
        return _command(call)
    if kind == "config":
        return _config(call)
    raise OracleError(f"a traced call of the unknown kind {kind!r}")


def input_differences(case: Case, mapped: Mapped) -> list[str]:
    want = case_inputs(case)
    got = mapped.inputs
    if want["run"] == "cli" and got.get("run") == "cli":
        # Only a call in the sqlfluff root with a temporary folder gives a
        # case with tmp_folder (T21).
        got = {"tmp_folder": False, **got}
    return [
        f"{key}: the case gives {want.get(key)!r}, the trace {got.get(key)!r}"
        for key in sorted(set(want) | set(got))
        if want.get(key) != got.get(key)
    ]


# Outputs.


def failed_checks(case: Case, mapped: Mapped) -> list[str]:
    """The checks of a case that fail on the traced outputs of its call."""
    if mapped.raised is not None:
        return [f"the call raised {mapped.raised}"]
    if mapped.outputs_error is not None:
        raise OracleError(
            f"the trace could not read the outputs: {mapped.outputs_error}"
        )
    if mapped.outputs is None:
        raise OracleError("the trace has no outputs")
    outputs = mapped.outputs
    checks = case.checks
    failed: list[str] = []
    if case.run == "api":
        if case.function == "fix":
            if outputs != checks["fixed"]:
                failed.append(f"fixed: the text is {outputs!r}")
            return failed
        for i, check in enumerate(checks["violations"]):
            failed += check_violations(f"violations[{i}]", outputs, check)
        return failed
    if outputs["exit_code"] != checks["exit_code"]:
        failed.append(f"exit_code: {outputs['exit_code']}, not {checks['exit_code']}")
    if outputs.get("exception"):
        failed.append(f"the command raised {outputs['exception']}")
    for stream in ("stdout", "stderr"):
        if stream in checks:
            if outputs[stream] is None:
                raise OracleError(f"a {stream} check; a {mapped.what} has no {stream}")
            failed += match_text(stream, outputs[stream], checks[stream])
    if case.has_tmp:
        if outputs["files"] is None:
            raise OracleError("a files check; the trace has no files")
        failed += check_files(case, outputs["files"])
    elif "files" in checks:
        raise OracleError("a files check; the trace has no files")
    if outputs["records"] is not None:
        stdout = json.dumps(outputs["records"])
    else:
        stdout = outputs["stdout"]
    for i, check in enumerate(checks.get("violations", [])):
        if stdout is None:
            raise OracleError(f"a violations check; a {mapped.what} has no lint output")
        try:
            found = cli_violations(stdout, check.get("file"))
        except CheckFailed as exc:
            failed.append(f"violations[{i}]: {exc}")
            continue
        failed += check_violations(f"violations[{i}]", found, check)
    if mapped.required is not None and mapped.required not in checks:
        raise OracleError(
            f"the case of a {mapped.what} that returned has no {mapped.required!r}"
            " check"
        )
    if any(k in checks for k in ("templated", "source_slices")) and stdout is None:
        raise OracleError(f"a parse tree check; a {mapped.what} has no stdout")
    if (
        mapped.templated is not None
        and "templated" in checks
        and checks["templated"] != mapped.templated
    ):
        failed.append(f"templated: the call returned {mapped.templated!r}")
    failed += tree_failures(checks, stdout)
    return failed


# Nodes.


@dataclass
class NodeResult:
    id: str
    pytest: str
    trace: str | None
    report: str | None
    cases: list[dict[str, str]] = field(default_factory=list)
    asserts: int = 0
    not_reproduced: int = 0
    errors: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "pytest": self.pytest,
            "trace": self.trace,
            "report": self.report,
            "cases": self.cases,
            "asserts": self.asserts,
            "not_reproduced": self.not_reproduced,
            "errors": self.errors,
        }


def _trace_errors(data: dict[str, Any]) -> list[str]:
    """A process, an untraced call, or a call input that the trace could not
    read."""
    out = [f"starts a process: {p}" for p in data["processes"]]
    out += [f"an untraced call: {u}" for u in data["untraced"]]
    return out


def _linter_errors(data: dict[str, Any]) -> list[str]:
    """A Linter render or parse outside each traced call: a Linter method
    that the oracle does not map. A python-internal node can have it."""
    return [f"an untraced Linter call: {u}" for u in data.get("untraced_linter", [])]


def check_asserts(
    node: Node, source_root: Path, records: list[Record]
) -> tuple[int, int, list[str]]:
    """(asserts, not reproduced, errors) of check 4 for one node."""
    try:
        found = {a.id for a in find_asserts(source_root, node.id)}
    except (AssertSourceError, OSError, SyntaxError) as exc:
        return 0, 0, [f"the asserts of the source test: {exc}"]
    errors = []
    recorded = {r.assert_id for r in records if r.node == node.id}
    for aid in sorted(found - set(node.asserts) - recorded):
        errors.append(f"assert {aid}: no check cites it and no record has it")
    for aid in sorted(set(node.asserts) - found):
        errors.append(f"cites {aid}, which is not an assert of the source test")
    for aid in sorted(recorded - found):
        errors.append(f"a not-reproduced record of {aid}, not an assert of the test")
    for aid in sorted(recorded & set(node.asserts)):
        errors.append(f"assert {aid}: a check cites it and a record has it")
    return len(found), len(recorded & found), errors


def record_errors(converted: set[str], not_reproduced: NotReproduced) -> list[str]:
    """The errors of the not-reproduced record as a whole: a row that the
    loader cannot read, a row before the pointer section of
    harness/not-reproduced.md (decision 4), a row of a node that is not
    converted."""
    errors = list(not_reproduced.errors)
    if not_reproduced.records and not not_reproduced.pointer:
        errors.append(
            f"{len(not_reproduced.records)} not-reproduced records, but"
            f" {HARNESS_NOT_REPRODUCED.name} has no pointer section to"
            f" {NOT_REPRODUCED.name} (decision 4); no case may use"
            " a record before it"
        )
    for record in not_reproduced.records:
        if record.node not in converted:
            errors.append(
                f"a not-reproduced record of {record.node}, not a converted node"
            )
    return errors


def coverage_errors(
    nodes: list[Node], source_root: Path, not_reproduced: NotReproduced
) -> list[str]:
    """Check 4 with no trace: a check cites each assert of the source test of
    each converted node, or a row of the not-reproduced record has it. Also
    the errors of the record as a whole. The harness runs it before the S7
    cases."""
    errors = record_errors({n.id for n in nodes}, not_reproduced)
    for node in nodes:
        _, _, node_errors = check_asserts(node, source_root, not_reproduced.records)
        errors += [f"{node.id}: {e}" for e in node_errors]
    return errors


def check_node(
    node: Node,
    data: dict[str, Any] | None,
    report_status: str | None,
    source_root: Path,
    records: list[Record],
) -> NodeResult:
    if data is None:
        return NodeResult(
            node.id, "no trace", None, report_status, errors=["not in the trace"]
        )
    result = NodeResult(node.id, data["outcome"], None, report_status)
    result.errors += _trace_errors(data) + _linter_errors(data)
    calls = data["calls"]
    pytest_status = OUTCOMES.get(data["outcome"])
    if pytest_status is None:
        result.errors.append(f"the pytest outcome is {data['outcome']}")
    # The cases of the calls, in order. A call that the oracle cannot map
    # counts as 1 case.
    parts: list[Mapped | OracleError] = []
    for call in calls:
        try:
            parts += map_call(call)
        except OracleError as exc:
            parts.append(exc)
    statuses = []
    for case, part in zip(node.cases, parts, strict=False):
        try:
            if isinstance(part, OracleError):
                raise part
            if part.in_root is not None and case.cwd == "tmp":
                # The case runs in the folder; the call ran in the sqlfluff
                # root, and a run in the folder is not the call (T18, T21).
                raise OracleError(part.in_root)
            diff = input_differences(case, part)
            if diff:
                result.errors += [f"case {case.name}: input {d}" for d in diff]
                continue
            failed = failed_checks(case, part)
        except OracleError as exc:
            result.errors.append(f"case {case.name}: {exc}")
            continue
        status = FAIL if failed else PASS
        statuses.append(status)
        result.cases.append(
            {"name": case.name, "status": status, "reason": "; ".join(failed)}
        )
    if len(parts) > len(node.cases):
        counts = f"{len(calls)} traced calls"
        if len(parts) != len(calls):
            counts += f" ({len(parts)} cases)"
        result.errors.append(f"{counts}, {len(node.cases)} cases: a call has no case")
    elif len(parts) < len(node.cases):
        # A failed node can stop before its last calls. Then a traced case
        # must fail, so that the failure is a failure of a check.
        missing = [c.name for c in node.cases[len(parts) :]]
        if pytest_status == FAIL and FAIL in statuses:
            result.cases += [
                {"name": n, "status": "not traced", "reason": "the node stopped"}
                for n in missing
            ]
        else:
            result.errors.append(f"cases with no traced call: {missing}")
    if not result.errors:
        result.trace = FAIL if FAIL in statuses else PASS
        if result.trace != pytest_status:
            result.errors.append(
                f"check 2: the checks on the traced outputs give {result.trace},"
                f" pytest gives {data['outcome']}"
            )
        if report_status != pytest_status:
            result.errors.append(
                f"check 3: the report gives {report_status}, pytest gives"
                f" {data['outcome']}"
            )
    asserts, not_reproduced, errors = check_asserts(node, source_root, records)
    result.asserts, result.not_reproduced = asserts, not_reproduced
    result.errors += errors
    return result


# The kinds of the traced calls that run the CLI or the simple API: a
# python-internal node must have none (T20 adds the command and get_config
# calls of a node).
CLI_KINDS = ("cli", "api", "command", "config")


def check_internal(
    node_id: str, data: dict[str, Any] | None, tool: str = "sqlfluff"
) -> dict[str, Any]:
    """A python-internal node must pass with no traced CLI or simple-API
    call. A Linter or test helper call is allowed only in a mock or spy node
    (a unittest.mock patch in the node, decision 3). With the tool sqlfluff
    (no sqlfluffrs), a node can skip with RUST_ONLY_SKIP (T8)."""
    if data is None:
        return {
            "id": node_id,
            "pytest": "no trace",
            "calls": {},
            "errors": ["not in the trace"],
        }
    errors = _trace_errors(data)
    calls: dict[str, int] = {}
    for call in data["calls"]:
        calls[call["kind"]] = calls.get(call["kind"], 0) + 1
    for kind in CLI_KINDS:
        if calls.get(kind):
            errors.append(
                f"class {INTERNAL}, but the trace has {calls[kind]} {kind} calls"
            )
    mocks = data.get("mocks", [])
    for kind in sorted(set(calls) - {*CLI_KINDS, "error"}):
        if not mocks:
            errors.append(
                f"class {INTERNAL}, but the trace has {calls[kind]} {kind} calls"
                " and the node patches nothing with unittest.mock"
            )
    for call in data["calls"]:
        if call["kind"] == "error":
            try:
                map_call(call)
            except OracleError:
                continue
            errors.append(
                f"class {INTERNAL}, but the error {call['error']!r} of"
                f" {call['inputs']['function']} maps to a CLI case"
            )
    result: dict[str, Any] = {"id": node_id, "pytest": data["outcome"], "calls": calls}
    if mocks:
        result["mocks"] = mocks
    skipped = data["outcome"] == "skipped"
    if skipped:
        result["skip_reason"] = data.get("skip_reason")
    if skipped and tool != RUST_TOOL and data.get("skip_reason") == RUST_ONLY_SKIP:
        if data["calls"]:
            errors.append(f"skipped with {data['calls']!r} traced calls")
    elif data["outcome"] != "passed":
        errors.append(
            f"the pytest outcome is {data['outcome']}; the trace of a node that"
            " does not pass can be incomplete"
        )
    result["errors"] = errors
    return result


def trace_errors(trace: dict[str, Any], tool: str, requested: list[str]) -> list[str]:
    """The checks of the trace as a whole."""
    errors = []
    if trace.get("kind") != TRACE_KIND or trace.get("format") != TRACE_FORMAT:
        return [f"not a trace of format {TRACE_FORMAT}"]
    if trace["sqlfluff"] != SQLFLUFF_VERSION:
        errors.append(f"the trace is of sqlfluff {trace['sqlfluff']}")
    rust = tool == RUST_TOOL
    if trace["rust"] != rust or (trace["sqlfluffrs"] is None) == rust:
        errors.append(f"the trace is not of the tool {tool}")
    if rust:
        runs = trace["parse_runs"] or {}
        if runs.get("Parser", 0) or not runs.get("RustParser", 0):
            errors.append(f"--rust: the parse runs are {runs}")
    # T21: each worker process of a CLI call must be of the tool. With --rust
    # the trace gives it the Rust settings (trace/s7trace.py), as the runner
    # gives them to each process of sqlfluff-rs with its config layer.
    for node_id, node in trace.get("nodes", {}).items():
        for call in node["calls"]:
            for process in call.get("processes") or []:
                if not isinstance(process, dict) or process.get("kind") != WORKER:
                    continue
                if process.get("rust") is not rust:
                    errors.append(
                        f"{node_id}: a worker process of a CLI call has the Rust"
                        f" settings {process.get('rust')!r}, not {rust!r}; the"
                        f" trace is not of the tool {tool}"
                    )
    if trace["root_config"]:
        errors.append(
            f"the sqlfluff root has a sqlfluff config {trace['root_config']}; the"
            " simple-API cases do not give it"
        )
    for name, error in trace["collection_errors"].items():
        errors.append(f"collection error: {name}: {error}")
    outside = trace["outside"]
    for key in ("calls", "untraced", "untraced_linter", "processes"):
        if outside.get(key):
            errors.append(
                f"{len(outside[key])} {key} outside the nodes: {outside[key]}"
            )
    extra = sorted(set(trace["nodes"]) - set(requested))
    if extra:
        errors.append(f"nodes that the oracle did not ask for: {extra}")
    return errors


def requested_nodes(report: dict[str, Any]) -> tuple[list[str], list[str]]:
    """(converted, python-internal) node ids of a runner report."""
    converted = [n["id"] for n in report["nodes"]]
    internal = [e["id"] for e in report["excluded"] if e["class"] == INTERNAL]
    return converted, internal


def check_tool(
    tool: str,
    trace: dict[str, Any],
    nodes: list[Node],
    report: dict[str, Any],
    source_root: Path,
    not_reproduced: NotReproduced,
) -> dict[str, Any]:
    """Check the trace of one tool. The result has "errors" (all errors, by
    node); the oracle agrees only if it is empty."""
    converted, internal = requested_nodes(report)
    errors = trace_errors(trace, tool, converted + internal)
    by_id = {n.id: n for n in nodes}
    if sorted(by_id) != sorted(converted):
        errors.append(
            "the report is not of the case files: nodes only in the report"
            f" {sorted(set(converted) - set(by_id))}, only in the case files"
            f" {sorted(set(by_id) - set(converted))}"
        )
    status = {
        n["id"]: n["results"].get(tool, {}).get("status") for n in report["nodes"]
    }
    traced = trace.get("nodes", {})
    results = [
        check_node(
            by_id[i], traced.get(i), status.get(i), source_root, not_reproduced.records
        )
        for i in converted
        if i in by_id
    ]
    internals = [check_internal(i, traced.get(i), tool) for i in internal]
    errors += record_errors(set(by_id), not_reproduced)
    for item in [*results, *internals]:
        node_errors = item.errors if isinstance(item, NodeResult) else item["errors"]
        node_id = item.id if isinstance(item, NodeResult) else item["id"]
        errors += [f"{node_id}: {e}" for e in node_errors]
    agree = sum(1 for r in results if not r.errors)
    return {
        "tool": tool,
        "sqlfluff": trace.get("sqlfluff"),
        "sqlfluffrs": trace.get("sqlfluffrs"),
        "nodes": [r.as_dict() for r in results],
        "python_internal": internals,
        "counts": {
            "nodes": len(results),
            "agree": agree,
            "pass": sum(1 for r in results if not r.errors and r.trace == PASS),
            "fail": sum(1 for r in results if not r.errors and r.trace == FAIL),
            "python_internal": len(internals),
            "asserts": sum(r.asserts for r in results),
            "not_reproduced": sum(r.not_reproduced for r in results),
        },
        "errors": errors,
    }


def build(
    by_tool: dict[str, dict[str, Any]], not_reproduced: NotReproduced
) -> dict[str, Any]:
    return {
        "kind": KIND,
        "format": FORMAT,
        "not_reproduced": {
            "records": len(not_reproduced.records),
            "pointer": not_reproduced.pointer,
        },
        "tools": by_tool,
    }
