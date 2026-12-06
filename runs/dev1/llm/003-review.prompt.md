You are auditing a coding task for fairness. Below is the task statement given to the solver, and the hidden tests used to grade it. List every behaviour a test asserts that a careful solver could NOT derive from the statement (e.g. a name, signature, default, message text, ordering, or edge case that is missing or contradicts the statement). Ignore test helper details.

# Statement
# Declare mutually exclusive options with `Option(exclusive_with=...)`

Many command line tools have options that must not be combined, such as `--json` and `--yaml`, or `--quiet` and `--verbose`. Click has no built-in way to express this, so authors write the same checks by hand inside their callbacks, with inconsistent error messages. Add an `exclusive_with` argument to `Option` so that Click itself rejects conflicting parameters with a consistent usage error.

## Requirements

### Public API

`click.Option` (in `click.core`) accepts a new keyword argument, which also works through `@click.option(...)`:

```python
exclusive_with: str | collections.abc.Sequence[str] | None = None
```

- The value is stored on the instance as `Option.exclusive_with: tuple[str, ...]`.
  - `None` or an empty sequence becomes `()`.
  - A single string is one name: `"yaml"` becomes `("yaml",)`.
  - Any other sequence becomes a tuple in the same order.
- Values are parameter **names** (Python identifiers such as `"yaml"` or `"as_yaml"`), not flags such as `"--yaml"`.
- The output of `Option.to_info_dict()` is unchanged and does not include `exclusive_with`.

### When parameters conflict

- Two parameters conflict when one is an option that names the other in `exclusive_with` and both were explicitly provided.
- A parameter is explicitly provided when `ctx.get_parameter_source(name)` is `ParameterSource.COMMANDLINE` or `ParameterSource.ENVIRONMENT`. This includes environment variables resolved through `auto_envvar_prefix`.
- Values from `DEFAULT`, `DEFAULT_MAP` and `PROMPT` never conflict.
- Only the source matters, not the value. An explicit value equal to the default still counts, so `--no-json` is an explicit use of `--json/--no-json`.
- The relation is symmetric. Declaring it on one option is enough, and the order of use on the command line does not matter.
- The other parameter may be an `Argument`. An omitted optional argument, such as one with `nargs=-1`, is not explicitly provided.
- Names that match no parameter of the command are silently ignored. This includes flag strings such as `"--yaml"`.
- An option's own name in its `exclusive_with` is also ignored.
- Ignored names do not stop the remaining names from being checked.

### When the check runs

- The check runs in `Command.parse_args`, after all parameters have been processed and before the error for unexpected extra arguments is raised. The command callback is never invoked on conflict.
- It applies equally to groups. A conflict between a group's own options is reported before the group callback or any subcommand runs.
- When `ctx.resilient_parsing` is true, the check is skipped and parsing completes normally.

### Error

On conflict, raise a plain `click.UsageError` (not a subclass) with the current context attached and exactly this message:

```text
Option '{a}' cannot be used together with '{b}'.
```

- `{a}` is the first entry of `opts` of the option that **declares** `exclusive_with`, regardless of the order of use.
- `{b}` is the first entry of `opts` of the other parameter if it is an option. If it is an `Argument`, `{b}` is its `human_readable_name`, for example `FILES`, or its `metavar` if one is set.
- "First entry" follows declaration order, not the flag the user typed. An option declared as `"-j", "--json", "as_json"` is reported as `-j`, even when invoked as `--json`.
- If an option's `opts` is empty, use its name instead.

Only the first conflicting pair is reported. Visit options in the command's parameter declaration order, and for each option visit its `exclusive_with` names in the given order.

Several options can share one parameter name, such as `--json` and `--yaml` both storing to `format` through `flag_value`. If `exclusive_with` refers to such a name, `{b}` must be the option the user actually invoked on the command line. If none was invoked there, use the first one declared.

## Example

```python
@click.command()
@click.option("--json", is_flag=True, exclusive_with="yaml")
@click.option("--yaml", is_flag=True)
def export(json, yaml):
    click.echo(f"json={json} yaml={yaml}")
```

Running `export --yaml --json` exits with code 2, and the output ends with:

