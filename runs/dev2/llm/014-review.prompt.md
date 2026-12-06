You are auditing a coding task for fairness. Below is the task statement given to the solver, and the hidden tests used to grade it. List every behaviour a test asserts that a careful solver could NOT derive from the statement (e.g. a name, signature, default, message text, ordering, or edge case that is missing or contradicts the statement). Ignore test helper details.

# Statement
# Reject unknown keys in `default_map`

Applications often load `Context.default_map` from a configuration file. If a user misspells a key in that file, Click silently ignores it, and the user never learns that the setting had no effect. Add an opt-in context setting, `strict_default_map`, that reports unknown keys as a usage error.

## Requirements

### The setting

- `click.Context` (in `click.core`) accepts a new keyword parameter `strict_default_map: bool | None = None`. Like other context parameters, it can be given through a command's `context_settings` or as an extra keyword argument to `make_context()` or `main()`.
- The resolved value is available as the attribute `ctx.strict_default_map`, which is always a `bool`:
  - `True` or `False` is used as given.
  - `None` inherits the parent context's resolved value, or is `False` for a root context.
- A child command can opt out of an inherited `True` with `context_settings={"strict_default_map": False}`. Its own children then inherit `False`.
- When the value is `False`, behaviour is unchanged.

### Which keys are known

When the value is `True`, each command checks the top-level keys of its own `ctx.default_map` while parsing its arguments.

- A key is known if it equals the `name` of any parameter returned by the command's `get_params(ctx)`. This includes arguments, hidden parameters, and parameters with `expose_value=False`. Option strings do not count: for `--long-name` declared with the name `renamed`, only `renamed` is known, not `long_name` or `--long-name`.
- For a `Group`, a key is also known if `get_command(ctx, key)` returns a command. Use `get_command` rather than `list_commands`, so that lazily loaded commands are recognized. Call it only for keys that are not parameter names.
- A subcommand's section is checked only when that subcommand is invoked, and only against that subcommand's own parameters (and its own subcommands, if it is a group). Parameter names of the parent are not known to the subcommand.
- A `default_map` that is `None` or empty always passes.
- If a group has a parameter with the same name as one of its subcommands, the subcommand's inherited `default_map` may be a plain value such as a string, not a mapping. In that case there are no keys to check, and the check passes.

### The error

Unknown keys raise a plain `click.UsageError` (not a subclass) attached to the context of the command being checked, so it exits with code 2 and shows that command's usage. The messages are exactly:

- One unknown key: `Unknown default_map key {key!r}.`
- Several unknown keys, reported in a single error: `Unknown default_map keys {keys}.`, where `{keys}` is the `repr()` of each unknown key, joined by `, ` in mapping order.

For example:

```
Unknown default_map key 'nmae'.
Unknown default_map keys 'z', "it's", 'a'.
```

Keys that are not strings are formatted the same way, for example `Unknown default_map key 1.`

### When the check runs

- It runs after all of the command's parameters have been processed. It therefore also covers a `default_map` assigned by a parameter callback, such as an eager `--config` option, and errors from individual parameters are reported first.
- It runs before the check for unexpected extra arguments, so unknown keys are reported in preference to that error.
- For a group, it runs before the group callback is invoked and before any subcommand is parsed.
- It is skipped when `resilient_parsing=True`. `ctx.strict_default_map` still holds its resolved value in that case.
- `--help` still works when there are unknown keys.

## Example

```python
import click

@click.group(context_settings={"strict_default_map": True})
@click.option("--debug/--no-debug")
def cli(debug):
    pass

@cli.command()
@click.option("--port", default=8000)
def runserver(port):
    click.echo(f"Serving on port {port}")

cli(default_map={"debug": True, "runserver": {"prot": 5000}})
```

Running `cli runserver` fails with:

```
Usage: cli runserver [OPTIONS]
Try 'cli runserver --help' for help.

Error: Unknown default_map key 'prot'.
```

## Constraints

