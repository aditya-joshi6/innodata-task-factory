You are working in a git checkout of `click` at release 8.5.1. Implement the following feature as a maintainer would for an upstream pull request.

# Feature: Limit the number of invalid answers to a prompt
`prompt()` asks again forever when the input is invalid, which is undesirable for password entry and for scripts that feed bad input. A `max_attempts` parameter stops after a fixed number of invalid answers, and options can set it through `prompt_max_attempts`.

## Behaviour rules
- `prompt()` gains the keyword `max_attempts: int | None = None`. With None, it asks again without limit, as before.
- An attempt fails when the value is rejected by conversion (the type or `value_proc` raises UsageError), or when the confirmation does not match. Both kinds count toward the same limit.
- Each failed attempt, including the last, prints its existing error line, such as `Error: 'x' is not a valid integer.` or `Error: The two entered values do not match.`
- When the number of failed attempts reaches `max_attempts`, `prompt()` raises ClickException with the message `Too many invalid attempts.` instead of asking again.
- A valid answer on any attempt up to and including the last is returned normally. `max_attempts=1` gives a single try.
- Empty input that the prompt already silently asks for again, because there is no default, is not counted as an attempt. This applies to the value and to its confirmation.
- End of input and Ctrl+C raise Abort as before, regardless of the attempts left.
- `max_attempts` below 1 raises ValueError with `'max_attempts' must be at least 1.` before anything is printed.
- `Option` gains `prompt_max_attempts: int | None = None`, stored as `self.prompt_max_attempts` and passed to `prompt()`. Values rejected by the option's callback with BadParameter count as failed attempts, since they already cause the prompt to repeat.
- For an option, reaching the limit in standalone mode prints `Error: Too many invalid attempts.` to stderr and exits with code 1.
- `Option` raises TypeError with `'prompt_max_attempts' requires 'prompt'.` if prompting is not enabled, and ValueError with `'prompt_max_attempts' must be at least 1.` for a value below 1. The TypeError is checked first.
- Boolean flag options prompt with `confirm()`, which is unchanged, so `prompt_max_attempts` has no effect on them.
- `password_option` accepts `prompt_max_attempts` through its existing keyword arguments.

## Public API
- prompt(..., max_attempts: int | None = None)
- Option(..., prompt_max_attempts: int | None = None)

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
