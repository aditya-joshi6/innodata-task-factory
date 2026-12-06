You are working in a git checkout of the Python library `click`. Implement the task below in the library source. The task statement is the complete specification.

You may run the existing test suite and write your own tests with this interpreter:
  PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider tests/
Do not modify or delete existing tests. Do not commit. Finish with a 3-line summary.

--- TASK STATEMENT ---
# Limit invalid prompt retries with `max_attempts`

`click.prompt` asks again every time it receives an invalid value, with no upper bound. This can hang scripted runs that keep supplying bad input, and it frustrates users who cannot work out what a valid value looks like. Add an opt-in limit to `click.prompt`, and a matching argument for option prompts, that aborts after a fixed number of failed attempts.

## Requirements

### `click.prompt` (in `click.termui`)

Add a new parameter after the existing ones:

```python
click.prompt(..., max_attempts: int | None = None)
```

- `None` (the default) keeps the current unlimited behaviour.
- A value less than 1 raises `ValueError` before anything is printed or read, with exactly this message:

  ```text
  'max_attempts' must be at least 1.
  ```

- Each of these counts as one failed attempt:
  - Converting the value (`value_proc`, or the conversion derived from `type`) raises `UsageError`. This includes accepting a default that fails conversion, for example by pressing Enter at a prompt with `type=int, default="bad"`.
  - The confirmation value does not match the first value when `confirmation_prompt` is used.
- Both kinds of failure share a single count within one `prompt` call.
- These do not count as failed attempts:
  - Empty input at the main prompt when there is no default. It asks again as it does today.
  - Empty input at the confirmation prompt that only causes the confirmation to be asked again, as it does today.
- Every failed attempt, including the last, echoes its existing error message unchanged:
  - `Error: <message>` for a conversion failure, such as `Error: 'x' is not a valid integer.`
  - `Error: The two entered values do not match.` for a mismatch.
- When the number of failed attempts reaches `max_attempts`, raise `click.Abort` after echoing that attempt's error. Do not prompt again or read more input, and do not print any additional message from `prompt` itself. In standalone mode, Click's existing handling then prints `Aborted!` and exits with code 1.
- A valid value (and matching confirmation, if requested) is returned normally regardless of earlier failures, including on the last allowed attempt.
- Exceptions other than `UsageError` raised by `value_proc` propagate as they do today.

### `click.Option` (in `click.core`)

Add a new keyword argument:

```python
click.Option(..., prompt_max_attempts: int | None = None)
```

- Store it as the public attribute `Option.prompt_max_attempts`, which is `None` when not given.
- `Option.prompt_for_value` forwards it to `prompt` as `max_attempts`.
- Constructing an `Option` with a value less than 1 raises `ValueError` with the same message as above, `'max_attempts' must be at least 1.` (it names `max_attempts`, not `prompt_max_attempts`). This applies whether or not `prompt` is enabled.
- It works through the `@click.option` decorator like any other option argument.
- It has no effect on boolean flag options, which prompt using `confirm()`. Those keep asking until they get a valid answer, even with `prompt_max_attempts=1`.
- The output of `Option.to_info_dict()` is unchanged, and must not include the new setting.

## Examples

```python
value = click.prompt("N", type=int, max_attempts=2)
```

In a standalone command, entering `x` and then `y` produces:

```text
N: x
Error: 'x' is not a valid integer.
N: y
Error: 'y' is not a valid integer.
Aborted!
```

For an option prompt:

```python
@click.command()
@click.option("--count", type=int, prompt=True, prompt_max_attempts=3)
def cli(count):
    click.echo(count)
```

## Constraints

- Existing behaviour must not change when the new arguments are not used, and the existing test suite must keep passing.
- Do not rename, remove, or reorder existing public APIs or parameters.
- Do not change the signature or behaviour of `confirm()`.
- Keep type annotations accurate, including the overloads of `prompt`.
- Document the new parameters in the relevant docstrings and add a changelog entry.

