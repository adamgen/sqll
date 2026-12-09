"""T2 of R1: each run of sqll by the harness uses the strict mode.

R1: first usable release: a released, installable sqll binary that the human
owner can run on real SQL projects now, and a release process for each later
version. T2 (goal of the task): the strict option exists, the strict mode
gives the output of main byte for byte, and each harness run of sqll uses it;
the harness results and known_failures/sqll.txt do not change. Design record:
docs/decisions/r1-release.md, item 1.

The strict mode is the fail-closed behavior of sqll: `--strict` or
`SQLL_STRICT=1`. The harness sets `SQLL_STRICT=1` in one place, `isolated_env`
of harness/sqll_harness/adapters/base.py (`STRICT_ENV`). When the default
mode of sqll becomes lenient (R1 T3 and T4), a run of sqll without the strict
mode can skip a rule or a file, and a skip must never be a pass of the
harness. Thus:

1. The runs: each runner of sqll runs a guard binary. The guard writes the
   mode of each run (SQLL_STRICT of its environment) to a log, then runs a
   fake sqll. The runners: the S1 adapter (the suites), the tool check, the
   benchmarks (the S2 registry and the S5 speed script), the S9 corpus
   runner, and the case runner of S6 and S7 with real cases of each scope.
   Each run must be strict. With STRICT_ENV empty, each runner must have a
   run that is not strict: so the check finds a runner that does not get
   the mode from isolated_env.
2. The call sites: each subprocess call of harness/sqll_harness and of the
   scripts of the runners (the S4 and S5 parity checks, the S5 speed script,
   the speed check, the S6 record, the S7 oracle, and the build) is in a
   table. A call that can run sqll gets its environment from isolated_env
   (directly, through an adapter, or through the job of an adapter that the
   runs of point 1 check). Each other call runs another program. A new call
   fails the test until it is in the table.

The tests use fake binaries, so they need no build. The Rust tests
(crates/sqll/tests/cli.rs) show that the strict mode gives the output of the
default mode in this version.
"""

import ast
import shlex
import subprocess
from pathlib import Path

import pytest
import test_sqll_bench
import test_sqll_lint
import test_sqll_tool

from sqll_harness import tools
from sqll_harness.adapters import base
from sqll_harness.adapters import sqll as sqll_adapter
from sqll_harness.bench import definitions, registry
from sqll_harness.bench.adapter import Context
from sqll_harness.bench.sqll import SqllBaseBench, SqllBench
from sqll_harness.bench.timer import PROFILES
from sqll_harness.corpus import manifest
from sqll_harness.corpus import run as corpus_run
from sqll_harness.paths import REPO_ROOT
from sqll_harness.s7_tests import runner, scopes

STRICT = "strict"
NOT_STRICT = "not-strict"

# The guard: the mode of the run, then the fake sqll with each argument.
GUARD = """#!/bin/sh
if [ "${{SQLL_STRICT-}}" = 1 ]; then mode={strict}; else mode={not_strict}; fi
printf '%s %s\\n' "$mode" "${{1-}}" >> {log}
exec {fake} "$@"
"""


