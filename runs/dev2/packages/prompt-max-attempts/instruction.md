# Limit the number of invalid answers to a prompt

`click.prompt()` asks again forever when the input is invalid. This is undesirable for password or PIN entry, where the number of tries should be bounded, and for scripts that keep feeding bad input. Add a way to stop after a fixed number of invalid answers, both when calling `prompt()` directly and when an option prompts for its value.

## Requirements

### `click.prompt()` (in `click.termui`)

Add the keyword parameter `max_attempts: int | None = None`.

- With `None`, the prompt repeats without limit, exactly as it does now.
- A value below 1 raises `ValueError` with the message `'max_attempts' must be at least 1.` before anything is printed or read.
- An attempt fails when either of these happens:
  - The value is rejected by conversion, meaning the type or `value_proc` raises `UsageError` (including subclasses such as `BadParameter`).
  - The confirmation does not match the value.
- Both kinds of failure count toward the same limit. The count is not reset when a later value converts successfully but its confirmation does not match.
- Every failed attempt, including the last, prints its existing error line to the same stream as before. Examples:
  - `Error: 'x' is not a valid integer.`
  - `Error: The two entered values do not match.`
- When the number of failed attempts reaches `max_attempts`, raise `ClickException` with the message `Too many invalid attempts.` Raise `ClickException` itself, not a subclass such as `UsageError`. Do not show the prompt again or read any more input. `prompt()` does not print this message itself.
- A valid answer on any attempt up to and including the last is returned normally. `max_attempts=1` gives a single try.
- Empty input that the prompt already silently asks for again, because there is no default, does not count as an attempt. This applies to both the value and its confirmation.
- Empty input that selects a default is an answer. If that default fails conversion, it counts as a failed attempt.
- End of input and Ctrl+C raise `Abort` as before, regardless of how many attempts are left.

### `click.Option` (in `click.core`)

Add the keyword parameter `prompt_max_attempts: int | None = None`, stored as the attribute `self.prompt_max_attempts`. When the option prompts for a value, this is the limit for that prompt.

- If `prompt_max_attempts` is not `None`, validate it when the option is constructed, in this order:
  1. If prompting is not enabled for the option, raise `TypeError` with the message `'prompt_max_attempts' requires 'prompt'.` This takes precedence even if the number is also invalid.
  2. If the value is below 1, raise `ValueError` with the message `'prompt_max_attempts' must be at least 1.`
- Values rejected by the option's callback with `BadParameter` already cause the prompt to repeat, so they count as failed attempts.
- In standalone mode, reaching the limit prints `Error: Too many invalid attempts.` to stderr, without usage text, and exits with code 1. The error lines for the individual attempts still go to stdout, as before.
- The limit applies only to prompted values. An invalid value given on the command line is still reported as a normal usage error with exit code 2.
- Boolean flag options prompt with `confirm()`, which is unchanged. `prompt_max_attempts` is accepted on them but does not limit how often they ask.
- `password_option` accepts `prompt_max_attempts` through its existing keyword arguments. Mismatched confirmations count toward the limit.

## Examples

```python
value = click.prompt("Please enter a valid integer", type=int, max_attempts=3)
```

```python
@click.command()
@click.option("--pin", type=int, prompt=True, hide_input=True, prompt_max_attempts=3)
def unlock(pin):
    click.echo("Checking PIN")
```

With `--n` declared as `type=int, prompt=True, prompt_max_attempts=2`, two invalid answers end the command:

```text
N: x
Error: 'x' is not a valid integer.
N: x
Error: 'x' is not a valid integer.
Error: Too many invalid attempts.
```

## Constraints

- Existing behaviour must not change when the new parameters are not used, and all existing tests must keep passing.
- Do not rename or remove existing APIs, and do not change the order of existing parameters. Existing message texts must stay the same.
- Keep the type annotations complete, including the overloads of `prompt()`.
- Document the new parameters in the docstrings, and add a changelog entry in `CHANGES.md`.
