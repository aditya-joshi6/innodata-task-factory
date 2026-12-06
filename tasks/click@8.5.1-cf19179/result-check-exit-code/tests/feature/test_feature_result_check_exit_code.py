from __future__ import annotations

import traceback

import pytest

import click
from click.testing import CliRunner
from click.testing import Result


def make_result(runner, output=b"", exit_code=1, exception=None, exc_info=None):
    return Result(
        runner=runner,
        stdout_bytes=output,
        stderr_bytes=b"",
        output_bytes=output,
        return_value=None,
        exit_code=exit_code,
        exception=exception,
        exc_info=exc_info,
    )


@click.command()
@click.argument("code", type=int)
def exits(code):
    click.echo("boom")
    click.get_current_context().exit(code)


@click.command()
def crashes():
    click.echo("before")
    raise ValueError("broken")


def test_success_returns_self(runner):
    result = runner.invoke(exits, ["0"])
    assert result.check() is result
    assert runner.invoke(exits, ["0"]).check().output == "boom\n"


def test_expected_nonzero_returns_self(runner):
    result = runner.invoke(exits, ["3"])
    assert result.check(3) is result
    assert result.check(exit_code=3) is result


def test_expected_code_with_unhandled_exception_returns_self(runner):
    """Only the exit code matters, not whether an exception was captured."""
    result = runner.invoke(crashes)
    assert result.check(1) is result


@pytest.mark.parametrize(("expected", "actual"), [(0, 3), (2, 3)])
def test_exit_mismatch_message(runner, expected, actual):
    result = runner.invoke(exits, [str(actual)])
    assert isinstance(result.exception, SystemExit)
    assert result.exc_info is not None

    with pytest.raises(AssertionError) as exc_info:
        result.check(expected)

    assert type(exc_info.value) is AssertionError
    assert exc_info.value.args == (
        f"Expected exit code {expected}, got {actual}.\n\nOutput:\nboom\n",
    )


def test_unhandled_exception_message(runner):
    result = runner.invoke(crashes)

    with pytest.raises(AssertionError) as exc_info:
        result.check()

    message = str(exc_info.value)
    formatted = "".join(traceback.format_exception(*result.exc_info))
    assert message == (
        "Expected exit code 0, got 1.\n\nOutput:\nbefore\n"
        f"\n\nTraceback:\n{formatted}"
    )
    assert "in crashes\n" in message
    assert message.endswith("ValueError: broken\n")


def test_chained_exception_traceback(runner):
    @click.command()
    def cli():
        try:
            raise KeyError("cause")
        except KeyError as e:
            raise RuntimeError("effect") from e

    with pytest.raises(AssertionError) as exc_info:
        runner.invoke(cli).check()

    message = str(exc_info.value)
    assert "KeyError: 'cause'\n" in message
    assert message.endswith("RuntimeError: effect\n")


def test_unexpected_success_message(runner):
    """A successful exit leaves ``exception`` as ``None`` while ``exc_info`` is
    set, so the traceback is shown.
    """
    result = runner.invoke(exits, ["0"])
    assert result.exception is None

    with pytest.raises(AssertionError) as exc_info:
        result.check(1)

    formatted = "".join(traceback.format_exception(*result.exc_info))
    assert str(exc_info.value) == (
        f"Expected exit code 1, got 0.\n\nOutput:\nboom\n\n\nTraceback:\n{formatted}"
    )


def test_no_exc_info_has_no_traceback(runner):
    result = make_result(runner, b"out\n", exception=ValueError("broken"))

    with pytest.raises(AssertionError) as exc_info:
        result.check()

    assert str(exc_info.value) == "Expected exit code 0, got 1.\n\nOutput:\nout\n"


@pytest.mark.parametrize("output", ["", "  \n\n padded \t\n\n", "no newline"])
def test_output_is_not_stripped(runner, output):
    with pytest.raises(AssertionError) as exc_info:
        make_result(runner, output.encode()).check()

    assert str(exc_info.value) == f"Expected exit code 0, got 1.\n\nOutput:\n{output}"


def test_output_mixes_stdout_and_stderr(runner):
    @click.command()
    def cli():
        click.echo("one")
        click.echo("two", err=True)
        click.echo("three")
        raise SystemExit(4)

    with pytest.raises(AssertionError) as exc_info:
        runner.invoke(cli).check()

    assert str(exc_info.value) == (
        "Expected exit code 0, got 4.\n\nOutput:\none\ntwo\nthree\n"
    )


def test_undecodable_output():
    """Output that is invalid in the runner's charset doesn't hide the failure."""
    with pytest.raises(AssertionError) as exc_info:
        make_result(CliRunner(charset="utf-8"), b"\xff\r\n").check()

    assert str(exc_info.value) == "Expected exit code 0, got 1.\n\nOutput:\n�\n"


def test_result_is_not_modified(runner):
    result = runner.invoke(crashes)
    before = dict(vars(result))
    result.check(1)

    with pytest.raises(AssertionError):
        result.check()

    assert vars(result) == before
