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
