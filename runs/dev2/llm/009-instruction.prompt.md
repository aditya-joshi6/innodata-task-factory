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
 "title": "Run a default subcommand when none is named",
 "summary": "Tools often want `tool file.txt` to mean `tool run file.txt`, which currently requires a third-party extension or an override of `resolve_command`. A `default_command` parameter on `Group` names the subcommand to use when the user does not name one.",
 "rules": [
  "`Group` gains `default_command: str | None = None`, stored as `self.default_command`. With None, behaviour is unchanged.",
  "If no arguments remain after the group's own options are parsed, the default command is invoked with no arguments. Both `cli` and `cli --verbose` do this, where `--verbose` is a flag of the group.",
  "If the first remaining token is not a known subcommand, the default command is invoked with all remaining tokens, including the first: `cli file.txt --upper` behaves like `cli run file.txt --upper`.",
  "If the first remaining token is a known subcommand, after the usual `token_normalize_func` handling, that subcommand is invoked as usual.",
  "Options before the first positional token still belong to the group. An option the group does not know gives the usual no such option error and is not forwarded. After `--`, remaining tokens follow the rules above, so `cli -- file.txt` invokes the default command with `file.txt`.",
  "The group callback runs before the default command as for any subcommand, and `ctx.invoked_subcommand` is the default command's name.",
  "The default command's context uses its name as `info_name`, so its usage line is `Usage: cli run ...`.",
  "When `no_args_is_help` is not given, it is False if `default_command` is set. With an explicit `no_args_is_help=True`, running the group with no arguments at all shows the group help instead of the default command.",
  "When `subcommand_metavar` is not given and `default_command` is set, the usage line shows `[COMMAND] [ARGS]...`. An explicit `subcommand_metavar` is used unchanged.",
  "`cli --help` shows the group help.",
  "The default command is looked up with `get_command` at invocation, so it may be registered after the group is created. If it is needed but does not exist, RuntimeError is raised with `Default command {name!r} is not registered.`",
  "The constructor raises ValueError with `'default_command' cannot be combined with 'chain=True'.` or `'default_command' cannot be combined with 'invoke_without_command=True'.`",
  "`to_info_dict` output is unchanged."
 ],
 "public_api": [
  "Group(..., default_command: str | None = None)"
 ]
}

# Reference implementation (diff)
```diff
diff --git a/CHANGES.md b/CHANGES.md
index 9fdc700..4eab893 100644
--- a/CHANGES.md
+++ b/CHANGES.md
@@ -1,3 +1,10 @@
+## Version 8.6.0
+
+Unreleased
+
+- {class}`Group` accepts a new `default_command` argument, the name of the subcommand
+  to invoke when the user does not name one.
+
 ## Version 8.5.1
 
 Released 2026-11-09
diff --git a/docs/commands-and-groups.md b/docs/commands-and-groups.md
index 1ce9360..df134e9 100644
--- a/docs/commands-and-groups.md
+++ b/docs/commands-and-groups.md
@@ -159,6 +159,43 @@ nested under it.
     invoke(cli, prog_name='tool', args=['sync'])
 ```
 
+### Default Command
+
+To run a subcommand when the user does not name one, pass its name as
+`default_command`. It is invoked when no arguments are left after the group's own
+options, or when the first one left is not a known subcommand.
+
+```{eval-rst}
+.. click:example::
+
+    @click.group(default_command='run')
+    def cli():
+        pass
+
+    @cli.command()
+    @click.argument('filename', default='main.txt')
+    @click.option('--upper', is_flag=True)
+    def run(filename, upper):
+        click.echo(f"Running {filename.upper() if upper else filename}")
+
+    @cli.command()
+    def status():
+        click.echo('Ready')
+
+.. click:run::
+
+    invoke(cli, prog_name='tool', args=[])
+    invoke(cli, prog_name='tool', args=['file.txt', '--upper'])
+    invoke(cli, prog_name='tool', args=['status'])
+```
+
+Options before the first positional argument belong to the group, so
+`tool --upper file.txt` is an error here. An argument that matches the name of a
+subcommand invokes that subcommand. Use `tool run status` to pass `status` to `run`.
+
+`default_command` cannot be combined with `chain=True` or
+`invoke_without_command=True`.
+
 ### Group Separation
 
 Command {ref}`parameters` attached to a command belong only to that command.