class Guard:
    """A guard binary named sqll and its log."""

    def __init__(self, fake: Path, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self.log = folder / "modes.log"
        self.binary = folder / "sqll"
        self.binary.write_text(
            GUARD.format(
                strict=STRICT,
                not_strict=NOT_STRICT,
                log=shlex.quote(str(self.log)),
                fake=shlex.quote(str(fake)),
            )
        )
        self.binary.chmod(0o755)

    def runs(self) -> list[tuple[str, str]]:
        """(mode, command) of each run."""
        if not self.log.exists():
            return []
        return [tuple(line.split(" ", 1)) for line in self.log.read_text().splitlines()]


def bench_fake(folder: Path) -> Path:
    """The fake of the benchmark tests: --version, version --build, rules,
    parse, lint, and fix with a config file. It has each rule."""
    binary, _ = test_sqll_bench.fake_sqll(folder, have=test_sqll_bench.EVERY)
    return binary


# The runners. Each runs sqll through the guard; the tests check the log.


def run_s1_adapter(tmp_path: Path, monkeypatch, inputs: Path) -> list[Guard]:
    """The S1 adapter (the suites): rules, parse, lint, fix, parse_file,
    fix_file, and version."""
    fake, _ = test_sqll_lint.fake_sqll(tmp_path / "fake")
    guard = Guard(fake, tmp_path / "guard")
    sql = test_sqll_lint.SQL
    adapter = sqll_adapter.SqllAdapter(
        guard.binary, test_sqll_lint.record(tmp_path / "record", sql)
    )
    adapter.rules()
    work = tmp_path / "work"

    def path() -> Path:
        # A fix changes the file: each call gets the text of the record.
        return test_sqll_lint.write(work, "a.sql", sql)

    adapter.lint([path()], ["CP01"], "ansi", None, work)
    adapter.fix(path(), ["CP01"], "ansi", None, work)
    adapter.parse(path(), "ansi", False, False, work)
    adapter.parse_file(path(), "ansi", work)
    adapter.fix_file(path(), ["CP01"], "ansi", work)
    try:
        adapter.version()
    except RuntimeError:
        pass  # The fake has no --version: the run is in the log.
    return [guard]


def run_tool_check(tmp_path: Path, monkeypatch, inputs: Path) -> list[Guard]:
    """The tool check of sqll and of the base binary (sqll-harness tools)."""
    test_sqll_tool._fake_readelf(tmp_path, monkeypatch, test_sqll_tool.LIBC)
    root = sqll_adapter.source_root()
    version = sqll_adapter.expected_version(root)
    fake = test_sqll_tool._fake_sqll(
        tmp_path / "fake", version, sqll_adapter.source_hash(root)[0]
    )
    guard = Guard(fake, tmp_path / "guard")
    info = tools.check_sqll(tmp_path, tmp_path, guard.binary)
    assert info.ok, info.errors
    base_guard = Guard(fake, tmp_path / "base")
    monkeypatch.setenv(sqll_adapter.BASE_BINARY_ENV, str(base_guard.binary))
    monkeypatch.setenv(sqll_adapter.BASE_SOURCE_ENV, str(root))
    assert tools.check_sqll_base(tmp_path, tmp_path).ok
    return [guard, base_guard]


def bench_ids(defs: dict) -> list[dict]:
    """One benchmark of each command, of the dialect ansi."""
    found: dict[str, dict] = {}
    for b in defs["benchmarks"]:
        if b["dialect"] == "ansi" and b["size"] in (None, "small"):
            found.setdefault(b["command"], b)
    assert sorted(found) == ["fix", "lint", "parse", "start"]
    return list(found.values())


def run_benchmarks(tmp_path: Path, monkeypatch, inputs: Path) -> list[Guard]:
    """The S2 benchmarks of sqll and of the base binary, through the
    registry: a job of each command, with the timer."""
    fake = bench_fake(tmp_path / "fake")
    guard = Guard(fake, tmp_path / "guard")
    base_guard = Guard(fake, tmp_path / "base")
    monkeypatch.setenv("SQLL_BIN", str(guard.binary))
    monkeypatch.setenv(sqll_adapter.BASE_BINARY_ENV, str(base_guard.binary))
    defs = definitions.load()
    ctx = Context(defs, inputs, tmp_path / "work")
    for name in ("sqll", "sqll-base"):
        adapter = registry.get(name)
        assert isinstance(adapter, SqllBench)
        if isinstance(adapter, SqllBaseBench):
            adapter.reads_config()
        for b in bench_ids(defs):
            adapter.job(b, ctx).measure(PROFILES["smoke"])
    return [guard, base_guard]


def run_s5_speed(tmp_path: Path, monkeypatch, inputs: Path) -> list[Guard]:
    """The S5 speed script (scripts/s5/speed): the adapters of HEAD and
    BASE, their rule lists, and a lint and a fix benchmark of each."""
    import test_s5_speed

    sp = test_s5_speed.sp
    fake = bench_fake(tmp_path / "fake")
    guard = Guard(fake, tmp_path / "guard")
    base_guard = Guard(fake, tmp_path / "base")
    monkeypatch.setenv("SQLL_BIN", str(guard.binary))
    monkeypatch.setenv(sqll_adapter.BASE_BINARY_ENV, str(base_guard.binary))
    defs = definitions.load()
    ctx = Context(defs, inputs, tmp_path / "work")
    for tool in (sp.HEAD, sp.BASE):
        adapter = sp.adapter_of(tool)
        rules = sorted(sp.tool_rules(adapter))
        sp.with_rules(adapter, rules)
        for b in bench_ids(defs):
            adapter.job(b, ctx).measure(PROFILES["smoke"])
    return [guard, base_guard]


def run_corpus(tmp_path: Path, monkeypatch, inputs: Path) -> list[Guard]:
    """The S9 corpus runner: the parse of one file by sqll (registry)."""
    fake = bench_fake(tmp_path / "fake")
    guard = Guard(fake, tmp_path / "guard")
    monkeypatch.setenv("SQLL_BIN", str(guard.binary))
    data = b"select a from b\n"
    entry = manifest.CorpusFile(
        id="t/a.sql",
        source="t",
        path="a.sql",
        dialect="ansi",
        templater="raw",
        bytes=len(data),
        lines=1,
        sha256=corpus_run._sha256(data),
        smoke=True,
        selection="test",
    )
    adapter = registry.get("sqll")
    corpus_run.measure_file(
        entry,
        data,
        [adapter],
        corpus_run.PROFILES["smoke"],
        tmp_path / "work",
        None,
        "a test",
    )
    return [guard]


def scope_nodes(name: str) -> list:
    """Some real nodes of a scope: one with a cli case and, if the scope has
    one, one with an api case."""
    nodes = scopes.get(name).load_cases().nodes
    out = []
    for kind in ("cli", "api"):
        found = [n for n in nodes if any(c.run == kind for c in n.cases)]
        out += found[:1]
    return out


def run_cases(name: str):
    def run(tmp_path: Path, monkeypatch, inputs: Path) -> list[Guard]:
        fake, _ = test_sqll_lint.fake_sqll(tmp_path / "fake")
        guard = Guard(fake, tmp_path / "guard")
        adapter = sqll_adapter.SqllAdapter(guard.binary)
        # The S7 scope has no sqll yet (the track S7-sqll adds it); the
        # runner is the same for each scope.
        runner.run_nodes(
            scope_nodes(name), ["sqll"], 1, {"sqll": adapter}, known_tools=("sqll",)
        )
        return [guard]

    return run


RUNNERS = {
    "s1-adapter": run_s1_adapter,
    "tool-check": run_tool_check,
    "benchmarks": run_benchmarks,
    "s5-speed": run_s5_speed,
    "s9-corpus": run_corpus,
    "s6-cases": run_cases("s6"),
    "s7-cases": run_cases("s7"),
}


def runs_of(name, tmp_path, monkeypatch, inputs) -> list[tuple[str, str]]:
    monkeypatch.delenv("SQLL_STRICT", raising=False)
    guards = RUNNERS[name](tmp_path, monkeypatch, inputs)
    runs = [r for g in guards for r in g.runs()]
    # Each guard ran: the runner reached sqll.
    for g in guards:
        assert g.runs(), f"{name}: no run of {g.binary}"
    return runs


@pytest.mark.parametrize("name", sorted(RUNNERS))
def test_each_run_of_sqll_by_a_runner_is_strict(
    name, tmp_path, monkeypatch, bench_inputs_dir
):
    runs = runs_of(name, tmp_path, monkeypatch, bench_inputs_dir)
    loose = [command for mode, command in runs if mode != STRICT]
    assert not loose, f"{name}: runs of sqll with no strict mode: {loose}"
    print(f"{name}: {len(runs)} runs of sqll, each strict: {sorted(set(runs))}")


@pytest.mark.parametrize("name", sorted(RUNNERS))
def test_with_no_strict_mode_in_isolated_env_the_check_fails(
    name, tmp_path, monkeypatch, bench_inputs_dir
):
    """The check of each runner is not empty: with no SQLL_STRICT in
    isolated_env, the runner runs sqll without the strict mode."""
    monkeypatch.setattr(base, "STRICT_ENV", {})
    runs = runs_of(name, tmp_path, monkeypatch, bench_inputs_dir)
    assert runs
    assert all(mode == NOT_STRICT for mode, _ in runs), runs


def test_isolated_env_sets_the_strict_mode(tmp_path, monkeypatch):
    monkeypatch.setenv("SQLL_STRICT", "0")
    env = base.isolated_env(tmp_path)
    assert env["SQLL_STRICT"] == "1"
    assert base.STRICT_ENV == {"SQLL_STRICT": "1"}


def test_the_guard_reads_the_environment_of_the_run(tmp_path):
    """The guard of these tests gives the mode of its environment."""
    fake = tmp_path / "fake"
    fake.write_text("#!/bin/sh\nexit 0\n")
    fake.chmod(0o755)
    guard = Guard(fake, tmp_path / "guard")
    for value in ("1", "0", "", None):
        env = {"PATH": "/usr/bin:/bin"}
        if value is not None:
            env["SQLL_STRICT"] = value
        subprocess.run([str(guard.binary), "lint", "x"], env=env, check=True)
    assert guard.runs() == [
        (STRICT, "lint"),
        (NOT_STRICT, "lint"),
        (NOT_STRICT, "lint"),
        (NOT_STRICT, "lint"),
    ]


# The call sites.

SPAWN_FUNCTIONS = {
    "run",
    "Popen",
    "call",
    "check_call",
    "check_output",
    "getoutput",
    "getstatusoutput",
}
OS_SPAWN_PREFIXES = ("system", "popen", "posix_spawn", "exec", "spawn")

# The scripts of the runners: they run sqll through the harness, or run
# other programs.
SCRIPTS = (
    "scripts/build-sqll",
    "scripts/speed-check",
    "scripts/s4/parity",
    "scripts/s5/parity",
    "scripts/s5/speed",
    "scripts/s7-tests/oracle",
    "scripts/s7-tests/inventory",
    "scripts/s7-tests/config-readers",
    "scripts/s7-tests/trace-nodes",
)
SCRIPT_GLOBS = (
    "scripts/s4/*.py",
    "scripts/s6/*.py",
    "scripts/s7-tests/*.py",
    "scripts/s7-tests/trace/*.py",
    "scripts/release/*.py",
)

# The environment of a call that can run sqll. Each comes from isolated_env:
# directly, through the env() of a benchmark adapter (bench/adapter.py,
# bench/tools.py, bench/sqll.py: isolated_env), through the ToolRun of the
# case runner (runner.tool_run: isolated_env), or through a Job of a
# benchmark adapter (the timer). The runs of test_each_run_of_sqll_by_a_
# runner_is_strict check each of these paths with a guard binary.
STRICT_ENVS = {
    "isolated_env(EmptyHome.path())",
    "env or isolated_env(EmptyHome.path())",
    "self.env()",
    "adapter.env()",
    "self.adapter.env()",
    "run.env",
    "None if env is None else dict(env)",
}

# Each call site: (file, function) -> (environment, why). why is "sqll" for a
# call that can run sqll (its environment must be in STRICT_ENVS); else the
# program that it runs.
SITES = {
    ("harness/sqll_harness/adapters/sqlfluff.py", "SqlfluffAdapter._read_version"): (
        "isolated_env(EmptyHome.path())",
        "sqlfluff --version",
    ),
    ("harness/sqll_harness/adapters/sqlfluff.py", "SqlfluffAdapter._run"): (
        "isolated_env(EmptyHome.path())",
        "sqlfluff (also the sqlfluff-rs adapter)",
    ),
    ("harness/sqll_harness/adapters/sqll.py", "SqllAdapter._run"): (
        "isolated_env(EmptyHome.path())",
        "sqll",
    ),
    ("harness/sqll_harness/adapters/sqruff.py", "SqruffAdapter._run"): (
        "sqruff_env(self.root)",
        "sqruff",
    ),
    ("harness/sqll_harness/bench/report.py", "harness.git"): (None, "git"),
    ("harness/sqll_harness/bench/sqll.py", "SqllBaseBench.reads_config"): (
        "self.env()",
        "sqll",
    ),
    ("harness/sqll_harness/bench/sqll.py", "SqllBench._probe"): (
        "self.env()",
        "sqll",
    ),
    ("harness/sqll_harness/bench/timer.py", "run_once"): (
        "None if env is None else dict(env)",
        "sqll",
    ),
    ("harness/sqll_harness/bench/tools.py", "SqlfluffBench.dialects"): (
        "self.env()",
        "the Python of the sqlfluff venv",
    ),
    ("harness/sqll_harness/corpus/reference.py", "SqlfluffRender.__call__"): (
        "self.adapter.env()",
        "sqlfluff render",
    ),
    ("harness/sqll_harness/corpus/select.py", "_git"): (None, "git"),
    ("harness/sqll_harness/paths.py", "sqlfluff_ref"): (None, "git"),
    ("harness/sqll_harness/s7_tests/command.py", "run"): (
        None,
        "scripts/check-submodule",
    ),
    ("harness/sqll_harness/s7_tests/runner.py", "run_cli"): ("run.env", "sqll"),
    ("harness/sqll_harness/tools.py", "_run"): (
        "env or isolated_env(EmptyHome.path())",
        "sqll",
    ),
    ("harness/sqll_harness/verify.py", "_git"): (None, "git"),
    ("harness/sqll_harness/verify.py", "_run"): (
        None,
        "sh -ec with a CI step (harness, cargo, and script commands)",
    ),
    ("scripts/speed-check", "binary_record"): (
        None,
        "sqll version --build (no lint, parse, or rule: the command has no mode)",
    ),
    ("scripts/speed-check", "docker_argv"): (None, "git rev-parse"),
    ("scripts/s5/speed", "tool_rules"): ("adapter.env()", "sqlfluff rules"),
    ("scripts/s5/speed", "docker_argv"): (None, "git rev-parse"),
    ("scripts/s5/parity", "git"): (None, "git"),
    ("scripts/s5/parity", "submodule_failures"): (None, "scripts/check-submodule"),
    ("scripts/s4/parity", "git"): (None, "git"),
    ("scripts/s4/parity", "submodule_gaps"): (None, "scripts/check-submodule"),
    ("scripts/build-sqll", "run"): (
        "env",
        "cargo, git, readelf, rustc, the table generator, and check-submodule",
    ),
    ("scripts/s7-tests/oracle", "run_trace"): ("env", "the trace of sqlfluff"),
    ("scripts/s7-tests/oracle", "main"): (None, "scripts/check-submodule"),
    ("scripts/s4/corpus.py", "git"): (None, "git"),
    ("scripts/s4/exit.py", "_run"): (None, "git and scripts/check-submodule"),
    ("scripts/s6/inventory.py", "run_unit_nodes"): (
        "env",
        "the unit-node lister in the sqlfluff venv",
    ),
    ("scripts/s6/record.py", "main"): (None, "the S7 oracle (scripts/s7-tests)"),
    # R1 T3: the mode is the subject of these scripts. They run sqll with
    # `--strict`, with `SQLL_STRICT=1`, and with no option (the default
    # mode), and they are not runners of the harness: they give no parity
    # result.
    ("scripts/release/fail_closed.py", "help_texts"): (
        "{'PATH': os.environ['PATH']}",
        "sqll <command> --help (the help has no mode)",
    ),
    ("scripts/release/fail_closed.py", "run_case"): (
        "env",
        "sqll in each mode (the cases of the fail-closed list)",
    ),
}


def scanned_files() -> list[Path]:
    files = sorted((REPO_ROOT / "harness" / "sqll_harness").rglob("*.py"))
    files += [REPO_ROOT / p for p in SCRIPTS]
    for pattern in SCRIPT_GLOBS:
        files += sorted(REPO_ROOT.glob(pattern))
    return files


def call_sites(path: Path) -> list[tuple[str, str | None, str]]:
    """(function, env text, callee) of each process start in a file."""
    found = []
    stack: list[str] = []

    class Visitor(ast.NodeVisitor):
        def scoped(self, node) -> None:
            stack.append(node.name)
            self.generic_visit(node)
            stack.pop()

        visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = scoped

        def visit_Call(self, node: ast.Call) -> None:
            fn = node.func
            if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name):
                module, attr = fn.value.id, fn.attr
                if (module == "subprocess" and attr in SPAWN_FUNCTIONS) or (
                    module == "os" and attr.startswith(OS_SPAWN_PREFIXES)
                ):
                    env = next(
                        (ast.unparse(k.value) for k in node.keywords if k.arg == "env"),
                        None,
                    )
                    found.append((".".join(stack), env, f"{module}.{attr}"))
            self.generic_visit(node)

    Visitor().visit(ast.parse(path.read_text("utf8")))
    return found


