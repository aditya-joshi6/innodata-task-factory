Write `instruction.md` for a coding task. A capable engineer (or AI agent) will receive ONLY this document plus the repository `click` checked out at 8.5.1. They must implement the feature so that hidden tests pass. They will not see the reference patch or tests.

Requirements for the document:
- Start with a `# <title>` heading and a short motivation paragraph (the user problem).
- Then a precise "Requirements" section: every public name, parameter, signature, default, behaviour rule, edge case, and the EXACT text of every error/output message that the tests check.
- A "Constraints" section: keep existing behaviour and tests passing; do not rename existing APIs.
- Optionally 1-2 short usage examples.
- Do NOT mention the hidden tests, test file names, the reference solution, or how grading works. Do NOT include implementation code or tell them which lines to change (naming the module where the API lives is fine).
- Be complete but concise (roughly 300-700 words).

# Feature idea
{
 "title": "Declare mutually exclusive options with Option(exclusive_with=...)",
 "summary": "Many CLIs have options that must not be combined, such as `--json` and `--yaml`, or `--quiet` and `--verbose`, and authors check this manually inside the callback. Add an `exclusive_with` argument on Option that makes Click reject explicit use of conflicting parameters with a consistent usage error.",
 "rules": [
  "`Option(..., exclusive_with: str | Sequence[str] | None = None)`. A single string is treated as a one-item list. Values are parameter *names* (Python identifiers such as 'yaml'), not option flags. Stored as `Option.exclusive_with: tuple[str, ...]` (empty tuple when None).",
  "A parameter counts as 'explicitly provided' when `ctx.get_parameter_source(name)` is `ParameterSource.COMMANDLINE` or `ParameterSource.ENVIRONMENT`. Values from DEFAULT, DEFAULT_MAP and PROMPT never conflict.",
  "The check runs in `Command.parse_args` after all parameters are processed and before `ctx.args` is finalized, so the command callback is never invoked on conflict.",
  "The relation is symmetric: declaring `exclusive_with='yaml'` on `--json` alone also rejects `--yaml --json`.",
  "Options are visited in the command's parameter declaration order, and for each option its `exclusive_with` names in the given order. The first conflicting pair found is reported.",
  "The error is a `UsageError` with the message `Option '{a}' cannot be used together with '{b}'.`. Here {a} is the first entry of `opts` of the option declaring `exclusive_with`, and {b} is the first entry of `opts` of the other parameter (for an Argument, its `human_readable_name`). Example: `Error: Option '--json' cannot be used together with '--yaml'.` with exit code 2.",
  "Names that do not match any parameter of the command are silently ignored.",
  "When `ctx.resilient_parsing` is True, no exclusivity check is performed.",
  "Passing a flag explicitly counts even when its value equals the default, e.g. `--no-json` is explicit.",
  "`Option.to_info_dict()` output is unchanged."
 ],
 "public_api": [
  "Option(..., exclusive_with: str | collections.abc.Sequence[str] | None = None)",
  "Option.exclusive_with: tuple[str, ...]"
 ]
}

