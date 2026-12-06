You are auditing a coding task for fairness. Below is the task statement given to the solver, and the hidden tests used to grade it. List every behaviour a test asserts that a careful solver could NOT derive from the statement (e.g. a name, signature, default, message text, ordering, or edge case that is missing or contradicts the statement). Ignore test helper details.

# Statement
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

# Hidden tests
```python
from __future__ import annotations

import pytest

import click

INT_ERROR = "Error: 'x' is not a valid integer."
MATCH_ERROR = "Error: The two entered values do not match."
LIMIT_MESSAGE = "Too many invalid attempts."


@pytest.fixture
def run_prompt(runner):
    """Call ``prompt()`` with the given input. Return the value or exception,
    and the captured result.
    """

    def run(input, **kwargs):
        outcome = []

        @click.command()
        def cli():
            try:
                outcome.append(click.prompt("V", **kwargs))
            except (click.ClickException, click.Abort, ValueError) as e:
                outcome.append(e)

        result = runner.invoke(cli, input=input, catch_exceptions=False)
        return outcome[0], result

    return run


def assert_limit(value):
    assert type(value) is click.ClickException
    assert value.message == LIMIT_MESSAGE


@pytest.mark.parametrize("limit", [1, 3])
def test_conversion_limit(run_prompt, limit):
    # A valid answer follows, but must not be read.
    value, result = run_prompt("x\n" * limit + "5\n", type=int, max_attempts=limit)
    assert_limit(value)
    assert result.output == f"V: x\n{INT_ERROR}\n" * limit


@pytest.mark.parametrize("limit", [1, 3])
def test_valid_on_last_attempt(run_prompt, limit):
    value, result = run_prompt(
        "x\n" * (limit - 1) + "5\n", type=int, max_attempts=limit
    )
    assert value == 5
    assert result.output == f"V: x\n{INT_ERROR}\n" * (limit - 1) + "V: 5\n"


def test_none_is_unlimited(run_prompt):
    value, result = run_prompt("x\n" * 50 + "5\n", type=int, max_attempts=None)
    assert value == 5
    assert result.output.count(INT_ERROR) == 50


def test_value_proc_usage_error_counts(run_prompt):
    def reject(value):
        raise click.UsageError(f"no {value}")

    value, result = run_prompt("a\nb\nc\n", value_proc=reject, max_attempts=2)
    assert_limit(value)
    assert result.output == "V: a\nError: no a\nV: b\nError: no b\n"


def test_conversion_and_confirmation_share_limit(run_prompt):
    kwargs = {"type": int, "confirmation_prompt": "Again", "max_attempts": 3}
    failures = "1\n2\nx\n"
    value, result = run_prompt(f"{failures}3\n4\n5\n5\n", **kwargs)
    assert_limit(value)
    assert result.output == (
        f"V: 1\nAgain: 2\n{MATCH_ERROR}\n"
        f"V: x\n{INT_ERROR}\n"
        f"V: 3\nAgain: 4\n{MATCH_ERROR}\n"
    )

    value, _ = run_prompt(f"{failures}5\n5\n", **kwargs)
    assert value == 5


def test_empty_input_not_counted(run_prompt):
    value, result = run_prompt(
        "\n\na\n\n\na\n", confirmation_prompt="Again", max_attempts=1
    )
    assert value == "a"
    assert "Error" not in result.output
    assert result.output.count("V: ") == 3
    assert result.output.count("Again: ") == 3


def test_invalid_default_counts(run_prompt):
    """Empty input that selects a default is an answer, not a silent repeat."""
    value, result = run_prompt("\n\n5\n", type=int, default="x", max_attempts=2)
    assert_limit(value)
    assert result.output.count(INT_ERROR) == 2


@pytest.mark.parametrize("exc", [EOFError, KeyboardInterrupt])
def test_abort_with_attempts_left(monkeypatch, capsys, exc):
    answers = iter(["x"])

    def fake_input(text):
        try:
            return next(answers)
        except StopIteration:
            raise exc() from None

    monkeypatch.setattr("click.termui.visible_prompt_func", fake_input)

    with pytest.raises(click.Abort):
        click.prompt("V", type=int, max_attempts=3)

    assert capsys.readouterr().out == f"{INT_ERROR}\n"


@pytest.mark.parametrize("limit", [0, -1])
def test_prompt_invalid_limit(run_prompt, limit):
    value, result = run_prompt("a\n", max_attempts=limit)
    assert type(value) is ValueError
    assert str(value) == "'max_attempts' must be at least 1."
    assert result.output == ""


def test_option_limit(runner):
    @click.command()
    @click.option("--n", type=int, prompt=True, prompt_max_attempts=2)
    def cli(n):
        click.echo(f"n={n}")

    assert cli.params[0].prompt_max_attempts == 2

    result = runner.invoke(cli, input="x\nx\n5\n")
    assert result.exit_code == 1
    assert result.stdout.count("is not a valid integer.") == 2
    assert "n=" not in result.stdout
    assert result.stderr == f"Error: {LIMIT_MESSAGE}\n"

    result = runner.invoke(cli, input="x\n5\n")
    assert result.exit_code == 0
    assert result.stdout.endswith("n=5\n")

    # The limit only applies to prompted values.
    result = runner.invoke(cli, ["--n", "x"])
    assert result.exit_code == 2
    assert LIMIT_MESSAGE not in result.output


def test_option_callback_counts(runner):
    def validate(ctx, param, value):
        if value < 10:
            raise click.BadParameter("too small")
        return value

    @click.command()
    @click.option(
        "--n", type=int, prompt=True, prompt_max_attempts=2, callback=validate
    )
    def cli(n):
        click.echo(f"n={n}")

    result = runner.invoke(cli, input="1\n2\n10\n")
    assert result.exit_code == 1
    assert result.stdout.count("Error: too small\n") == 2
    assert result.stderr == f"Error: {LIMIT_MESSAGE}\n"

    result = runner.invoke(cli, input="1\n10\n")
    assert result.exit_code == 0
    assert result.stdout.endswith("n=10\n")


def test_option_validation():
    assert click.Option(["--n"]).prompt_max_attempts is None

    # The missing prompt is reported first, even if the limit is also invalid.
    for limit in 0, 1:
        with pytest.raises(TypeError) as type_error:
            click.Option(["--n"], prompt_max_attempts=limit)

        assert str(type_error.value) == "'prompt_max_attempts' requires 'prompt'."

    for limit in 0, -1:
        with pytest.raises(ValueError) as value_error:
            click.Option(["--n"], prompt=True, prompt_max_attempts=limit)

        assert str(value_error.value) == "'prompt_max_attempts' must be at least 1."


def test_bool_flag_unaffected(runner):
    @click.command()
    @click.option("--flag", is_flag=True, prompt=True, prompt_max_attempts=1)
    def cli(flag):
        click.echo(f"flag={flag}")

    result = runner.invoke(cli, input="x\nx\ny\n")
    assert result.exit_code == 0
    assert result.output.count("Error: invalid input") == 2
    assert result.output.endswith("flag=True\n")


def test_password_option(runner):
    @click.command()
    @click.password_option(prompt_max_attempts=2)
    def cli(password):
        click.echo(f"password={password}")

    result = runner.invoke(cli, input="a\nb\nc\nd\ne\ne\n")
    assert result.exit_code == 1
    assert result.stdout.count(MATCH_ERROR) == 2
    assert result.stderr == f"Error: {LIMIT_MESSAGE}\n"

    result = runner.invoke(cli, input="a\nb\ne\ne\n")
    assert result.exit_code == 0
    assert result.stdout.endswith("password=e\n")

```

Return ONLY JSON: {"fair": true|false, "gaps": ["..."]}