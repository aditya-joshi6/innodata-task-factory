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
 "title": "Split each value of a `multiple` option on a separator",
 "summary": "Users often expect `--tag a,b --tag c` to work, but `multiple=True` only supports repeating the option. A `value_separator` parameter on `Option` splits each occurrence into several values, and each value is then converted by the option's type.",
 "rules": [
  "`Option` gains `value_separator: str | None = None`, stored as `self.value_separator`. With None, behaviour is unchanged.",
  "With `multiple=True, value_separator=\",\"`, the arguments `--tag a,b --tag c` produce `(\"a\", \"b\", \"c\")`, preserving command-line order.",
  "Splitting happens before type conversion, so with `type=int`, `--n 1,2` gives `(1, 2)`, and `--n 1,x` gives the type's usual error for `'x'`.",
  "Whitespace around each piece is stripped: `\"a, b\"` gives `(\"a\", \"b\")`.",
  "If any piece is empty after stripping, parsing fails with BadParameter for that option and the message `{value!r} contains an empty value.`, where `value` is the whole unsplit string, e.g. `'a,,b' contains an empty value.` This also applies to an empty string given on the command line.",
  "A value from an environment variable is split on `value_separator` instead of by the type's `split_envvar_value`, with the same stripping and empty-piece rules. An empty environment variable is still treated as unset.",
  "A plain string from `default_map` is split by the same rules. A list or tuple from `default_map` is used as is, and its items are not split.",
  "The option's `default` is never split.",
  "When no explicit `metavar` is given, the automatic metavar gets the suffix `[{sep}...]`, so the help shows `--tag TEXT[,...]`. An explicit `metavar` is shown unchanged.",
  "Invalid configurations raise TypeError at construction, checked in this order: `'value_separator' must not be empty.`, `'value_separator' requires 'multiple=True'.`, `'value_separator' requires 'nargs=1'.`, `'value_separator' cannot be combined with 'prompt'.`",
  "`to_info_dict` output is unchanged."
 ],
 "public_api": [
  "Option(..., value_separator: str | None = None)"
 ]
}

# Reference implementation (diff)
```diff
diff --git a/CHANGES.md b/CHANGES.md
index 9fdc700..376a8d8 100644
--- a/CHANGES.md
+++ b/CHANGES.md
@@ -1,3 +1,10 @@
+## Version 8.6.0
+
+Unreleased
+
+- {class}`Option` accepts a new `value_separator` argument, which splits each value of
+  a `multiple` option, so that `--tag a,b --tag c` gives `("a", "b", "c")`.
+
 ## Version 8.5.1
 
 Released 2026-11-09
diff --git a/docs/options.md b/docs/options.md
index df78abb..6a5937c 100644
--- a/docs/options.md
+++ b/docs/options.md
@@ -230,6 +230,29 @@ as `default` will be interpreted as a list of characters.
     invoke(commit, args=['-m', 'foo', '-m', 'bar', '-m', 'here'])
 ```
 