diff --git a/docs/documentation.md b/docs/documentation.md
index a4eab99..491dc3e 100644
--- a/docs/documentation.md
+++ b/docs/documentation.md
@@ -319,7 +319,7 @@ The default placeholder variable ([meta variable](https://en.wikipedia.org/wiki/
 ```{admonition} Optional elements are bracketed
 :class: note
 
-   The usage line follows a consistent convention: an element is optional when it is enclosed in square brackets and required when it appears outside them. A required argument appears as `FOO` and an optional one as `[FOO]`, with a variadic argument adding a trailing `...` (so `[FOO]...`). A single pair of brackets can group several tokens, so a chained group renders an extra command and its arguments as one optional, repeatable unit: `[COMMAND2 [ARGS]...]...`. A {class}`Group` that can run without naming a subcommand (`invoke_without_command=True`) also brackets the leading command, showing `[COMMAND]` instead of `COMMAND`. The `[OPTIONS]` placeholder is always bracketed, since adding options is itself optional.
+   The usage line follows a consistent convention: an element is optional when it is enclosed in square brackets and required when it appears outside them. A required argument appears as `FOO` and an optional one as `[FOO]`, with a variadic argument adding a trailing `...` (so `[FOO]...`). A single pair of brackets can group several tokens, so a chained group renders an extra command and its arguments as one optional, repeatable unit: `[COMMAND2 [ARGS]...]...`. A {class}`Group` that can run without naming a subcommand (`invoke_without_command=True` or `default_command`) also brackets the leading command, showing `[COMMAND]` instead of `COMMAND`. The `[OPTIONS]` placeholder is always bracketed, since adding options is itself optional.
 
    This mirrors the conventional utility-argument syntax for optional arguments and operands ([POSIX §12.1](https://pubs.opengroup.org/onlinepubs/9699919799/basedefs/V1_chap12.html), [`man-pages(7)`](https://man7.org/linux/man-pages/man7/man-pages.7.html)), where a bracketed expression followed by `...` denotes zero or more occurrences. A subcommand name is a positional operand, so Click brackets it under the same rule.
 ```
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..588cae7 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -1677,9 +1677,11 @@ class Group(Command):
     :param invoke_without_command: Invoke the group's callback even if a
         subcommand is not given.
     :param no_args_is_help: If no arguments are given, show the group's help and
-        exit. Defaults to the opposite of ``invoke_without_command``.
+        exit. Defaults to the opposite of ``invoke_without_command``, or to
+        ``False`` if ``default_command`` is set.
     :param subcommand_metavar: How to represent the subcommand argument in help.
-        The default will represent whether ``chain`` is set or not.
+        The default will represent whether ``chain`` is set or not, and whether
+        naming a subcommand is optional.
     :param chain: Allow passing more than one subcommand argument. After parsing
         a command's arguments, if any arguments remain another command will be
         matched, and so on.
@@ -1689,8 +1691,17 @@ class Group(Command):
         all the commands. If ``invoke_without_command`` is enabled, the value
         will be the value returned by the group's callback, or an empty list if
         ``chain`` is enabled.
+    :param default_command: The name of the subcommand to invoke when the first
+        argument left after parsing the group's own parameters is not a known
+        subcommand, or when no arguments are left. All the remaining arguments
+        are passed to it. It is looked up when it is needed, so it can be
+        registered after the group is created. Cannot be combined with ``chain``
+        or ``invoke_without_command``.
     :param kwargs: Other arguments passed to :class:`Command`.
 
+    .. versionchanged:: 8.6.0
+        Added the ``default_command`` parameter.
+
     .. versionchanged:: 8.0
         The ``commands`` argument can be a list of command objects.
 
@@ -1725,6 +1736,7 @@ class Group(Command):
     invoke_without_command: bool
     subcommand_metavar: str
     chain: bool
+    default_command: str | None
     _result_callback: t.Callable[..., t.Any] | None
 
     def __init__(
@@ -1738,10 +1750,23 @@ class Group(Command):
         subcommand_metavar: str | None = None,
         chain: bool = False,
         result_callback: t.Callable[..., t.Any] | None = None,
+        default_command: str | None = None,
         **kwargs: t.Any,
     ) -> None:
         super().__init__(name, **kwargs)
 
+        if default_command is not None:
+            if chain:
+                raise ValueError(
+                    "'default_command' cannot be combined with 'chain=True'."
+                )
+
+            if invoke_without_command:
+                raise ValueError(
+                    "'default_command' cannot be combined with"
+                    " 'invoke_without_command=True'."
+                )
+
         if commands is None:
             commands = {}
         elif isinstance(commands, abc.Sequence):
@@ -1751,20 +1776,22 @@ class Group(Command):
         self.commands = commands
 
         if no_args_is_help is None:
-            no_args_is_help = not invoke_without_command
+            no_args_is_help = not invoke_without_command and default_command is None
 
         self.no_args_is_help = no_args_is_help
         self.invoke_without_command = invoke_without_command
+        #: The name of the subcommand to invoke when none is named.
+        self.default_command = default_command
 
         if subcommand_metavar is None:
-            # When the group can run without a subcommand, the leading command
+            # When the group can run without naming a subcommand, the leading command
             # token is optional, so wrap it in brackets to reflect that.
             if chain:
                 if invoke_without_command:
                     subcommand_metavar = "[COMMAND1] [ARGS]... [COMMAND2 [ARGS]...]..."
                 else:
                     subcommand_metavar = "COMMAND1 [ARGS]... [COMMAND2 [ARGS]...]..."
-            elif invoke_without_command:
+            elif invoke_without_command or default_command is not None:
                 subcommand_metavar = "[COMMAND] [ARGS]..."
             else:
                 subcommand_metavar = "COMMAND [ARGS]..."
@@ -2031,7 +2058,8 @@ class Group(Command):
                 with ctx:
                     rv = super().invoke(ctx)
                     return _process_result([] if self.chain else rv)
-            ctx.fail(_("Missing command."))
+            if self.default_command is None:
+                ctx.fail(_("Missing command."))
 
         # Fetch args back out
         args = [*ctx._protected_args, *ctx.args]
@@ -2045,7 +2073,11 @@ class Group(Command):
             # Make sure the context is entered so we do not clean up
             # resources until the result processor has worked.
             with ctx:
-                cmd_name, cmd, args = self.resolve_command(ctx, args)
+                if args:
+                    cmd_name, cmd, args = self.resolve_command(ctx, args)
+                else:
+                    cmd_name, cmd = self._resolve_default_command(ctx)
+
                 assert cmd is not None
                 ctx.invoked_subcommand = cmd_name
                 super().invoke(ctx)
@@ -2085,6 +2117,25 @@ class Group(Command):
                     rv.append(sub_ctx.command.invoke(sub_ctx))
             return _process_result(rv)
 
+    def _resolve_default_command(
+        self, ctx: Context
+    ) -> tuple[str | None, Command | None]:
+        """Look up :attr:`default_command`, which must be set. During resilient
+        parsing, a command that is not registered is returned as ``None``.
+        """
+        assert self.default_command is not None
+        cmd = self.get_command(ctx, self.default_command)
+
+        if cmd is None:
+            if ctx.resilient_parsing:
+                return None, None
+
+            raise RuntimeError(
+                f"Default command {self.default_command!r} is not registered."
+            )
+
+        return self.default_command, cmd
+
     def resolve_command(
         self, ctx: Context, args: list[str]
     ) -> tuple[str | None, Command | None, list[str]]:
@@ -2099,6 +2150,12 @@ class Group(Command):
             cmd_name = ctx.token_normalize_func(cmd_name)
             cmd = self.get_command(ctx, cmd_name)
 
+        # The token doesn't name a command, so it is the first argument of
+        # the default command.
+        if cmd is None and self.default_command is not None:
+            default_name, cmd = self._resolve_default_command(ctx)
+            return default_name, cmd, args
+
         # If we don't find the command we want to show an error message
         # to the user that it was not provided.  However, there is
         # something else we should do: if the first argument looks like

```

# Hidden tests (for coverage only; do not copy them)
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

Return ONLY the markdown document.