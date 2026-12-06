You are working in a git checkout of `click` at release 8.5.1. Implement the following feature as a maintainer would for an upstream pull request.

# Feature: Limit invalid prompt retries with prompt(max_attempts=...) and Option(prompt_max_attempts=...)
`click.prompt` loops forever on invalid input, which hangs scripted runs and frustrates users who cannot find a valid value. Add `max_attempts` to `prompt()` (and a matching Option argument) that aborts after a fixed number of failed attempts.

## Behaviour rules
- `click.prompt(..., max_attempts: int | None = None)`. None keeps the current unlimited behaviour.
- `max_attempts` < 1 raises `ValueError("'max_attempts' must be at least 1.")` before anything is printed.
- A failed attempt is: a value for which `value_proc` raises `UsageError` (after the existing error message is echoed), or a confirmation-prompt mismatch (after `Error: The two entered values do not match.` is echoed).
- Empty input with no default re-prompts as today and does NOT count as an attempt.
- When the number of failed attempts reaches `max_attempts`, after echoing that attempt's error message, `prompt` raises `click.Abort()`. In standalone mode this prints `Aborted!` and exits with code 1.
- A successful conversion returns the value regardless of earlier failures.
- `Option(..., prompt_max_attempts: int | None = None)` is stored as `Option.prompt_max_attempts` and forwarded as `max_attempts` by `Option.prompt_for_value`. Constructing an Option with `prompt_max_attempts` < 1 raises the same ValueError message.
- `confirm()` is unchanged.
- `Option.to_info_dict()` output is unchanged.

## Public API
- click.prompt(..., max_attempts: int | None = None)
- Option(..., prompt_max_attempts: int | None = None)
- Option.prompt_max_attempts: int | None

# What to do
1. Implement the feature in the library source under `src/`. Follow the surrounding code style, type hints and docstrings. Keep the change focused. You may add a CHANGES.md entry under the unreleased/top section and update docs, but that is optional.
2. Write a NEW pytest file `tests/test_feature_prompt_max_attempts.py` with 6-15 focused tests that pin down every rule above, including edge cases and exact error messages. Tests must be deterministic and offline; prefer `click.testing.CliRunner` and direct API calls. Each test must FAIL on the unmodified library and PASS with your implementation.
3. Do NOT modify or delete any existing test file. All existing tests must keep passing.
4. Run tests with this exact interpreter (pytest is installed there):
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider tests/test_feature_prompt_max_attempts.py`
   and the full suite:
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider -x tests/`
   Iterate until both pass.
5. Do not commit. Finish with a 3-line summary of what you changed.