+To also accept several values in a single occurrence, set `value_separator`. Each
+value is split on the separator, stripped of surrounding whitespace, then converted
+by the option's type. Empty values are rejected.
+
+```{eval-rst}
+.. click:example::
+
+    @click.command()
+    @click.option('--tag', multiple=True, value_separator=',')
+    def build(tag):
+        for t in tag:
+            click.echo(t)
+
+.. click:run::
+
+    invoke(build, args=['--tag', 'a,b', '--tag', 'c'])
+    invoke(build, args=['--help'])
+```
+
+The separator also applies to environment variables and to a string from
+{attr}`Context.default_map`. A list or tuple from `default_map`, and the option's
+`default`, are never split.
+
 ## Combining short options
 
 Short options made of a single character can be combined into one argument: `-abc` is equivalent to `-a -b -c`. This is the standard POSIX behavior for short option stacking, and it is the reason a repeated flag like `-vvv` works with the [Counting](#counting) feature.
@@ -722,7 +745,8 @@ environment variables (which are strings) is a bit more complex. Click handles
 this by deferring customization of the behavior to the `type`. For both
 `multiple` and `nargs` with values other than
 `1`, Click will invoke the {meth}`ParamType.split_envvar_value` method to
-perform the splitting.
+perform the splitting. An option with `value_separator` is split on that separator
+instead.
 
 The default implementation for all types is to split on whitespace. The
 exceptions to this rule are the {class}`File` and {class}`Path` types
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..34401c5 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -2932,8 +2932,16 @@ class Option(Parameter):
                                context.
     :param help: the help string.
     :param hidden: hide this option from help outputs.
+    :param value_separator: Split each value of a ``multiple`` option on this
+        string, so that ``--tag a,b --tag c`` is the same as
+        ``--tag a --tag b --tag c``. Whitespace around each piece is stripped,
+        and empty pieces are rejected. Also applies to the environment variable
+        and to a string from :attr:`Context.default_map`, but not to ``default``.
     :param attrs: Other command arguments described in :class:`Parameter`.
 
+    .. versionchanged:: 8.6.0
+        Added the ``value_separator`` parameter.
+
     .. versionchanged:: 8.4.0
         Non-basic ``flag_value`` types (not ``str``, ``int``, ``float``, or
         ``bool``) are passed through unchanged instead of being stringified.
@@ -2979,6 +2987,7 @@ class Option(Parameter):
     show_default: bool | str | None
     show_choices: bool
     show_envvar: bool
+    value_separator: str | None
 
     def __init__(
         self,
@@ -2999,6 +3008,7 @@ class Option(Parameter):
         show_choices: bool = True,
         show_envvar: bool = False,
         deprecated: bool | str = False,
+        value_separator: str | None = None,
         **attrs: t.Any,
     ) -> None:
         super().__init__(
@@ -3053,6 +3063,7 @@ class Option(Parameter):
         self.show_default = show_default
         self.show_choices = show_choices
         self.show_envvar = show_envvar
+        self.value_separator = value_separator
 
         # Phase 5: validate. Raises on illegal kwarg combinations.
         self._validate(prompt, deprecated)
@@ -3196,6 +3207,15 @@ class Option(Parameter):
                 raise TypeError("'count' is not valid with 'multiple'.")
             if self.is_flag:
                 raise TypeError("'count' is not valid with 'is_flag'.")
+        if self.value_separator is not None:
+            if not self.value_separator:
+                raise TypeError("'value_separator' must not be empty.")
+            if not self.multiple:
+                raise TypeError("'value_separator' requires 'multiple=True'.")
+            if self.nargs != 1:
+                raise TypeError("'value_separator' requires 'nargs=1'.")
+            if self.prompt is not None:
+                raise TypeError("'value_separator' cannot be combined with 'prompt'.")
 
     def to_info_dict(self) -> dict[str, t.Any]:
         """
@@ -3219,6 +3239,14 @@ class Option(Parameter):
         )
         return info_dict
 
+    def make_metavar(self, ctx: Context) -> str:
+        metavar = super().make_metavar(ctx)
+
+        if self.metavar is None and self.value_separator is not None:
+            metavar += f"[{self.value_separator}...]"
+
+        return metavar
+
     def get_default(
         self, ctx: Context, call: bool = True
     ) -> t.Any | t.Callable[[], t.Any] | None:
@@ -3230,6 +3258,10 @@ class Option(Parameter):
         anything that needs to distinguish "absent" from a chosen value. The resolution
         rules live in :meth:`_resolve_lazy_default`.
 
+        .. versionchanged:: 8.6.0
+            A string from :attr:`Context.default_map` is split on
+            :attr:`value_separator`.
+
         .. versionchanged:: 8.5.0
             ``UNSET`` defaults for boolean and multi flags are now resolved here instead
             of being coerced in :meth:`__init__`. Reading :attr:`default` directly
@@ -3249,6 +3281,13 @@ class Option(Parameter):
         # which must NOT be instantiated here.
         if value is raw and call and callable(value):
             value = value()
+        # Only a string from ``default_map`` is split, never :attr:`default`.
+        if (
+            self.value_separator is not None
+            and isinstance(value, str)
+            and ctx._default_map_has(self.name)
+        ):
+            value = self._split_value(ctx, value)
         return value
 
     def get_error_hint(self, ctx: Context | None) -> str:
@@ -3552,6 +3591,26 @@ class Option(Parameter):
             **prompt_kwargs,
         )
 
+    def _split_value(self, ctx: Context, value: str) -> list[str]:
+        """Split a raw string on :attr:`value_separator` and strip each piece.
+
+        Empty pieces raise :exc:`BadParameter`, or are dropped in resilient parsing
+        mode, so that an incomplete value doesn't break shell completion or help.
+        """
+        pieces = [piece.strip() for piece in value.split(self.value_separator)]
+
+        if not all(pieces):
+            if not ctx.resilient_parsing:
+                raise BadParameter(
+                    _("{value!r} contains an empty value.").format(value=value),
+                    ctx=ctx,
+                    param=self,
+                )
+
+            pieces = [piece for piece in pieces if piece]
+
+        return pieces
+
     def resolve_envvar_value(self, ctx: Context) -> str | None:
         """:class:`Option` resolves its environment variable the same way as
         :func:`Parameter.resolve_envvar_value`, but it also supports
@@ -3585,7 +3644,8 @@ class Option(Parameter):
         :attr:`flag_value` if the latter is set.
 
         This method also takes care of repeated options (i.e. options with
-        :attr:`multiple` set to ``True``).
+        :attr:`multiple` set to ``True``). The value is split on
+        :attr:`value_separator` if it is set, and by the :attr:`type` otherwise.
 
         :meta private:
         """
@@ -3613,6 +3673,9 @@ class Option(Parameter):
                 return None
             return self.flag_value if parsed else False
 
+        if self.value_separator is not None:
+            return self._split_value(ctx, rv)
+
         # Split the envvar value if it is allowed to be repeated.
         value_depth = (self.nargs != 1) + bool(self.multiple)
         if value_depth > 0:
@@ -3634,10 +3697,34 @@ class Option(Parameter):
         Additionally, this method handles flag option that are activated without a
         value, in which case the :attr:`flag_value` is returned.
 
+        Strings from the command line and the default map are split on
+        :attr:`value_separator` if it is set.
+
         :meta private:
         """
         value, source = super().consume_value(ctx, opts)
 
+        # Environment variables are already split by :meth:`value_from_envvar`. This
+        # runs before the sentinel is resolved below, and skips flags, because a
+        # ``flag_value`` is set by the developer and must not be split.
+        if self.value_separator is not None:
+            if source is ParameterSource.DEFAULT_MAP and isinstance(value, str):
+                value = self._split_value(ctx, value)
+            elif (
+                source is ParameterSource.COMMANDLINE
+                and not self.is_flag
+                and isinstance(value, (list, tuple))
+            ):
+                pieces: list[t.Any] = []
+
+                for item in value:
+                    if isinstance(item, str):
+                        pieces.extend(self._split_value(ctx, item))
+                    else:
+                        pieces.append(item)
+
+                value = pieces
+
         # The parser emits a sentinel when a flag is allowed to be used without a value.
         # Resolve it to a prompt or to the activation value depending on the option's
         # configuration.

```

# Hidden tests (for coverage only; do not copy them)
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

Return ONLY the markdown document.