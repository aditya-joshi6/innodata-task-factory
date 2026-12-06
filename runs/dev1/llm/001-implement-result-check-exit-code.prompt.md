You are working in a git checkout of `click` at release 8.5.1. Implement the following feature as a maintainer would for an upstream pull request.

# Feature: Add Result.check() to assert an exit code with a helpful failure message
Tests commonly write `assert result.exit_code == 0`, which on failure shows only two numbers and hides the output and the swallowed exception. Add `Result.check()` which asserts the expected exit code and, on mismatch, raises an AssertionError containing the output and any traceback.

## Behaviour rules
- `Result.check(self, exit_code: int = 0) -> Result`. It returns `self` when `self.exit_code == exit_code`, enabling `runner.invoke(cli).check().output`.
- On mismatch it raises `AssertionError(message)`.
- The message starts with `Expected exit code {exit_code}, got {self.exit_code}.`
- It then appends `\n\nOutput:\n` followed by `self.output` exactly as captured (no stripping).
- If `self.exc_info` is not None and `self.exception` is not a `SystemExit`, it then appends `\n\nTraceback:\n` followed by `''.join(traceback.format_exception(*self.exc_info))`.
- No other text is added. Exact full message for a command that echoes 'boom' then calls `ctx.exit(3)`, checked with default: `Expected exit code 0, got 3.\n\nOutput:\nboom\n`.
- `check()` never raises anything other than AssertionError and does not modify the Result.

## Public API
- Result.check(self, exit_code: int = 0) -> Result

# What to do
1. Implement the feature in the library source under `src/`. Follow the surrounding code style, type hints and docstrings. Keep the change focused. You may add a CHANGES.md entry under the unreleased/top section and update docs, but that is optional.
2. Write a NEW pytest file `tests/test_feature_result_check_exit_code.py` with 6-15 focused tests that pin down every rule above, including edge cases and exact error messages. Tests must be deterministic and offline; prefer `click.testing.CliRunner` and direct API calls. Each test must FAIL on the unmodified library and PASS with your implementation.
3. Do NOT modify or delete any existing test file. All existing tests must keep passing.
4. Run tests with this exact interpreter (pytest is installed there):
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider tests/test_feature_result_check_exit_code.py`
   and the full suite:
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider -x tests/`
   Iterate until both pass.
5. Do not commit. Finish with a 3-line summary of what you changed.
