You are working in a git checkout of the Python library `click`. Implement the task below in the library source. The task statement is the complete specification.

You may run the existing test suite and write your own tests with this interpreter:
  PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider tests/
Do not modify or delete existing tests. Do not commit. Finish with a 3-line summary.

--- TASK STATEMENT ---
# Add `Result.check()` to assert an exit code with a helpful failure message

Tests that use `CliRunner` commonly write `assert result.exit_code == 0`. When that assertion fails, it shows only two numbers. The command's output and any exception swallowed by the runner stay hidden, so the developer has to add prints or re-run the test to find out what went wrong. Add a `check()` method to `click.testing.Result` that asserts the exit code and, on mismatch, raises an error containing the output and any relevant traceback.

## Requirements

### API

Add this public method to the existing `Result` class in `click.testing`:

```python
Result.check(self, exit_code: int = 0) -> Result
```

`exit_code` is the expected exit code. It can be passed positionally or by keyword.

### When the exit code matches

- If `self.exit_code == exit_code`, return `self` (the same object, not a copy), so calls can be chained.
- Only the exit code matters. If a command failed with an unhandled exception and has exit code 1, `check(1)` returns the result normally.

### When the exit code does not match

Raise a plain `AssertionError` (not a subclass) whose only argument is the message string. It must be raised even when Python runs with optimizations enabled (`python -O`).

The message is the concatenation of these parts, in this order, with no other text added:

1. `Expected exit code {exit_code}, got {self.exit_code}.`
2. `\n\nOutput:\n` followed by `self.output`.
   - Use the value of the existing `output` property (interleaved stdout and stderr) exactly as is. Do not strip, trim, or add whitespace or newlines.
   - This section is always present, even when the output is empty.
3. Only if `self.exc_info` is not `None` **and** `self.exception` is not a `SystemExit` instance: `\n\nTraceback:\n` followed by the standard formatting of `self.exc_info`, identical to `"".join(traceback.format_exception(*self.exc_info))`. Chained exceptions are therefore included.

(`\n` denotes a newline character.)

### Edge cases

- **Non-zero exit through `SystemExit` or `ctx.exit()`:** `exception` is a `SystemExit`, so there is no traceback section.
- **Unexpected success:** when a command exits with code 0, the runner may leave `exception` as `None` while `exc_info` is still set. Apply the condition in part 3 literally: the traceback section is included in this case.
- **`exc_info` is `None`:** there is no traceback section, even if `exception` is set.
- **Undecodable output:** bytes that are invalid in the runner's charset must not cause a different error. The message contains the text as `output` already decodes it, with replacement characters.
- `check()` must not raise anything other than `AssertionError`, and must not modify the `Result`, whether it returns or raises.

## Examples

Chaining on success, and expecting a specific failure code:

```python
output = runner.invoke(cli, ["Peter"]).check().output
runner.invoke(cli, ["--bad-option"]).check(2)
```

For a command that echoes `boom` and then calls `ctx.exit(3)`, `result.check()` raises an `AssertionError` with exactly this message:

```python
"Expected exit code 0, got 3.\n\nOutput:\nboom\n"
```

For a command that echoes `before` and then raises `ValueError("broken")`, the message is the following, where `{formatted}` is the formatted traceback ending in `ValueError: broken\n`:

```python
"Expected exit code 0, got 1.\n\nOutput:\nbefore\n\n\nTraceback:\n{formatted}"
```

The output's own trailing newline is kept in addition to the two newlines that precede `Traceback:`.

## Constraints

- Keep all existing behaviour unchanged and all existing tests passing.
- Do not rename, remove, or change the signature of any existing API, including the `Result` constructor, attributes, and properties.
- Do not add any third-party dependencies.
- Follow the project's conventions: type annotations, a docstring with a `versionadded` note for 8.6.0, a changelog entry in `CHANGES.md`, and a short mention in the testing documentation.