def all_sites() -> dict[tuple[str, str], list[str | None]]:
    out: dict[tuple[str, str], list[str | None]] = {}
    for path in scanned_files():
        rel = path.relative_to(REPO_ROOT).as_posix()
        for function, env, _ in call_sites(path):
            out.setdefault((rel, function), []).append(env)
    return out


def test_each_process_start_of_the_harness_and_the_scripts_is_in_the_table():
    found = all_sites()
    new = sorted(set(found) - set(SITES))
    gone = sorted(set(SITES) - set(found))
    assert not new, f"new process starts: add each to SITES with its reason: {new}"
    assert not gone, f"SITES has call sites that do not exist: {gone}"
    for key, envs in found.items():
        assert envs == [SITES[key][0]], (key, envs)


def test_each_call_that_can_run_sqll_gets_the_environment_of_isolated_env(tmp_path):
    sqll_sites = {k: env for k, (env, why) in SITES.items() if why == "sqll"}
    assert len(sqll_sites) == 6
    for key, env in sqll_sites.items():
        assert env in STRICT_ENVS, key
    # The sources of these environments for sqll: the env() of the benchmark
    # adapters of sqll (also the job of the timer), and the ToolRun of the
    # case runner.
    for adapter in (SqllBench(tmp_path / "sqll"), SqllBaseBench(tmp_path / "sqll")):
        assert adapter.env()["SQLL_STRICT"] == "1", adapter.name
        assert type(adapter).env is SqllBench.env, adapter.name
    run = runner.tool_run("sqll", sqll_adapter.SqllAdapter(tmp_path / "sqll"), tmp_path)
    assert run.env["SQLL_STRICT"] == "1"


