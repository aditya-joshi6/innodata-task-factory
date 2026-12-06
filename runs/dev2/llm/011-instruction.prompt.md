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
 "title": "Reject unknown keys in `default_map`",
 "summary": "When `default_map` is loaded from a configuration file, a misspelled key is silently ignored and the user never learns that the setting had no effect. A `strict_default_map` context setting turns unknown keys into a usage error.",
 "rules": [
  "`Context` gains `strict_default_map: bool | None = None`, which can be set through `context_settings`. None inherits the parent context's value, or False for a root context. The resolved boolean is available as `ctx.strict_default_map`.",
  "With False, behaviour is unchanged.",
  "With True, each command checks the top-level keys of its own `ctx.default_map` while parsing.",
  "A key is known if it equals the name of any parameter returned by `get_params(ctx)`, including hidden parameters and those with `expose_value=False`.",
  "For a `Group`, a key is also known if `get_command(ctx, key)` returns a command. This lookup is made only for keys that are not parameter names.",
  "The contents of a subcommand's section are checked only when that subcommand is invoked, against that subcommand's own parameters.",
  "One unknown key raises UsageError with `Unknown default_map key {key!r}.` Several raise a single UsageError with `Unknown default_map keys {keys}.`, where `keys` is the repr of each unknown key, joined by `, ` in mapping order.",
  "The check runs after all parameters are processed, so it also covers a `default_map` assigned by an eager option callback such as `--config`, and errors from individual parameters are reported first. It runs before the check for unexpected extra arguments.",
  "For a group, the check runs before the group callback and before any subcommand is parsed.",
  "A `default_map` that is None or empty always passes.",
  "The check is skipped with `resilient_parsing=True`, and `--help` works even with unknown keys.",
  "A child can opt out of an inherited True with `context_settings={\"strict_default_map\": False}`."
 ],
 "public_api": [
  "Context(..., strict_default_map: bool | None = None)",
  "Context.strict_default_map: bool"
 ]
}

# Reference implementation (diff)
```diff
diff --git a/CHANGES.md b/CHANGES.md
index 9fdc700..6ca0bd3 100644
--- a/CHANGES.md
+++ b/CHANGES.md
@@ -1,3 +1,10 @@
+## Version 8.6.0
+
+Unreleased
+
+- Add the `strict_default_map` context setting, which reports unknown keys in
+  {attr}`Context.default_map` as a usage error instead of ignoring them.
+
 ## Version 8.5.1
 
 Released 2026-11-09
diff --git a/docs/commands.md b/docs/commands.md
index ba064f5..e22e265 100644
--- a/docs/commands.md
+++ b/docs/commands.md
@@ -380,6 +380,35 @@ default_map = {
 }
 ```
 
