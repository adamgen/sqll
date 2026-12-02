# S7 asserts that the cases do not reproduce

Track S7-tests. Scope: STONES.md S7 (CLI and config parity: the sqlfluff
CLI, config, and Python rule tests as black-box cases). The trace oracle
(T3: each case agrees with a trace of its original pytest node) reads this
record. See [s7-tests-design.md](s7-tests-design.md), "Trace oracle".

Each assert of the source test of a converted node must have a check of a
case that cites it (the `asserts` map of the node), or a row in "Records".
A row gives the reason why no black-box check can reproduce the assert.

This record is a part of the not-reproduced record of PROCESS.md rule 7:
the section "S7 test conversion" of
[harness/not-reproduced.md](../../harness/not-reproduced.md) points to it
(decision 4; T4: harness hooks for the S7 suites: the harness core runs the
3 S7 suites; S7: CLI and config parity, the sqlfluff CLI, config, and
Python rule tests as black-box cases). A row is permitted only while that
pointer section exists: the oracle (`scripts/s7-tests/oracle`) and
`sqll-harness s7 run` fail if this file has a row and
`harness/not-reproduced.md` does not point to this file. They also fail if
an assert of a converted node has no check that cites it and no row here.

## Records

One row for each assert: the pytest node id, the assert id (`L<line>` or
`L<line>:<check>`, `harness/sqll_harness/s7_tests/asserts.py`), and the
reason.

| Node | Assert | Reason |
|---|---|---|
| `test/cli/commands_test.py::test__cli__command_lint_serialize_multiple_files[outfile-github-annotation]` | `L2229` | The assert is in the branch of the format `human`, which does not run for this parameter (the format `github-annotation`). It compares the number of lines of the output file. The nodes of that format run the assert. |
| `test/cli/commands_test.py::test__cli__command_lint_serialize_multiple_files[outfile-github-annotation]` | `L2231` | The assert is in the branch of the format `none`, which does not run for this parameter (the format `github-annotation`). It compares the number of lines of the standard output (this format writes no file). The nodes of that format run the assert. |
| `test/cli/commands_test.py::test__cli__command_lint_serialize_multiple_files[outfile-github-annotation]` | `L2234` | The assert is in the branch of the format `json`, which does not run for this parameter (the format `github-annotation`). It compares the number of records of the JSON output file. The nodes of that format run the assert. |
| `test/cli/commands_test.py::test__cli__command_lint_serialize_multiple_files[outfile-github-annotation]` | `L2237` | The assert is in the branch of the format `yaml`, which does not run for this parameter (the format `github-annotation`). It compares the number of records of the YAML output file. The nodes of that format run the assert. |
| `test/cli/commands_test.py::test__cli__command_lint_serialize_multiple_files[outfile-github-annotation]` | `L2241` | The assert is in the branch of the format `sarif`, which does not run for this parameter (the format `github-annotation`). It compares the `$schema` value of the SARIF output file. The nodes of that format run the assert. |
| `test/cli/commands_test.py::test__cli__command_lint_serialize_multiple_files[outfile-github-annotation]` | `L2244` | The assert is in the branch of the format `sarif`, which does not run for this parameter (the format `github-annotation`). It compares the `version` value of the SARIF output file. The nodes of that format run the assert. |
| `test/cli/commands_test.py::test__cli__command_lint_serialize_multiple_files[outfile-github-annotation]` | `L2245` | The assert is in the branch of the format `sarif`, which does not run for this parameter (the format `github-annotation`). It compares the number of runs of the SARIF output file. The nodes of that format run the assert. |
| `test/cli/commands_test.py::test__cli__command_lint_serialize_multiple_files[outfile-github-annotation]` | `L2247` | The assert is in the branch of the format `sarif`, which does not run for this parameter (the format `github-annotation`). It compares the tool name of the SARIF output file. The nodes of that format run the assert. |
| `test/cli/commands_test.py::test__cli__command_lint_serialize_multiple_files[outfile-github-annotation]` | `L2253` | The assert is in the branch of the format `sarif`, which does not run for this parameter (the format `github-annotation`). It compares the number of file paths of the SARIF output file. The nodes of that format run the assert. |
| `test/cli/commands_test.py::test__cli__command_lint_serialize_multiple_files[outfile-github-annotation]` | `L2261` | The assert is in the branch of the format `gitlab`, which does not run for this parameter (the format `github-annotation`). It compares the number of file paths of the output file. The nodes of that format run the assert. |
| `test/cli/commands_test.py::test__cli__command_lint_serialize_multiple_files[outfile-github-annotation]` | `L2267` | The assert is in the branch of the format `github-annotation-native`, which does not run for this parameter (the format `github-annotation`). It compares the number of lines of the output file. The nodes of that format run the assert. |
| `test/core/config/fluffconfig_test.py::test__config__templater_selection[afefhlsakufe-None-True]` | `L107` | The assert is in the branch of a templater that exists, which does not run for this parameter (the node expects an error). It compares the class of the templater object of the config, which no CLI command shows. |
| `test/core/config/fluffconfig_test.py::test__config__templater_selection[afefhlsakufe-None-True]` | `L108` | The assert is in the branch of a templater that exists, which does not run for this parameter (the node expects an error). It compares the class of the templater object in the internal config dictionary, which no CLI command shows. |
| `test/core/config/fluffconfig_test.py::test__config__templater_selection[-None-True]` | `L107` | The assert is in the branch of a templater that exists, which does not run for this parameter (the node expects an error). It compares the class of the templater object of the config, which no CLI command shows. |
| `test/core/config/fluffconfig_test.py::test__config__templater_selection[-None-True]` | `L108` | The assert is in the branch of a templater that exists, which does not run for this parameter (the node expects an error). It compares the class of the templater object in the internal config dictionary, which no CLI command shows. |
| `test/core/config/fluffconfig_test.py::test__api__immutable_config` | `L429` | It reads the dialect of the FluffConfig object before the simple-API parse. No CLI command shows a config object; the trace proves that the .sqlfluff file of the case gives the same config (dialect ansi). |
| `test/core/config/fluffconfig_test.py::test__api__immutable_config` | `L433` | It reads the dialect of the same FluffConfig object after the parse (the inline config of the SQL must not change the object). No CLI command shows a config object, and a CLI run reads its config again for each command. |

The last 6 rows are of T9 (convert the config tests; goal: the 140 nodes of
`config` and `config_fixtures` are black-box cases or excluded with a
class). Each case of these 3 nodes still runs: the error of the templater
name (exit code and message), and the parse tree of the simple-API parse.

The first 11 rows are of T21 (trace oracle and case runner, extension 6;
goal: the trace oracle maps and proves the other calls of the CLI nodes, and
fails closed on each other call), for its proof node
`test__cli__command_lint_serialize_multiple_files[outfile-github-annotation]`.
The test has one branch for each output format, and the asserts finder lists
each assert of the function (limit 4 of the design record). The case of the
node still checks the exit code and the 2 file paths of the output file.