def test_the_scripts_use_no_other_process_start_of_scripts_s3():
    """scripts/speed-check and scripts/s5/speed use modules of scripts/s3.
    Of these, only probe.Steps starts a process: git, scripts/build-sqll, and
    docker (the container runs the harness, whose runs of sqll use
    isolated_env)."""
    allowed = {
        "probe": {
            "Steps",
            "DataError",
            "dump",
            "rel",
            "sha256_file",
            "ci_image",
            "wait_idle",
            "read_load",
            "IDLE_LOAD",
            "MAX_SESSION_LOAD",
        },
        "speed_profile": {"compact", "sort_key", "GROUPS", "group_of"},
    }
    for rel in ("scripts/speed-check", "scripts/s5/speed"):
        tree = ast.parse((REPO_ROOT / rel).read_text("utf8"))
        for n in ast.walk(tree):
            if (
                isinstance(n, ast.Attribute)
                and isinstance(n.value, ast.Name)
                and n.value.id in allowed
            ):
                assert n.attr in allowed[n.value.id], (rel, n.value.id, n.attr)


def test_the_s5_speed_script_and_the_speed_check_give_sqll_no_strict_option():
    """The container of the speed scripts gets only the paths of the
    binaries: the strict mode comes from isolated_env in the container, so
    that the base binary (a commit before the strict option) gets the same
    environment and no unknown option."""
    for rel in ("scripts/speed-check", "scripts/s5/speed"):
        text = (REPO_ROOT / rel).read_text("utf8")
        assert "SQLL_STRICT" not in text, rel
        assert "--strict" not in text, rel


def test_the_status_file_has_the_task_row():
    status = (REPO_ROOT / "status" / "R1.md").read_text("utf8")
    row = next(line for line in status.splitlines() if line.startswith("| T2 |"))
    assert "`SQLL_STRICT=1`" in row and "`isolated_env`" in row