# Reference implementation (diff)
```diff
diff --git a/CHANGES.md b/CHANGES.md
index 9fdc700..f9f337f 100644
--- a/CHANGES.md
+++ b/CHANGES.md
@@ -1,3 +1,11 @@
+## Version 8.6.0
+
+Unreleased
+
+- {class}`Option` accepts a new `exclusive_with` argument, naming the parameters that
+  cannot be used together with it. Explicitly providing conflicting parameters, on the
+  command line or through environment variables, is a usage error.
+
 ## Version 8.5.1
 
 Released 2026-11-09
diff --git a/docs/options.md b/docs/options.md
index df78abb..9f5cc40 100644
--- a/docs/options.md
+++ b/docs/options.md
@@ -566,6 +566,30 @@ wins the parameter slot. The full arbitration policy (source precedence,
 explicit-beats-auto tie-break, last-declared fallback) is enumerated under
 [Option value resolution](#option-value-resolution).
 
+## Mutually Exclusive Options
+
+Use `exclusive_with` to reject options that must not be combined. It takes the name of
+another parameter, or a sequence of names. These are the Python names of the parameters,
+not their flags. The relation is symmetric, so declare it on only one of the options.
+
+```{eval-rst}
+.. click:example::
+
+    @click.command()
+    @click.option('--json', is_flag=True, exclusive_with='yaml')
+    @click.option('--yaml', is_flag=True)
+    def export(json, yaml):
+        click.echo(f"json={json} yaml={yaml}")
+
+.. click:run::
+
+    invoke(export, args=['--json'])
+    invoke(export, args=['--yaml', '--json'])
+```
+
+Only values given on the command line or through environment variables conflict. Values
+from defaults, `default_map`, and prompts don't.
+
 ## Option value resolution
 
 This section enumerates the rules Click applies when computing the value
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..8c1da8d 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -1371,7 +1371,9 @@ class Command:
         parser = self.make_parser(ctx)
         opts, args, param_order = parser.parse_args(args=args)
 
-        for param in iter_params_for_processing(param_order, self.get_params(ctx)):
+        params = self.get_params(ctx)
+
+        for param in iter_params_for_processing(param_order, params):
             _, args = param.handle_parse_result(ctx, opts, args)
 
         # We now have all parameters' values into `ctx.params`, but the data may contain
@@ -1384,6 +1386,9 @@ class Command:
             if value is UNSET:
                 ctx.params[name] = None
 
+        if not ctx.resilient_parsing:
+            self._check_exclusive_options(ctx, param_order, params)
+
         if args and not ctx.allow_extra_args and not ctx.resilient_parsing:
             ctx.fail(
                 ngettext(
@@ -1397,6 +1402,62 @@ class Command:
         ctx._opt_prefixes.update(parser._opt_prefixes)
         return args
 
+    def _check_exclusive_options(
+        self,
+        ctx: Context,
+        param_order: cabc.Sequence[Parameter],
+        params: cabc.Sequence[Parameter],
+    ) -> None:
+        """Fail on the first pair of explicitly provided parameters that conflict
+        according to :attr:`Option.exclusive_with`.
+
+        :param param_order: Parameters in the order the user invoked them.
+        :param params: Parameters in the order they were declared.
+        """
+
+        def is_explicit(name: str) -> bool:
+            return ctx.get_parameter_source(name) in {
+                ParameterSource.COMMANDLINE,
+                ParameterSource.ENVIRONMENT,
+            }
+
+        # Several options can share a name (feature switches). Prefer the one the user
+        # invoked, so that the error doesn't mention an option they didn't use.
+        params_by_name: dict[str, Parameter] = {}
+
+        for param in (*param_order, *params):
+            params_by_name.setdefault(param.name, param)
+
+        for param in params:
+            if not isinstance(param, Option) or not is_explicit(param.name):
+                continue
+
+            for other_name in param.exclusive_with:
+                other = params_by_name.get(other_name)
+
+                # A parameter can't conflict with itself.
+                if (
+                    other is None
+                    or other_name == param.name
+                    or not is_explicit(other_name)
+                ):
+                    continue
+
+                if isinstance(other, Option) and other.opts:
+                    other_hint = other.opts[0]
+                else:
+                    other_hint = other.human_readable_name
+
+                ctx.fail(
+                    _(
+                        "Option '{option}' cannot be used together with '{other}'."
+                    ).format(
+                        # Only secondary flags were declared if ``opts`` is empty.
+                        option=param.opts[0] if param.opts else param.name,
+                        other=other_hint,
+                    )
+                )
+
     def invoke(self, ctx: Context) -> t.Any:
         """Given a context, this invokes the attached callback (if it exists)
         in the right way.
@@ -2932,8 +2993,17 @@ class Option(Parameter):
                                context.
     :param help: the help string.
     :param hidden: hide this option from help outputs.
+    :param exclusive_with: The name, or a sequence of names, of parameters that
+        cannot be used together with this option. These are parameter names,
+        such as ``"yaml"``, not flags. Only values from the command line or
+        environment variables conflict. The relation is symmetric, so it only
+        needs to be declared on one side. Names that don't match a parameter of
+        the command are ignored.
     :param attrs: Other command arguments described in :class:`Parameter`.
 
+    .. versionchanged:: 8.6.0
+        Added the ``exclusive_with`` parameter.
+
     .. versionchanged:: 8.4.0
         Non-basic ``flag_value`` types (not ``str``, ``int``, ``float``, or
         ``bool``) are passed through unchanged instead of being stringified.
@@ -2979,6 +3049,7 @@ class Option(Parameter):
     show_default: bool | str | None
     show_choices: bool
     show_envvar: bool
+    exclusive_with: tuple[str, ...]
 
     def __init__(
         self,
@@ -2999,6 +3070,7 @@ class Option(Parameter):
         show_choices: bool = True,
         show_envvar: bool = False,
         deprecated: bool | str = False,
+        exclusive_with: str | cabc.Sequence[str] | None = None,
         **attrs: t.Any,
     ) -> None:
         super().__init__(
@@ -3054,6 +3126,13 @@ class Option(Parameter):
         self.show_choices = show_choices
         self.show_envvar = show_envvar
 
+        if exclusive_with is None:
+            self.exclusive_with = ()
+        elif isinstance(exclusive_with, str):
+            self.exclusive_with = (exclusive_with,)
+        else:
+            self.exclusive_with = tuple(exclusive_with)
+
         # Phase 5: validate. Raises on illegal kwarg combinations.
         self._validate(prompt, deprecated)
 

```

# Hidden tests (for coverage only; do not copy them)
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

Return ONLY the markdown document.