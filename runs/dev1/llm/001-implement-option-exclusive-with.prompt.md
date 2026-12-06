You are working in a git checkout of `click` at release 8.5.1. Implement the following feature as a maintainer would for an upstream pull request.

# Feature: Declare mutually exclusive options with Option(exclusive_with=...)
Many CLIs have options that must not be combined, such as `--json` and `--yaml`, or `--quiet` and `--verbose`, and authors check this manually inside the callback. Add an `exclusive_with` argument on Option that makes Click reject explicit use of conflicting parameters with a consistent usage error.

## Behaviour rules
- `Option(..., exclusive_with: str | Sequence[str] | None = None)`. A single string is treated as a one-item list. Values are parameter *names* (Python identifiers such as 'yaml'), not option flags. Stored as `Option.exclusive_with: tuple[str, ...]` (empty tuple when None).
- A parameter counts as 'explicitly provided' when `ctx.get_parameter_source(name)` is `ParameterSource.COMMANDLINE` or `ParameterSource.ENVIRONMENT`. Values from DEFAULT, DEFAULT_MAP and PROMPT never conflict.
- The check runs in `Command.parse_args` after all parameters are processed and before `ctx.args` is finalized, so the command callback is never invoked on conflict.
- The relation is symmetric: declaring `exclusive_with='yaml'` on `--json` alone also rejects `--yaml --json`.
- Options are visited in the command's parameter declaration order, and for each option its `exclusive_with` names in the given order. The first conflicting pair found is reported.
- The error is a `UsageError` with the message `Option '{a}' cannot be used together with '{b}'.`. Here {a} is the first entry of `opts` of the option declaring `exclusive_with`, and {b} is the first entry of `opts` of the other parameter (for an Argument, its `human_readable_name`). Example: `Error: Option '--json' cannot be used together with '--yaml'.` with exit code 2.
- Names that do not match any parameter of the command are silently ignored.
- When `ctx.resilient_parsing` is True, no exclusivity check is performed.
- Passing a flag explicitly counts even when its value equals the default, e.g. `--no-json` is explicit.
- `Option.to_info_dict()` output is unchanged.

## Public API
- Option(..., exclusive_with: str | collections.abc.Sequence[str] | None = None)
- Option.exclusive_with: tuple[str, ...]

# What to do
1. Implement the feature in the library source under `src/`. Follow the surrounding code style, type hints and docstrings. Keep the change focused. You may add a CHANGES.md entry under the unreleased/top section and update docs, but that is optional.
2. Write a NEW pytest file `tests/test_feature_option_exclusive_with.py` with 6-15 focused tests that pin down every rule above, including edge cases and exact error messages. Tests must be deterministic and offline; prefer `click.testing.CliRunner` and direct API calls. Each test must FAIL on the unmodified library and PASS with your implementation.
3. Do NOT modify or delete any existing test file. All existing tests must keep passing.
4. Run tests with this exact interpreter (pytest is installed there):
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider tests/test_feature_option_exclusive_with.py`
   and the full suite:
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider -x tests/`
   Iterate until both pass.
5. Do not commit. Finish with a 3-line summary of what you changed.
