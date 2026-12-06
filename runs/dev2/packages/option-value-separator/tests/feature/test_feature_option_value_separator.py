from __future__ import annotations

import pytest

import click
from click.shell_completion import ShellComplete


def make_cli(**attrs):
    attrs = {"multiple": True, "value_separator": ",", **attrs}

    @click.command()
    @click.option("--tag", **attrs)
    def cli(tag):
        click.echo(repr(tag))

    return cli


def assert_empty_value_error(result, value):
    assert result.exit_code == 2
    assert (
        f"Error: Invalid value for '--tag': {value!r} contains an empty value.\n"
        in result.output
    )


@pytest.mark.parametrize(
    ("separator", "args", "expect"),
    [
        (",", ["--tag", "a,b", "--tag", "c"], ("a", "b", "c")),
        (",", ["--tag", "c", "--tag=b,a"], ("c", "b", "a")),
        (",", ["--tag", " a, b c "], ("a", "b c")),
        ("::", ["--tag", "a:b::c"], ("a:b", "c")),
        (",", [], ()),
        (None, ["--tag", "a, b", "--tag", ""], ("a, b", "")),
    ],
)
def test_command_line(runner, separator, args, expect):
    cli = make_cli(value_separator=separator)
    assert cli.params[0].value_separator == separator
    result = runner.invoke(cli, args)
    assert result.output == f"{expect!r}\n"


def test_split_before_type_conversion(runner):
    cli = make_cli(type=int)
    assert runner.invoke(cli, ["--tag", "1, 2"]).output == "(1, 2)\n"

    result = runner.invoke(cli, ["--tag", "1,x"])
    assert result.exit_code == 2
    assert "Invalid value for '--tag': 'x' is not a valid integer." in result.output


@pytest.mark.parametrize("value", ["a,,b", ",a", "a,", "a, ,b", "", " ", ","])
def test_empty_piece(runner, value):
    cli = make_cli()
    assert_empty_value_error(runner.invoke(cli, ["--tag", "ok", "--tag", value]), value)

    with pytest.raises(click.BadParameter) as exc_info:
        cli.main(["--tag", value], standalone_mode=False)

    assert exc_info.value.message == f"{value!r} contains an empty value."
    assert exc_info.value.param is cli.params[0]


@pytest.mark.parametrize("type", [str, click.Path()])
def test_envvar(runner, type):
    cli = make_cli(type=type, envvar="TAG", default=["d"])
    # Neither whitespace nor the path separator split the value.
    result = runner.invoke(cli, env={"TAG": "a b, c:d;e"})
    assert result.output == "('a b', 'c:d;e')\n"
    assert runner.invoke(cli, env={"TAG": ""}).output == "('d',)\n"

    for value in "a,,b", " ":
        assert_empty_value_error(runner.invoke(cli, env={"TAG": value}), value)


def test_auto_envvar(runner):
    result = runner.invoke(
        make_cli(type=int), env={"APP_TAG": "1,2"}, auto_envvar_prefix="APP"
    )
    assert result.output == "(1, 2)\n"


@pytest.mark.parametrize(
    ("value", "expect"),
    [
        ("a, b", ("a", "b")),
        (lambda: "a,b", ("a", "b")),
        (["a, b", ""], ("a, b", "")),
        (("a,b", "c"), ("a,b", "c")),
    ],
)
def test_default_map(runner, value, expect):
    cli = make_cli(default=["d"])
    result = runner.invoke(cli, default_map={"tag": value})
    assert result.output == f"{expect!r}\n"

    for bad in "a,,b", "":
        assert_empty_value_error(runner.invoke(cli, default_map={"tag": bad}), bad)


def test_default_map_context_invoke(runner):
    """``Context.invoke`` fills in values with ``get_default``."""

    @click.group()
    def cli():
        pass

    cli.add_command(make_cli(), "other")
    cli.commands["other"].name = "other"

    @cli.command()
    @click.pass_context
    def run(ctx):
        ctx.parent.invoke(cli.commands["other"])

    result = runner.invoke(cli, ["run"], default_map={"other": {"tag": "a, b"}})
    assert result.output == "('a', 'b')\n"


def test_default_and_flag_value_not_split(runner):
    cli = make_cli(default=["a, b", ""])
    assert runner.invoke(cli).output == "('a, b', '')\n"

    cli = make_cli(is_flag=False, flag_value="x,y")
    assert runner.invoke(cli, ["--tag", "a,b", "--tag"]).output == "('a', 'b', 'x,y')\n"


@pytest.mark.parametrize(
    ("attrs", "expect"),
    [
        ({}, "--tag TEXT[,...]"),
        ({"value_separator": "::", "type": int}, "--tag INTEGER[::...]"),
        ({"type": click.Choice(["a", "b"])}, "--tag [a|b][,...]"),
        ({"metavar": "TAGS"}, "--tag TAGS"),
    ],
)
def test_metavar(runner, attrs, expect):
    result = runner.invoke(make_cli(help="Tags.", **attrs), ["--help"])
    assert f"  {expect}  " in result.output


@pytest.mark.parametrize(
    ("attrs", "message"),
    [
        (
            {"value_separator": "", "multiple": False, "nargs": 2, "prompt": True},
            "'value_separator' must not be empty.",
        ),
        (
            {"multiple": False, "nargs": 2, "prompt": True},
            "'value_separator' requires 'multiple=True'.",
        ),
        ({"nargs": 2, "prompt": True}, "'value_separator' requires 'nargs=1'."),
        ({"type": (str, int)}, "'value_separator' requires 'nargs=1'."),
        ({"prompt": True}, "'value_separator' cannot be combined with 'prompt'."),
    ],
)
def test_invalid_config(attrs, message):
    attrs = {"multiple": True, "value_separator": ",", **attrs}

    with pytest.raises(TypeError) as exc_info:
        click.Option(["--tag"], **attrs)

    assert str(exc_info.value) == message


def test_info_dict_unchanged():
    plain = click.Option(["--tag"], multiple=True)
    separated = click.Option(["--tag"], multiple=True, value_separator=",")
    assert separated.to_info_dict() == plain.to_info_dict()


def test_empty_piece_does_not_break_completion():
    """Resilient parsing must not fail on an invalid value."""
    cli = make_cli(envvar="TAG")
    comp = ShellComplete(cli, {}, "cli", "_CLI_COMPLETE")
    completions = comp.get_completions(["--tag", "a,,b"], "--t")
    assert [c.value for c in completions] == ["--tag"]
