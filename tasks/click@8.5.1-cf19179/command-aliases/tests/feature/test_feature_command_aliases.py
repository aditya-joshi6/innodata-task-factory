import pytest

import click
from click.shell_completion import ShellComplete


def _echo_command(name, **kwargs):
    """A command that reports its own name and the name it was invoked as."""

    @click.command(name, **kwargs)
    @click.pass_context
    def cmd(ctx):
        click.echo(f"{name}:{ctx.info_name}")

    return cmd


def _lookup(group, name):
    return group.get_command(click.Context(group), name)


def test_aliases_attribute():
    declared = ["rm", "del"]
    cmd = click.Command("remove", aliases=declared)
    declared.append("changed")

    assert cmd.aliases == ("rm", "del")
    assert click.Command("remove").aliases == ()
    assert click.Command("remove", aliases=None).aliases == ()
    assert click.Group("remote", aliases=["r"]).aliases == ("r",)


def test_invoke_by_alias(runner):
    @click.group()
    @click.pass_context
    def cli(ctx):
        click.echo(f"invoked_subcommand={ctx.invoked_subcommand}")

    @cli.command(aliases=["rm", "del"])
    @click.argument("path")
    @click.pass_context
    def remove(ctx, path):
        click.echo(f"{ctx.info_name} {path}")

    for name in "remove", "rm", "del":
        result = runner.invoke(cli, [name, "a.txt"], catch_exceptions=False)
        assert result.output == "invoked_subcommand=remove\nremove a.txt\n"

    result = runner.invoke(cli, ["rm", "--help"], prog_name="cli")
    assert result.exit_code == 0
    assert "\nUsage: cli remove [OPTIONS] PATH\n" in result.output


def test_alias_in_nested_and_chained_groups(runner):
    inner = click.Group(
        "remote", commands=[_echo_command("remove", aliases=["rm"])], aliases=["r"]
    )
    cli = click.Group("cli", commands=[inner])
    result = runner.invoke(cli, ["r", "rm", "--help"])
    assert result.output.startswith("Usage: cli remote remove [OPTIONS]\n")

    chain = click.Group(
        "cli",
        chain=True,
        commands=[
            _echo_command("build", aliases=["b"]),
            _echo_command("test", aliases=["t"]),
        ],
    )
    result = runner.invoke(chain, ["b", "test", "t"])
    assert result.output == "build:build\ntest:test\ntest:test\n"


@pytest.mark.parametrize("real_first", [True, False])
def test_name_takes_precedence_over_alias(runner, real_first):
    real = _echo_command("rm")
    aliased = _echo_command("remove", aliases=["rm", "del"])
    commands = [real, aliased] if real_first else [aliased, real]
    cli = click.Group("cli", commands=commands)

    assert _lookup(cli, "rm") is real
    assert _lookup(cli, "del") is aliased
    assert runner.invoke(cli, ["rm"]).output == "rm:rm\n"


def test_last_added_wins_for_shared_alias():
    # Names are chosen so that the result doesn't match alphabetical order.
    cli = click.Group("cli")
    last = click.Command("alpha", aliases=["x"])
    cli.add_command(click.Command("mid", aliases=["x"]))
    cli.add_command(click.Command("zeta", aliases=["x"]))
    cli.add_command(last)

    assert _lookup(cli, "x") is last


def test_aliases_follow_registered_commands():
    cli = click.Group("cli")
    first = click.Command("remove", aliases=["rm"])
    second = click.Command("erase", aliases=["rm"])
    assert _lookup(cli, "rm") is None

    cli.add_command(first)
    assert _lookup(cli, "rm") is first

    cli.commands["erase"] = second
    assert _lookup(cli, "rm") is second

    del cli.commands["erase"]
    assert _lookup(cli, "rm") is first

    first.aliases = ("del",)
    assert _lookup(cli, "rm") is None
    assert _lookup(cli, "del") is first


def test_primary_name_is_registered_name(runner):
    """A command added under another name is known by that name."""
    cli = click.Group("cli")
    cli.add_command(_echo_command("remove", aliases=["rm"]), name="erase")

    assert runner.invoke(cli, ["erase"]).output == "remove:erase\n"
    assert runner.invoke(cli, ["rm"]).output == "remove:erase\n"


def test_help_shows_aliases(runner):
    cli = click.Group(
        "cli",
        commands=[
            click.Command("remove", help="Remove a file.", aliases=["rm", "del"]),
            click.Command("add", help="Add a file."),
            click.Command("secret", help="Hidden.", aliases=["s3"], hidden=True),
        ],
    )
    result = runner.invoke(cli, ["--help"])

    assert result.output == (
        "Usage: cli [OPTIONS] COMMAND [ARGS]...\n"
        "\n"
        "Options:\n"
        "  --help  Show this message and exit.\n"
        "\n"
        "Commands:\n"
        "  add               Add a file.\n"
        "  remove (rm, del)  Remove a file.\n"
    )
    assert runner.invoke(cli, ["s3"]).exit_code == 0


def test_aliases_not_listed_completed_or_in_info_dict():
    remove = click.Command(
        "remove", params=[click.Option(["--force"])], aliases=["rm", "rmv"]
    )
    cli = click.Group("cli", commands=[remove])
    ctx = click.Context(cli)

    def complete(args, incomplete):
        comp = ShellComplete(cli, {}, "cli", "_CLI_COMPLETE")
        return [c.value for c in comp.get_completions(args, incomplete)]

    assert cli.list_commands(ctx) == ["remove"]
    assert complete([], "r") == ["remove"]
    assert complete([], "rm") == []
    # Parameters are still completed after an alias.
    assert complete(["rm"], "--f") == ["--force"]

    info = cli.to_info_dict(ctx)
    assert list(info["commands"]) == ["remove"]
    assert "aliases" not in info
    assert "aliases" not in info["commands"]["remove"]


def test_no_such_command_suggests_only_names(runner):
    cli = click.Group(
        "cli", commands=[click.Command("remove", aliases=["delete", "removed"])]
    )

    result = runner.invoke(cli, ["delet"])
    assert result.exit_code == 2
    assert result.output.endswith("\nError: No such command 'delet'.\n")

    result = runner.invoke(cli, ["remov"])
    assert result.exit_code == 2
    assert result.output.endswith(
        "\nError: No such command 'remov'. Did you mean 'remove'?\n"
    )


def test_token_normalize_func(runner):
    cli = click.Group("cli", commands=[_echo_command("remove", aliases=["rm"])])

    result = runner.invoke(cli, ["RM"])
    assert result.exit_code == 2
    assert "No such command 'RM'." in result.output

    result = runner.invoke(cli, ["RM"], token_normalize_func=str.lower)
    assert result.output == "remove:remove\n"


def test_command_collection(runner):
    """Names in any source take precedence over aliases in all sources."""
    own = _echo_command("own", aliases=["o", "real"])
    remove = _echo_command("remove", aliases=["rm", "real", "x"])
    real = _echo_command("real")
    other = _echo_command("other", aliases=["x"])
    cli = click.CommandCollection(
        "cli",
        commands=[own],
        sources=[
            click.Group("a", commands=[remove]),
            click.Group("b", commands=[real, other]),
        ],
    )

    assert _lookup(cli, "real") is real
    assert _lookup(cli, "x") is remove
    assert runner.invoke(cli, ["o"]).output == "own:own\n"
    assert runner.invoke(cli, ["rm"]).output == "remove:remove\n"
    assert "  remove (rm, real, x)" in runner.invoke(cli, ["--help"]).output
