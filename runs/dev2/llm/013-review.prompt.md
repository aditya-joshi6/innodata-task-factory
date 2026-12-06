You are auditing a coding task for fairness. Below is the task statement given to the solver, and the hidden tests used to grade it. List every behaviour a test asserts that a careful solver could NOT derive from the statement (e.g. a name, signature, default, message text, ordering, or edge case that is missing or contradicts the statement). Ignore test helper details.

# Statement
# Run a default subcommand when none is named

Command line tools often want `tool file.txt` to be shorthand for `tool run file.txt`, while still offering other subcommands such as `tool status`. In Click this currently requires a third-party extension or an override of `Group.resolve_command`. Add a `default_command` parameter to `Group` that names the subcommand to use when the user does not name one.

## Requirements

### API

- `click.Group` (in `click.core`) accepts a new keyword parameter `default_command: str | None = None`, stored as `self.default_command`. It also works through `@click.group(default_command="run")`.
- With `None`, behaviour is unchanged.
- The constructor raises `ValueError` for incompatible parameters, with these exact messages:
  - `'default_command' cannot be combined with 'chain=True'.`
  - `'default_command' cannot be combined with 'invoke_without_command=True'.`

### Choosing the subcommand

After the group's own options are parsed:

- **No tokens remain:** the default command is invoked with no arguments. This applies to `cli`, `cli --verbose` (where `--verbose` is a group flag) and `cli --`.
- **The first token is a known subcommand**, after the usual `token_normalize_func` handling: that subcommand is invoked as usual.
- **The first token is not a known subcommand:** the default command is invoked with all remaining tokens, including the first. Tokens are forwarded as the user typed them, not normalized by the group. An empty string or `-` counts as an ordinary unknown token.

Only the first remaining token is checked against subcommand names, so `cli a status` passes both `a` and `status` to the default command.

### Options and `--`

- Options before the first positional token belong to the group. One the group does not know gives the usual no such option error and is not forwarded.
- The group consumes the first `--`, and the remaining tokens follow the rules above, even if the first one looks like an option:
  - `cli -- file.txt` behaves like `cli run file.txt`.
  - `cli -- status` invokes `status`.
  - `cli -- --upper a` behaves like `cli run --upper a`.
  - `cli -- -- --upper` behaves like `cli run -- --upper`.

### Invocation

- The group callback runs before the default command, as for any subcommand, and `ctx.invoked_subcommand` is the default command's name.
- The group's result callback processes the default command's return value as usual.
- The default command's context uses the `default_command` name as its `info_name`, so its usage line starts with `Usage: cli run`.

### Lookup

- The default command is looked up with `get_command` at invocation, so it may be registered after the group is created or provided by an overridden `get_command`.
- If it is needed but does not exist, `RuntimeError` is raised with the message `Default command {name!r} is not registered.`, for example `Default command 'nope' is not registered.` This happens before the group callback runs.
- A missing default command has no effect when the user names a known subcommand.

### Help and introspection

- When `no_args_is_help` is not given, it is `False` if `default_command` is set.
- With an explicit `no_args_is_help=True`, running the group with no arguments at all shows the group help, with Click's existing output and exit code for that case. `cli --verbose` still invokes the default command.
- When `subcommand_metavar` is not given and `default_command` is set, the usage line shows `[COMMAND] [ARGS]...`. An explicit `subcommand_metavar` is used unchanged.
- `cli --help` shows the group help.
- `to_info_dict` output is unchanged; it does not include `default_command`.

### Shell completion

- Completing the first token after `cli` still offers the group's subcommands.
- After an unknown first token, completion is for the default command: `cli file.txt --u` offers the `--upper` option of `run`.
- If the default command is not registered, completion does not raise. It falls back to the group's own completions, so `cli file.txt --v` offers the group's `--verbose`.

## Constraints

- Keep existing behaviour and existing tests passing.
- Do not rename or remove existing APIs, or change their signatures beyond adding the new parameter.
- Do not add dependencies.

## Example

```python
import click

@click.group(default_command="run")
@click.option("--verbose", is_flag=True)
def cli(verbose):
    pass

@cli.command()
@click.argument("files", nargs=-1)
@click.option("--upper", is_flag=True)
def run(files, upper):
    click.echo(f"run {list(files)} upper={upper}")

@cli.command()
def status():
    click.echo("status")
```

```console
$ cli
run [] upper=False
$ cli file.txt --upper
run ['file.txt'] upper=True
$ cli status
status
$ cli run status
run ['status'] upper=False
```

# Hidden tests
```python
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

```

Return ONLY JSON: {"fair": true|false, "gaps": ["..."]}