```text
Error: Option '--json' cannot be used together with '--yaml'.
```

Running `export --json` or `export --yaml` alone works as before.

## Constraints

- Commands that do not use `exclusive_with` must behave exactly as before, and the existing test suite must keep passing.
- Do not rename or remove existing APIs, or change their signatures other than by adding this argument.
- Do not add dependencies.
- Follow the project's conventions: type annotations, translatable user-facing messages, docstrings, and a changelog entry.

# Hidden tests
```python
from __future__ import annotations

import pytest

import click
from click.core import ParameterSource

JSON_YAML_ERROR = "Option '--json' cannot be used together with '--yaml'."


def make_cli(*params, **attrs):
    """Build a command whose callback reports that it was invoked."""
    return click.Command(
        "cli", params=list(params), callback=lambda **kw: click.echo("invoked"), **attrs
    )


def json_yaml_cli(json_attrs=None, yaml_attrs=None, **attrs):
    return make_cli(
        click.Option(
            ["--json"],
            **{"is_flag": True, "exclusive_with": "yaml"} | (json_attrs or {}),
        ),
        click.Option(["--yaml"], **{"is_flag": True} | (yaml_attrs or {})),
        **attrs,
    )


def assert_conflict(result, message):
    assert result.exit_code == 2
    assert result.output.splitlines()[-1] == f"Error: {message}"
    assert "invoked" not in result.output


def assert_invoked(result):
    assert result.exit_code == 0, result.output
    assert result.output.splitlines()[-1] == "invoked"


@pytest.mark.parametrize(
    ("value", "expect"),
    [
        (None, ()),
        ("yaml", ("yaml",)),
        (["yaml", "toml"], ("yaml", "toml")),
        (("yaml",), ("yaml",)),
        ([], ()),
    ],
)
def test_attribute_is_normalized(value, expect):
    assert click.Option(["--json"], exclusive_with=value).exclusive_with == expect


def test_info_dict_unchanged():
    option = click.Option(["--json"], is_flag=True, exclusive_with="yaml")
    assert option.exclusive_with == ("yaml",)
    plain = click.Option(["--json"], is_flag=True)
    assert option.to_info_dict() == plain.to_info_dict()


@pytest.mark.parametrize("args", [["--json", "--yaml"], ["--yaml", "--json"]])
def test_conflict_is_symmetric(runner, args):
    """The declaring option comes first in the message, whatever the usage order."""
    cli = json_yaml_cli()
    assert_conflict(runner.invoke(cli, args), JSON_YAML_ERROR)

    for arg in args:
        assert_invoked(runner.invoke(cli, [arg]))

    with pytest.raises(click.UsageError) as exc_info:
        cli.make_context("cli", list(args))

    assert type(exc_info.value) is click.UsageError
    assert exc_info.value.message == JSON_YAML_ERROR
    assert exc_info.value.ctx.command is cli


def test_environment_is_explicit(runner):
    cli = json_yaml_cli(yaml_attrs={"envvar": "USE_YAML"})
    env = {"USE_YAML": "1"}
    assert_conflict(runner.invoke(cli, ["--json"], env=env), JSON_YAML_ERROR)
    assert_invoked(runner.invoke(cli, [], env=env))

    # Both sides from the environment, through the automatic prefix.
    result = runner.invoke(
        json_yaml_cli(),
        env={"APP_JSON": "1", "APP_YAML": "1"},
        auto_envvar_prefix="APP",
    )
    assert_conflict(result, JSON_YAML_ERROR)


@pytest.mark.parametrize(
    ("yaml_attrs", "invoke_attrs", "source"),
    [
        ({"default": True}, {}, ParameterSource.DEFAULT),
        ({}, {"default_map": {"yaml": True}}, ParameterSource.DEFAULT_MAP),
        (
            {"is_flag": False, "prompt": True},
            {"input": "value\n"},
            ParameterSource.PROMPT,
        ),
    ],
)
def test_implicit_sources_do_not_conflict(runner, yaml_attrs, invoke_attrs, source):
    cli = json_yaml_cli(yaml_attrs=yaml_attrs)
    sources = []

    @click.pass_context
    def callback(ctx, **kwargs):
        sources.append(ctx.get_parameter_source("yaml"))
        click.echo("invoked")

    cli.callback = callback
    assert_invoked(runner.invoke(cli, ["--json"], **invoke_attrs))
    assert sources == [source]


def test_explicit_value_equal_to_default_conflicts(runner):
    cli = make_cli(
        click.Option(["--json/--no-json"], default=False, exclusive_with="yaml"),
        click.Option(["--yaml"], default="x"),
    )
    assert_conflict(runner.invoke(cli, ["--no-json", "--yaml", "x"]), JSON_YAML_ERROR)


def test_first_pair_in_declaration_order(runner):
    cli = make_cli(
        click.Option(["--a"], is_flag=True),
        click.Option(["--b"], is_flag=True, exclusive_with=["d", "a"]),
        click.Option(["--c"], is_flag=True, exclusive_with=["a"]),
        click.Option(["--d"], is_flag=True),
    )

    for args, pair in (
        (["--d", "--c", "--b", "--a"], ("--b", "--d")),
        (["--c", "--a", "--b"], ("--b", "--a")),
        (["--a", "--c", "--d"], ("--c", "--a")),
    ):
        message = "Option '{}' cannot be used together with '{}'.".format(*pair)
        assert_conflict(runner.invoke(cli, args), message)


def test_names_not_flags_and_first_opt_in_message(runner):
    cli = make_cli(
        click.Option(
            ["-j", "--json", "as_json"], is_flag=True, exclusive_with="as_yaml"
        ),
        click.Option(["--yaml", "-y", "as_yaml"], is_flag=True),
    )
    assert_conflict(
        runner.invoke(cli, ["--json", "-y"]),
        "Option '-j' cannot be used together with '--yaml'.",
    )


@pytest.mark.parametrize(
    ("attrs", "hint"),
    [({}, "FILES"), ({"metavar": "PATHS"}, "PATHS")],
)
def test_conflict_with_argument(runner, attrs, hint):
    cli = make_cli(
        click.Option(["--all"], is_flag=True, exclusive_with="files"),
        click.Argument(["files"], nargs=-1, **attrs),
    )
    assert_conflict(
        runner.invoke(cli, ["--all", "a.txt"]),
        f"Option '--all' cannot be used together with '{hint}'.",
    )
    # An omitted variadic argument is not explicit.
    assert_invoked(runner.invoke(cli, ["--all"]))


def test_unknown_and_own_names_are_ignored(runner):
    names = ["missing", "--yaml", "json"]
    cli = json_yaml_cli(json_attrs={"exclusive_with": names})
    assert_invoked(runner.invoke(cli, ["--json", "--yaml"]))

    # Ignored names don't stop later ones from being checked.
    cli = json_yaml_cli(json_attrs={"exclusive_with": [*names, "yaml"]})
    assert_conflict(runner.invoke(cli, ["--json", "--yaml"]), JSON_YAML_ERROR)


def test_resilient_parsing_skips_check():
    cli = json_yaml_cli()
    ctx = cli.make_context("cli", ["--json", "--yaml"], resilient_parsing=True)
    assert ctx.params == {"json": True, "yaml": True}


def test_group_options(runner):
    """The check applies to groups, and runs before any callback."""
    cli = click.Group(
        "cli",
        params=json_yaml_cli().params,
        callback=lambda **kw: click.echo("invoked"),
        commands=[click.Command("sub", callback=lambda: click.echo("invoked"))],
    )
    assert_conflict(runner.invoke(cli, ["--json", "--yaml", "sub"]), JSON_YAML_ERROR)
    assert_invoked(runner.invoke(cli, ["--json", "sub"]))


def test_shared_name_reports_invoked_option(runner):
    cli = make_cli(
        click.Option(["--raw"], is_flag=True, exclusive_with="format"),
        click.Option(["--json", "format"], flag_value="json"),
        click.Option(["--yaml", "format"], flag_value="yaml"),
    )
    assert_conflict(
        runner.invoke(cli, ["--raw", "--yaml"]),
        "Option '--raw' cannot be used together with '--yaml'.",
    )

```

Return ONLY JSON: {"fair": true|false, "gaps": ["..."]}