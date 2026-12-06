from __future__ import annotations

import pytest

import click
from click.shell_completion import ShellComplete


def make_cli(**kwargs):
    """A group with a ``--verbose`` flag, a default ``run`` command that echoes
    what it receives, and a ``status`` command.
    """
    kwargs.setdefault("default_command", "run")

    @click.group(**kwargs)
    @click.option("--verbose", is_flag=True)
    @click.pass_context
    def cli(ctx, verbose):
        click.echo(f"cli verbose={verbose} sub={ctx.invoked_subcommand}")

    @cli.command()
    @click.argument("files", nargs=-1)
    @click.option("--upper", is_flag=True)
    @click.pass_context
    def run(ctx, files, upper):
        click.echo(f"{ctx.info_name} files={list(files)} upper={upper}")

    @cli.command()
    def status():
        click.echo("status")

    return cli


@pytest.mark.parametrize(
    ("args", "verbose"), [([], False), (["--verbose"], True), (["--"], False)]
)
def test_no_remaining_args(runner, args, verbose):
    result = runner.invoke(make_cli(), args, catch_exceptions=False)
    assert result.exit_code == 0
    assert result.output == (
        f"cli verbose={verbose} sub=run\nrun files=[] upper=False\n"
    )


@pytest.mark.parametrize(
    ("args", "expect"),
    [
        (["file.txt", "--upper"], "run files=['file.txt'] upper=True"),
        (["a", "status"], "run files=['a', 'status'] upper=False"),
        ([""], "run files=[''] upper=False"),
        (["-"], "run files=['-'] upper=False"),
        (["--", "file.txt"], "run files=['file.txt'] upper=False"),
        (["--", "--upper", "a"], "run files=['a'] upper=True"),
        (["--", "--", "--upper"], "run files=['--upper'] upper=False"),
    ],
)
def test_unknown_token_is_forwarded(runner, args, expect):
    result = runner.invoke(make_cli(), args, catch_exceptions=False)
    assert result.exit_code == 0
    assert result.output == f"cli verbose=False sub=run\n{expect}\n"


@pytest.mark.parametrize(
    ("args", "sub", "expect"),
    [
        (["status"], "status", "status"),
        (["--", "status"], "status", "status"),
        (["STATUS"], "status", "status"),
        (["run", "status"], "run", "run files=['status'] upper=False"),
        # The token used for lookup is normalized, the forwarded one is not.
        (["File.TXT"], "run", "run files=['File.TXT'] upper=False"),
    ],
)
def test_known_subcommand(runner, args, sub, expect):
    cli = make_cli(context_settings={"token_normalize_func": str.lower})
    result = runner.invoke(cli, args, catch_exceptions=False)
    assert result.exit_code == 0
    assert result.output == f"cli verbose=False sub={sub}\n{expect}\n"


def test_unknown_group_option_is_not_forwarded(runner):
    result = runner.invoke(make_cli(), ["--upper", "file.txt"])
    assert result.exit_code == 2
    assert "Usage: cli [OPTIONS] [COMMAND] [ARGS]..." in result.output
    assert "Error: No such option '--upper'." in result.output
    assert "files=" not in result.output


def test_default_command_usage(runner):
    result = runner.invoke(make_cli(), ["file.txt", "--nope"])
    assert result.exit_code == 2
    assert "Usage: cli run [OPTIONS] [FILES]..." in result.output
    assert "Error: No such option '--nope'." in result.output


def test_no_args_is_help(runner):
    assert make_cli().no_args_is_help is False
    assert make_cli(default_command=None).no_args_is_help is True

    cli = make_cli(no_args_is_help=True)
    result = runner.invoke(cli, [])
    assert result.exit_code == 2
    assert result.output.startswith("Usage: cli [OPTIONS] [COMMAND] [ARGS]...\n")
    assert "files=" not in result.output

    # Only having no arguments at all shows the help.
    result = runner.invoke(cli, ["--verbose"])
    assert result.exit_code == 0
    assert result.output == "cli verbose=True sub=run\nrun files=[] upper=False\n"


@pytest.mark.parametrize(
    ("kwargs", "metavar"),
    [({}, "[COMMAND] [ARGS]..."), ({"subcommand_metavar": "CMD"}, "CMD")],
)
def test_group_help(runner, kwargs, metavar):
    result = runner.invoke(make_cli(**kwargs), ["--help"])
    assert result.exit_code == 0
    assert result.output.startswith(f"Usage: cli [OPTIONS] {metavar}\n")
    assert "Commands:\n  run" in result.output


def test_lookup_uses_get_command(runner):
    class LazyGroup(click.Group):
        def get_command(self, ctx, cmd_name):
            if cmd_name == "lazy":
                return click.Command("other", callback=lambda: click.echo("lazy"))

            return super().get_command(ctx, cmd_name)

    cli = LazyGroup("cli", default_command="lazy")
    assert cli.default_command == "lazy"
    assert click.Group("cli").default_command is None
    result = runner.invoke(cli, [], catch_exceptions=False)
    assert result.output == "lazy\n"


@pytest.mark.parametrize("args", [[], ["file.txt"]])
def test_missing_default_command(runner, args):
    cli = make_cli(default_command="nope")
    result = runner.invoke(cli, args)
    assert type(result.exception) is RuntimeError
    assert str(result.exception) == "Default command 'nope' is not registered."
    # The group callback did not run.
    assert result.output == ""

    # It isn't needed when a subcommand is named.
    result = runner.invoke(cli, ["status"])
    assert result.exit_code == 0
    assert result.output == "cli verbose=False sub=status\nstatus\n"


@pytest.mark.parametrize("name", ["chain", "invoke_without_command"])
def test_incompatible_parameters(name):
    with pytest.raises(ValueError) as exc_info:
        click.Group("cli", default_command="run", **{name: True})

    assert str(exc_info.value) == (
        f"'default_command' cannot be combined with '{name}=True'."
    )


def test_result_callback():
    cli = click.Group(
        "cli",
        commands=[click.Command("run", callback=lambda: 42)],
        default_command="run",
        result_callback=lambda value: value + 1,
    )
    assert cli.main([], standalone_mode=False) == 43


def test_to_info_dict_unchanged():
    cli = make_cli()
    plain = make_cli(default_command=None)
    assert cli.to_info_dict(click.Context(cli)) == plain.to_info_dict(
        click.Context(plain)
    )


def test_shell_complete():
    def complete(cli, args, incomplete):
        comp = ShellComplete(cli, {}, "cli", "_CLI_COMPLETE")
        return [c.value for c in comp.get_completions(args, incomplete)]

    assert complete(make_cli(), [], "") == ["run", "status"]
    assert complete(make_cli(), ["file.txt"], "--u") == ["--upper"]
    # A missing default command doesn't break completion.
    assert complete(make_cli(default_command="nope"), ["file.txt"], "--v") == [
        "--verbose"
    ]
