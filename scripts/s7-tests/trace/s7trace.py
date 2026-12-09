"""The read trace of scripts/s7-tests/config-readers.

install() adds an audit hook to this process. The hook appends a JSON line
to the log file (S7_TRACE_LOG) for each read of a path in
test/fixtures/config of S7_TRACE_ROOT, and for each start of a program. Each
line has the node id in S7_TRACE_NODE. A forked process keeps the hook. A new
Python process gets it from sitecustomize.py in this folder (config-readers
puts the folder on PYTHONPATH), and writes a "start" line.

The "start" line of a new Python process also gives (T21, for
scripts/s7-tests/trace-nodes): the traced CLI call in which the process
started (S7_TRACE_CALL), the kind of the process (process_kind), and if the
process got the Rust settings. With S7_TRACE_RUST=1, a worker process of a
multiprocessing pool gets the Rust parser and rules (force_rust of
scripts/sqlfluff_oracle.py, as the main process of trace-nodes --rust), and
writes a "parse" line for each parse run with the class of the parser.
"""

import json
import os
import sys

READS = ("open", "os.listdir", "os.scandir")
# Audit events that start a new program. A Python program writes a "start"
# line. Thus the reader can find a program that the trace does not see.
PROGRAMS = ("subprocess.Popen", "os.posix_spawn", "os.exec", "os.spawn", "os.system")
OUTSIDE = "<outside a test>"
# The kinds of a new Python process: a worker process of a multiprocessing
# pool with the start method "spawn" (the pool of the sqlfluff runner), the
# resource tracker of multiprocessing, and each other process.
WORKER = "worker"
TRACKER = "tracker"
OTHER = "other"


def process_kind(argv: list[str]) -> str:
    """The kind of a Python process from its command line (sys.orig_argv)."""
    code = next((b for a, b in zip(argv, argv[1:], strict=False) if a == "-c"), "")
    if code.startswith("from multiprocessing.spawn import spawn_main"):
        return WORKER if "--multiprocessing-fork" in argv else OTHER
    if code.startswith("from multiprocessing.resource_tracker import main"):
        return TRACKER
    return OTHER


def rust_settings(write) -> bool | str:
    """Give this process the Rust parser and rules, as trace-nodes --rust
    gives them to its main process, and write a "parse" line for each parse
    run. Return True, or the text of the error."""
    try:
        scripts = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        sys.path.insert(0, scripts)
        from sqlfluff_oracle import force_rust

        force_rust()
        from sqlfluff.core.parser import Parser
        from sqlfluff.core.parser.rust_parser import RustParser

        for cls in (Parser, RustParser):

            def parse(self, *args, _parse=cls.parse, _name=cls.__name__, **kwargs):
                write("parse", _name)
                return _parse(self, *args, **kwargs)

            cls.parse = parse
    except BaseException as exc:  # force_rust stops with SystemExit
        return f"{type(exc).__name__}: {exc}"
    return True


def install() -> None:
    log = os.environ.get("S7_TRACE_LOG")
    root = os.environ.get("S7_TRACE_ROOT")
    if not log or not root:
        return
    target = os.path.join(root, "test", "fixtures", "config")
    fd = os.open(log, os.O_WRONLY | os.O_APPEND)

    def write(*record) -> None:
        node = os.environ.get("S7_TRACE_NODE", OUTSIDE)
        line = json.dumps([node, *record]) + "\n"
        os.write(fd, line.encode("utf8"))

    popen = [False]

    def audit(event: str, args: tuple) -> None:
        if event in PROGRAMS:
            # subprocess.Popen can start its program with os.posix_spawn: 1
            # program, 2 events.
            if not (event == "os.posix_spawn" and popen[0]):
                write("program", event)
            popen[0] = event == "subprocess.Popen"
            return
        if event not in READS or not args:
            return
        path = args[0]
        if isinstance(path, bytes):
            path = os.fsdecode(path)
        if not isinstance(path, str | os.PathLike):
            return
        full = os.path.abspath(os.fspath(path))
        if full == target or full.startswith(target + os.sep):
            write("read", event, os.path.relpath(full, root).replace(os.sep, "/"))

    if os.environ.get("S7_TRACE_MAIN") != str(os.getpid()):
        kind = process_kind(list(getattr(sys, "orig_argv", [])))
        rust: bool | str = False
        if kind == WORKER and os.environ.get("S7_TRACE_RUST") == "1":
            rust = rust_settings(write)
        info = {"call": os.environ.get("S7_TRACE_CALL"), "kind": kind, "rust": rust}
        write("start", info)
    sys.addaudithook(audit)