+### Rejecting unknown keys
+
+```{versionadded} 8.6.0
+```
+
+By default, a key in `default_map` that doesn't match anything is ignored, so a
+typo in a configuration file goes unnoticed. Set `strict_default_map` in the
+context settings to report unknown keys as a usage error:
+
+```{eval-rst}
+.. click:example::
+
+    import click
+
+    @click.command(context_settings={"strict_default_map": True})
+    @click.option('--port', default=8000)
+    def runserver(port):
+        click.echo(f"Serving on http://127.0.0.1:{port}/")
+
+.. click:run::
+
+    invoke(runserver, default_map={'prot': 5000})
+```
+
+Keys must be parameter names, or for a group, also names of subcommands. The
+section of a subcommand is only checked when that subcommand is invoked.
+Subcommands inherit the setting, and can opt out with
+`context_settings={"strict_default_map": False}`.
+
 ## Context Defaults
 
 ```{versionadded} 2.0
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..df0720f 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -280,6 +280,14 @@ class Context:
         value is not set, it defaults to the value from the parent
         context. ``Command.show_default`` overrides this default for the
         specific command.
+    :param strict_default_map: if this is set to ``True``, a key in
+        ``default_map`` that matches neither a parameter nor a subcommand
+        of the command is a usage error. If this value is not set, it
+        defaults to the value from the parent context, or ``False`` for a
+        root context.
+
+    .. versionchanged:: 8.6.0
+        Added the ``strict_default_map`` parameter.
 
     .. versionchanged:: 8.2
         The ``protected_args`` attribute is deprecated and will be removed in
@@ -336,6 +344,7 @@ class Context:
     auto_envvar_prefix: str | None
     color: bool | None
     show_default: bool | None
+    strict_default_map: bool
     _close_callbacks: list[t.Callable[[], t.Any]]
     _depth: int
     _parameter_source: dict[str, ParameterSource]
@@ -360,6 +369,7 @@ class Context:
         token_normalize_func: t.Callable[[str], str] | None = None,
         color: bool | None = None,
         show_default: bool | None = None,
+        strict_default_map: bool | None = None,
     ) -> None:
         #: the parent context or `None` if none exists.
         self.parent = parent
@@ -507,6 +517,17 @@ class Context:
         #: Show option default values when formatting help text.
         self.show_default = show_default
 
+        if strict_default_map is None:
+            strict_default_map = (
+                parent.strict_default_map if parent is not None else False
+            )
+
+        #: Indicates if unknown keys in :attr:`default_map` are reported as
+        #: a usage error instead of being ignored.
+        #:
+        #: .. versionadded:: 8.6.0
+        self.strict_default_map = strict_default_map
+
         self._close_callbacks = []
         self._depth = 0
         self._parameter_source = {}
@@ -1364,14 +1385,29 @@ class Command:
             self.parse_args(ctx, args)
         return ctx
 
+    def _get_unknown_default_map_keys(
+        self, ctx: Context, params: cabc.Iterable[Parameter]
+    ) -> list[str]:
+        """Return the top-level keys of :attr:`Context.default_map` that this
+        command does not recognize, in mapping order.
+        """
+        # The section looked up from the parent's map is not a mapping when its
+        # key holds the value of a parent parameter named like this command.
+        if not isinstance(ctx.default_map, cabc.Mapping):
+            return []
+
+        names = {param.name for param in params}
+        return [key for key in ctx.default_map if key not in names]
+
     def parse_args(self, ctx: Context, args: list[str]) -> list[str]:
         if not args and self.no_args_is_help and not ctx.resilient_parsing:
             raise NoArgsIsHelpError(ctx)
 
         parser = self.make_parser(ctx)
         opts, args, param_order = parser.parse_args(args=args)
+        params = self.get_params(ctx)
 
-        for param in iter_params_for_processing(param_order, self.get_params(ctx)):
+        for param in iter_params_for_processing(param_order, params):
             _, args = param.handle_parse_result(ctx, opts, args)
 
         # We now have all parameters' values into `ctx.params`, but the data may contain
@@ -1384,6 +1420,20 @@ class Command:
             if value is UNSET:
                 ctx.params[name] = None
 
+        # Wait until all parameters are processed, as a callback may have assigned
+        # `ctx.default_map`.
+        if ctx.strict_default_map and not ctx.resilient_parsing:
+            unknown_keys = self._get_unknown_default_map_keys(ctx, params)
+
+            if unknown_keys:
+                ctx.fail(
+                    ngettext(
+                        "Unknown default_map key {keys}.",
+                        "Unknown default_map keys {keys}.",
+                        len(unknown_keys),
+                    ).format(keys=", ".join(map(repr, unknown_keys)))
+                )
+
         if args and not ctx.allow_extra_args and not ctx.resilient_parsing:
             ctx.fail(
                 ngettext(
@@ -2003,6 +2053,15 @@ class Group(Command):
                 with formatter.section(_("Commands")):
                     formatter.write_dl(rows)
 
+    def _get_unknown_default_map_keys(
+        self, ctx: Context, params: cabc.Iterable[Parameter]
+    ) -> list[str]:
+        return [
+            key
+            for key in super()._get_unknown_default_map_keys(ctx, params)
+            if self.get_command(ctx, key) is None
+        ]
+
     def parse_args(self, ctx: Context, args: list[str]) -> list[str]:
         if not args and self.no_args_is_help and not ctx.resilient_parsing:
             raise NoArgsIsHelpError(ctx)

```

# Hidden tests (for coverage only; do not copy them)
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

Return ONLY the markdown document.