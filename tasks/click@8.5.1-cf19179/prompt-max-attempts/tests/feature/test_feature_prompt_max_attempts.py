from __future__ import annotations

import pytest

import click

MISMATCH = "Error: The two entered values do not match.\n"


def invalid_int(value):
    return f"Error: '{value}' is not a valid integer.\n"


def prompt_command(**kwargs):
    @click.command()
    def cli():
        click.echo(f"got {click.prompt('N', **kwargs)!r}")

    return cli


def test_aborts_after_limit(runner):
    """The last error is shown, then the prompt aborts with input left over."""
    cli = prompt_command(type=int, max_attempts=3)
    result = runner.invoke(cli, input="x\n" * 3 + "5\n")
    assert result.exit_code == 1
    assert result.output == f"N: x\n{invalid_int('x')}" * 3 + "Aborted!\n"


def test_raises_abort(runner):
    cli = prompt_command(type=int, max_attempts=1)
    result = runner.invoke(cli, input="x\n5\n", standalone_mode=False)
    assert isinstance(result.exception, click.Abort)
    assert result.output == f"N: x\n{invalid_int('x')}"


def test_success_on_last_attempt(runner):
    cli = prompt_command(type=int, max_attempts=3)
    result = runner.invoke(cli, input="x\ny\n5\n")
    assert result.exit_code == 0
    assert result.output == (
        f"N: x\n{invalid_int('x')}N: y\n{invalid_int('y')}N: 5\ngot 5\n"
    )


def test_none_is_unlimited(runner):
    cli = prompt_command(type=int, max_attempts=None)
    result = runner.invoke(cli, input="x\n" * 50 + "5\n")
    assert result.exit_code == 0
    assert result.output.count(invalid_int("x")) == 50
    assert result.output.endswith("got 5\n")


@pytest.mark.parametrize("value", [0, -1])
def test_prompt_invalid_limit(runner, value):
    cli = prompt_command(max_attempts=value)
    result = runner.invoke(cli, input="a\n")
    assert isinstance(result.exception, ValueError)
    assert str(result.exception) == "'max_attempts' must be at least 1."
    assert result.output == ""


def test_empty_input_does_not_count(runner):
    cli = prompt_command(type=int, max_attempts=2)
    result = runner.invoke(cli, input="\n\n\nx\n\n\n5\n")
    assert result.exit_code == 0
    assert result.output.count("Error") == 1
    assert result.output.endswith("N: 5\ngot 5\n")


def test_invalid_default_counts(runner):
    """Accepting a default that fails conversion is a failed attempt."""
    cli = prompt_command(type=int, default="bad", max_attempts=2)
    result = runner.invoke(cli, input="\n\n5\n")
    assert result.exit_code == 1
    assert result.output == f"N [bad]: \n{invalid_int('bad')}" * 2 + "Aborted!\n"


def test_confirmation_mismatch_counts(runner):
    """Mismatches and invalid values share one count. An empty confirmation
    is asked again without counting.
    """
    cli = prompt_command(type=int, confirmation_prompt=True, max_attempts=2)
    result = runner.invoke(cli, input="x\n1\n\n2\n3\n3\n")
    assert result.exit_code == 1
    assert result.output == (
        f"N: x\n{invalid_int('x')}"
        "N: 1\nRepeat for confirmation: \nRepeat for confirmation: 2\n"
        f"{MISMATCH}Aborted!\n"
    )


def test_only_usage_error_counts(runner):
    """Other exceptions from ``value_proc`` still propagate."""

    def convert(value):
        if value == "usage":
            raise click.UsageError("nope")
        raise RuntimeError("boom")

    cli = prompt_command(value_proc=convert, max_attempts=2)
    result = runner.invoke(cli, input="usage\nother\n")
    assert isinstance(result.exception, RuntimeError)
    assert result.output == "N: usage\nError: nope\nN: other\n"


def test_option_forwards_limit(runner):
    @click.command()
    @click.option("--n", type=int, prompt=True, prompt_max_attempts=2)
    def cli(n):
        click.echo(f"got {n!r}")

    result = runner.invoke(cli, input="x\ny\n5\n")
    assert result.exit_code == 1
    assert result.output == (
        f"N: x\n{invalid_int('x')}N: y\n{invalid_int('y')}Aborted!\n"
    )

    result = runner.invoke(cli, input="x\n5\n")
    assert result.exit_code == 0
    assert result.output.endswith("got 5\n")


def test_option_attribute_and_info_dict():
    plain = click.Option(["--n"], prompt=True)
    limited = click.Option(["--n"], prompt=True, prompt_max_attempts=3)
    assert plain.prompt_max_attempts is None
    assert limited.prompt_max_attempts == 3
    assert limited.to_info_dict() == plain.to_info_dict()


@pytest.mark.parametrize(("prompt", "value"), [(True, 0), (False, -1)])
def test_option_invalid_limit(prompt, value):
    with pytest.raises(ValueError) as exc_info:
        click.Option(["--n"], prompt=prompt, prompt_max_attempts=value)

    assert str(exc_info.value) == "'max_attempts' must be at least 1."


def test_boolean_flag_confirm_is_not_limited(runner):
    @click.command()
    @click.option("--yes/--no", prompt=True, default=None, prompt_max_attempts=1)
    def cli(yes):
        click.echo(f"got {yes!r}")

    result = runner.invoke(cli, input="x\nx\ny\n")
    assert result.exit_code == 0
    assert result.output.count("Error: invalid input\n") == 2
    assert result.output.endswith("got True\n")
