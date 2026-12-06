You are auditing a coding task for fairness. Below is the task statement given to the solver, and the hidden tests used to grade it. List every behaviour a test asserts that a careful solver could NOT derive from the statement (e.g. a name, signature, default, message text, ordering, or edge case that is missing or contradicts the statement). Ignore test helper details.

# Statement
# Split each value of a `multiple` option on a separator

Users often expect `--tag a,b --tag c` to work, but an option with `multiple=True` only accepts several values when the option itself is repeated. Developers work around this with custom types or callbacks, which then behave inconsistently across the command line, environment variables and configuration defaults. Add a `value_separator` parameter to `click.Option` that splits each supplied string into several values, each of which is then converted by the option's type.

## Requirements

### API

- `Option` (in `click.core`) accepts a new keyword parameter `value_separator: str | None = None`, stored as `self.value_separator`. It also works through `@click.option(...)`.
- With `None`, behaviour is unchanged.
- The separator may be longer than one character, e.g. `"::"`.

### Splitting rules

- Split the string on the exact separator, then strip whitespace around each piece: `" a, b c "` gives `("a", "b c")`.
- Splitting happens before type conversion. With `type=int`, `1, 2` gives `(1, 2)`, and `1,x` gives the type's usual error for the piece: `'x' is not a valid integer.`
- If any piece is empty after stripping, raise `BadParameter` associated with that option (its `param` is the option), with this exact message:

  ```
  {value!r} contains an empty value.
  ```

  `value` is the whole original string, unsplit and unstripped, e.g. `'a,,b' contains an empty value.` The strings `",a"`, `"a,"`, `"a, ,b"`, `","`, `" "` and `""` are all errors too.
- During resilient parsing (`ctx.resilient_parsing`, used for shell completion), empty pieces must not raise. Drop them instead.

### Value sources

- **Command line:** each occurrence is split, and the results are flattened in command-line order. `--tag a,b --tag c` gives `("a", "b", "c")`. An empty string given explicitly is an error, as above. If the option is not given and has no default, the result is still `()`.
- **Optional value:** with `is_flag=False, flag_value="x,y"`, the `flag_value` used when the option is given without a value is never split. `--tag a,b --tag` gives `("a", "b", "x,y")`.
- **Environment variable:** for both an explicit `envvar` and one derived from `auto_envvar_prefix`, the value is split on `value_separator` instead of by the type's `split_envvar_value`, whatever the type (including `click.Path`). The same stripping and empty-piece rules apply. An empty environment variable is still treated as unset, but a whitespace-only one such as `" "` is an error.
- **`default_map`:** a string is split by the same rules, including when it is returned by a callable in the map. An empty string is an error. A list or tuple is used as is, and its items are not split, stripped or checked for emptiness. This must also hold when `Context.invoke` fills in a command's missing parameters from `default_map`.
- **`default`:** the option's own `default` is never split. `default=["a, b", ""]` gives `("a, b", "")`.

### Help output

- When no explicit `metavar` is given, append `[{sep}...]` to the automatic metavar:
  - `--tag TEXT[,...]`
  - `--tag INTEGER[::...]` for `type=int` and separator `"::"`
  - `--tag [a|b][,...]` for a `Choice` type
- An explicit `metavar` is shown unchanged.
- The output of `to_info_dict` is unchanged: it has no new key for this parameter.

### Invalid configurations

When `value_separator` is not `None`, constructing the option raises `TypeError` with these exact messages. Check them in this order, so that the first matching problem is reported:

1. The separator is an empty string: `'value_separator' must not be empty.`
2. `multiple` is not enabled: `'value_separator' requires 'multiple=True'.`
3. `nargs` is not 1, including when it is implied by a tuple type such as `type=(str, int)`: `'value_separator' requires 'nargs=1'.`
4. A prompt is configured: `'value_separator' cannot be combined with 'prompt'.`

## Example

```python
@click.command()
@click.option("--tag", multiple=True, value_separator=",", envvar="TAG")
def build(tag):
    click.echo(repr(tag))
```

```console
$ build --tag a,b --tag c
('a', 'b', 'c')
$ TAG="a b, c" build
('a b', 'c')
$ build --tag a,,b
Usage: build [OPTIONS]
Try 'build --help' for help.

Error: Invalid value for '--tag': 'a,,b' contains an empty value.
```

## Constraints

- Keep all existing behaviour and existing tests passing. Options that do not set `value_separator` must be unaffected.
- Do not rename or remove existing APIs, or change the meaning of existing parameters.
- Do not add third-party dependencies.
- Document the new parameter in the `Option` docstring and the options documentation, and add a changelog entry.

# Hidden tests
```python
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

```

Return ONLY JSON: {"fair": true|false, "gaps": ["..."]}