- Existing behaviour must not change unless `strict_default_map` is enabled, and the existing test suite must keep passing.
- Do not rename or remove existing APIs, or change existing signatures other than adding the new `Context` parameter.
- Do not add new dependencies.
- Follow the conventions of the codebase: type annotations, translatable user-facing messages, docstrings for the new parameter and attribute, and a changelog entry.

# Hidden tests
```python
from __future__ import annotations

import pytest

import click

STRICT = {"strict_default_map": True}


def test_setting_resolution():
    """``None`` inherits from the parent, and a root context is not strict."""
    cmd = click.Command("cmd")
    root = click.Context(cmd)
    strict = click.Context(cmd, strict_default_map=True)

    assert root.strict_default_map is False
    assert strict.strict_default_map is True
    assert click.Context(cmd, parent=root).strict_default_map is False
    assert click.Context(cmd, parent=strict).strict_default_map is True
    child = click.Context(cmd, parent=strict, strict_default_map=False)
    assert child.strict_default_map is False
    assert click.Context(cmd, parent=child).strict_default_map is False


@pytest.mark.parametrize(
    ("default_map", "message"),
    [
        ({"nmae": "x"}, "Unknown default_map key 'nmae'."),
        (
            {"z": 1, "name": "x", "it's": 2, "a": 3},
            "Unknown default_map keys 'z', \"it's\", 'a'.",
        ),
        # Keys are parameter names, not option strings.
        ({"--name": "x"}, "Unknown default_map key '--name'."),
        ({1: "x"}, "Unknown default_map key 1."),
    ],
)
def test_unknown_keys(runner, default_map, message):
    @click.command()
    @click.option("--name")
    def cli(name):
        click.echo(f"name={name}")

    with pytest.raises(click.UsageError) as exc_info:
        cli.make_context("cli", [], default_map=default_map, strict_default_map=True)

    assert type(exc_info.value) is click.UsageError
    assert exc_info.value.message == message
    assert exc_info.value.ctx.command is cli

    result = runner.invoke(cli, default_map=default_map, strict_default_map=True)
    assert result.exit_code == 2
    assert f"Error: {message}\n" in result.output

    result = runner.invoke(cli, default_map=default_map, strict_default_map=False)
    assert result.exit_code == 0


@pytest.mark.parametrize("default_map", [None, {}])
def test_empty_map_passes(runner, default_map):
    @click.command(context_settings=STRICT)
    @click.pass_context
    def cli(ctx):
        click.echo(f"{ctx.strict_default_map} {ctx.default_map}")

    result = runner.invoke(cli, default_map=default_map)
    assert result.exit_code == 0
    assert result.output == f"True {default_map}\n"


def test_all_params_are_known(runner):
    @click.command(context_settings=STRICT)
    @click.option("--hidden", hidden=True)
    @click.option("--unexposed", expose_value=False)
    @click.option("--long-name", "renamed")
    @click.argument("arg")
    def cli(hidden, renamed, arg):
        click.echo(f"{hidden} {renamed} {arg}")

    known = {"hidden": "a", "unexposed": "b", "renamed": "c", "arg": "d"}
    result = runner.invoke(cli, default_map=known)
    assert result.exit_code == 0
    assert result.output == "a c d\n"

    result = runner.invoke(cli, default_map={**known, "long_name": "c"})
    assert "Error: Unknown default_map key 'long_name'.\n" in result.output


def test_group_looks_up_only_non_param_keys(runner):
    """Commands unknown to ``list_commands`` are found with ``get_command``."""
    lookups = []

    class LazyGroup(click.Group):
        def list_commands(self, ctx):
            return []

        def get_command(self, ctx, cmd_name):
            lookups.append(cmd_name)
            return click.Command(cmd_name) if cmd_name == "lazy" else None

    cli = LazyGroup("cli", params=[click.Option(["--debug"])], context_settings=STRICT)
    cli.make_context("cli", ["lazy"], default_map={"debug": "x", "lazy": {}})
    assert lookups == ["lazy"]

    with pytest.raises(click.UsageError) as exc_info:
        cli.make_context("cli", ["lazy"], default_map={"lazy": {}, "lzay": {}})

    assert exc_info.value.message == "Unknown default_map key 'lzay'."


def test_group_checked_before_callback_and_subcommand(runner):
    @click.group(context_settings=STRICT)
    def cli():
        click.echo("group callback")

    @cli.command()
    def sub():
        click.echo("sub callback")

    result = runner.invoke(
        cli, ["sub", "--bad-option"], default_map={"sbu": {}, "sub": {"bad": 1}}
    )
    assert result.exit_code == 2
    assert "Error: Unknown default_map key 'sbu'.\n" in result.output
    assert "callback" not in result.output
    assert "--bad-option" not in result.output


def test_subcommand_section_checked_when_invoked(runner):
    @click.group(context_settings=STRICT)
    @click.option("--debug")
    def cli(debug):
        click.echo("group callback")

    @cli.command()
    @click.option("--port")
    def bad(port):
        click.echo("bad callback")

    @cli.command()
    def good():
        click.echo("good callback")

    @cli.command(context_settings={"strict_default_map": False})
    def lenient():
        click.echo("lenient callback")

    # A parent's parameter name is not known to the subcommand.
    default_map = {"bad": {"port": 1, "debug": 2}, "lenient": {"typo": 1}}

    result = runner.invoke(cli, ["good"], default_map=default_map)
    assert result.output == "group callback\ngood callback\n"

    result = runner.invoke(cli, ["lenient"], default_map=default_map)
    assert result.output == "group callback\nlenient callback\n"

    result = runner.invoke(cli, ["bad"], default_map=default_map)
    assert result.exit_code == 2
    assert result.output.startswith("group callback\nUsage: cli bad ")
    assert "Error: Unknown default_map key 'debug'.\n" in result.output
    assert "bad callback" not in result.output


def test_param_sharing_subcommand_name(runner):
    """The group option's value is not a section with keys to check."""

    @click.group(context_settings=STRICT)
    @click.option("--deploy")
    def cli(deploy):
        click.echo(f"deploy={deploy}")

    @cli.command("deploy")
    def deploy_command():
        click.echo("deployed")

    result = runner.invoke(cli, ["deploy"], default_map={"deploy": "prod"})
    assert result.exit_code == 0
    assert result.output == "deploy=prod\ndeployed\n"


def test_map_assigned_by_eager_callback(runner):
    def load(ctx, param, value):
        ctx.default_map = {value: "loaded"}

    @click.command(context_settings=STRICT)
    @click.option("--config", is_eager=True, expose_value=False, callback=load)
    @click.option("--name")
    def cli(name):
        click.echo(name)

    result = runner.invoke(cli, ["--config", "name"])
    assert result.exit_code == 0
    assert result.output == "loaded\n"

    result = runner.invoke(cli, ["--config", "nmae"])
    assert result.exit_code == 2
    assert "Error: Unknown default_map key 'nmae'.\n" in result.output


def test_error_order(runner):
    """Parameter errors, then unknown keys, then extra arguments."""

    @click.command(context_settings={**STRICT, "default_map": {"typo": 1}})
    @click.option("--count", type=int)
    def cli(count):
        pass

    result = runner.invoke(cli, ["--count", "x", "extra"])
    assert "Invalid value for '--count'" in result.output
    assert "default_map" not in result.output

    result = runner.invoke(cli, ["--count", "1", "extra"])
    assert "Error: Unknown default_map key 'typo'.\n" in result.output
    assert "unexpected extra argument" not in result.output


def test_skipped_for_resilient_parsing_and_help(runner):
    @click.command(context_settings={**STRICT, "default_map": {"typo": 1}})
    def cli():
        pass

    ctx = cli.make_context("cli", [], resilient_parsing=True)
    assert ctx.strict_default_map is True

    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert result.output.startswith("Usage: cli [OPTIONS]")

    assert runner.invoke(cli).exit_code == 2

```

Return ONLY JSON: {"fair": true|false, "gaps": ["..."]}