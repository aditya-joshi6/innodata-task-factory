from __future__ import annotations

import pytest

import click
from click.core import ParameterSource


def make_context(default_map=None, normalize=True, **kwargs):
    return click.Context(
        click.Command("cmd"),
        default_map=default_map,
        normalize_default_map_keys=normalize,
        **kwargs,
    )


@pytest.mark.parametrize(
    ("parent_value", "value", "expect"),
    [
        (None, None, False),
        (None, True, True),
        (True, None, True),
        (True, False, False),
        (False, True, True),
    ],
)
def test_setting_resolution(parent_value, value, expect):
    parent = make_context(normalize=parent_value)
    child = make_context(normalize=value, parent=parent, info_name="child")
    assert parent.normalize_default_map_keys is bool(parent_value)
    assert child.normalize_default_map_keys is expect


def test_lookup_default_dashed_key():
    default_map = {"dry-run": 1, "a-b-c": 2}
    ctx = make_context(default_map)
    assert ctx.lookup_default("dry_run") == 1
    assert ctx.lookup_default("a_b_c") == 2
    assert ctx.lookup_default("missing_name") is None
    assert make_context().lookup_default("dry_run") is None
    assert make_context(default_map, False).lookup_default("dry_run") is None
    assert default_map == {"dry-run": 1, "a-b-c": 2}


@pytest.mark.parametrize("exact", ["exact", None, False, 0, ""])
def test_lookup_default_exact_key_wins(exact):
    """Presence of the exact key matters, not whether its value is truthy."""
    ctx = make_context({"dry-run": "dashed", "dry_run": exact})
    assert ctx.lookup_default("dry_run") is exact


def test_lookup_default_only_replaces_underscores():
    """Parameter lookup does not try the dash to underscore direction, nor a
    partially replaced name."""
    ctx = make_context({"dry_run": 1, "a-b_c": 2})
    assert ctx.lookup_default("dry_run") == 1
    assert ctx.lookup_default("dry-run") is None
    assert ctx.lookup_default("a_b_c") is None


def test_lookup_default_callable():
    calls = []

    def default():
        calls.append(1)
        return "called"

    ctx = make_context({"my-name": default})
    assert ctx.lookup_default("my_name", call=False) is default
    assert calls == []
    assert ctx.lookup_default("my_name") == "called"
    assert calls == [1]


@pytest.mark.parametrize(
    ("info_name", "keys", "expect"),
    [
        ("a-b_c", ["a-b-c", "a_b_c", "a-b_c"], "a-b_c"),
        ("a-b_c", ["a-b-c", "a_b_c"], "a_b_c"),
        ("a-b_c", ["a-b-c"], "a-b-c"),
        ("run-tests", ["run_tests"], "run_tests"),
        ("run_tests", ["run-tests"], "run-tests"),
    ],
)
def test_child_default_map_key_order(info_name, keys, expect):
    parent = make_context({key: {"found": key} for key in keys})
    child = click.Context(click.Command("cmd"), parent=parent, info_name=info_name)
    assert child.default_map is parent.default_map[expect]


@pytest.mark.parametrize("exact", [{}, None])
def test_child_default_map_first_present_key(exact):
    """An empty exact entry still stops the search."""
    parent = make_context({"run-tests": exact, "run_tests": {"x": 1}})
    child = click.Context(click.Command("cmd"), parent=parent, info_name="run-tests")
    assert child.default_map is exact


@pytest.mark.parametrize("value", [True, False])
def test_child_default_map_uses_child_setting(value):
    parent = make_context({"run_tests": {"x": 1}}, normalize=not value)
    child = make_context(normalize=value, parent=parent, info_name="run-tests")
    assert child.default_map == ({"x": 1} if value else None)


def test_child_explicit_default_map_is_kept():
    parent = make_context({"run_tests": {"my-name": "parent"}})
    child = click.Context(
        click.Command("cmd"),
        parent=parent,
        info_name="run-tests",
        default_map={"my-name": "child"},
    )
    assert child.lookup_default("my_name") == "child"


@pytest.mark.parametrize("value", ["config", None, lambda: "config"])
def test_context_settings_and_parameter_source(runner, value):
    """The setting is inherited by subcommands, and the value overrides the
    parameter's default even if it is ``None``."""

    @click.group(context_settings={"normalize_default_map_keys": True})
    def cli():
        pass

    @cli.command("run-tests")
    @click.option("--my-name", default="default")
    @click.pass_context
    def run_tests(ctx, my_name):
        assert ctx.get_parameter_source("my_name") is ParameterSource.DEFAULT_MAP
        return my_name

    result = runner.invoke(
        cli,
        ["run-tests"],
        default_map={"run_tests": {"my-name": value}},
        standalone_mode=False,
    )
    assert result.exception is None
    assert result.return_value == (None if value is None else "config")


@pytest.mark.parametrize(
    ("args", "env", "expect"),
    [
        (["--my-name", "cli"], {"APP_MY_NAME": "env"}, "cli COMMANDLINE"),
        ([], {"APP_MY_NAME": "env"}, "env ENVIRONMENT"),
        ([], {"APP_MY-NAME": "env"}, "config DEFAULT_MAP"),
    ],
)
def test_precedence_and_envvar_unaffected(runner, args, env, expect):
    @click.command(
        context_settings={
            "normalize_default_map_keys": True,
            "auto_envvar_prefix": "APP",
            "default_map": {"my-name": "config"},
        }
    )
    @click.option("--my-name")
    @click.pass_context
    def cli(ctx, my_name):
        click.echo(f"{my_name} {ctx.get_parameter_source('my_name').name}")

    result = runner.invoke(cli, args, env=env)
    assert result.output == f"{expect}\n"


def test_help_and_invalid_value(runner):
    """Help output and error messages treat the value like any other default."""

    @click.command(
        context_settings={"normalize_default_map_keys": True, "show_default": True}
    )
    @click.option("--max-count", type=int, default=1)
    def cli(max_count):
        pass

    result = runner.invoke(cli, ["--help"], default_map={"max-count": 5})
    assert "[default: 5]" in result.output

    result = runner.invoke(cli, default_map={"max-count": "x"})
    assert result.exit_code == 2
    assert result.output.endswith(
        "Error: Invalid value for '--max-count': 'x' is not a valid integer.\n"
    )
