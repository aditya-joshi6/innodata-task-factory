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
 "title": "Limit the number of invalid answers to a prompt",
 "summary": "`prompt()` asks again forever when the input is invalid, which is undesirable for password entry and for scripts that feed bad input. A `max_attempts` parameter stops after a fixed number of invalid answers, and options can set it through `prompt_max_attempts`.",
 "rules": [
  "`prompt()` gains the keyword `max_attempts: int | None = None`. With None, it asks again without limit, as before.",
  "An attempt fails when the value is rejected by conversion (the type or `value_proc` raises UsageError), or when the confirmation does not match. Both kinds count toward the same limit.",
  "Each failed attempt, including the last, prints its existing error line, such as `Error: 'x' is not a valid integer.` or `Error: The two entered values do not match.`",
  "When the number of failed attempts reaches `max_attempts`, `prompt()` raises ClickException with the message `Too many invalid attempts.` instead of asking again.",
  "A valid answer on any attempt up to and including the last is returned normally. `max_attempts=1` gives a single try.",
  "Empty input that the prompt already silently asks for again, because there is no default, is not counted as an attempt. This applies to the value and to its confirmation.",
  "End of input and Ctrl+C raise Abort as before, regardless of the attempts left.",
  "`max_attempts` below 1 raises ValueError with `'max_attempts' must be at least 1.` before anything is printed.",
  "`Option` gains `prompt_max_attempts: int | None = None`, stored as `self.prompt_max_attempts` and passed to `prompt()`. Values rejected by the option's callback with BadParameter count as failed attempts, since they already cause the prompt to repeat.",
  "For an option, reaching the limit in standalone mode prints `Error: Too many invalid attempts.` to stderr and exits with code 1.",
  "`Option` raises TypeError with `'prompt_max_attempts' requires 'prompt'.` if prompting is not enabled, and ValueError with `'prompt_max_attempts' must be at least 1.` for a value below 1. The TypeError is checked first.",
  "Boolean flag options prompt with `confirm()`, which is unchanged, so `prompt_max_attempts` has no effect on them.",
  "`password_option` accepts `prompt_max_attempts` through its existing keyword arguments."
 ],
 "public_api": [
  "prompt(..., max_attempts: int | None = None)",
  "Option(..., prompt_max_attempts: int | None = None)"
 ]
}

# Reference implementation (diff)
```diff
diff --git a/CHANGES.md b/CHANGES.md
index 9fdc700..3709d27 100644
--- a/CHANGES.md
+++ b/CHANGES.md
@@ -1,3 +1,10 @@
+## Version 8.6.0
+
+Unreleased
+
+- Add `max_attempts` to {func}`prompt` and `prompt_max_attempts` to {class}`Option`
+  to stop prompting after a number of invalid answers.
+
 ## Version 8.5.1
 
 Released 2026-11-09
diff --git a/docs/prompts.md b/docs/prompts.md
index f11b416..b875126 100644
--- a/docs/prompts.md
+++ b/docs/prompts.md
@@ -84,6 +84,21 @@ only accept floats:
 value = click.prompt('Please enter a number', default=42.0)
 ```
 
+## Limiting Attempts
+
+By default, a prompt repeats until the input is valid. Set `max_attempts` to fail with an error after a number of invalid
+answers instead. Values that fail validation and confirmations that do not match both count toward the limit:
+
+```python
+value = click.prompt('Please enter a valid integer', type=int, max_attempts=3)
+```
+
+For options, use `prompt_max_attempts`:
+
+```python
+@click.option('--pin', type=int, prompt=True, hide_input=True, prompt_max_attempts=3)
+```
+
 ## Optional Prompts
 
 If the option has `prompt` enabled, then setting `prompt_required=False` tells Click to only show the prompt if the
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..199dcc3 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -2932,8 +2932,14 @@ class Option(Parameter):
                                context.
     :param help: the help string.
     :param hidden: hide this option from help outputs.
+    :param prompt_max_attempts: Fail after this many invalid answers to the
+        prompt instead of asking again. If ``None``, there is no limit. Has no
+        effect on boolean flags, which prompt with :func:`confirm`.
     :param attrs: Other command arguments described in :class:`Parameter`.
 
+    .. versionchanged:: 8.6.0
+        Added the ``prompt_max_attempts`` parameter.
+
     .. versionchanged:: 8.4.0
         Non-basic ``flag_value`` types (not ``str``, ``int``, ``float``, or
         ``bool``) are passed through unchanged instead of being stringified.
@@ -2965,6 +2971,7 @@ class Option(Parameter):
     prompt: str | None
     confirmation_prompt: bool | str
     prompt_required: bool
+    prompt_max_attempts: int | None
     hide_input: bool
     hidden: bool
 
@@ -2999,6 +3006,7 @@ class Option(Parameter):
         show_choices: bool = True,
         show_envvar: bool = False,
         deprecated: bool | str = False,
+        prompt_max_attempts: int | None = None,
         **attrs: t.Any,
     ) -> None:
         super().__init__(
@@ -3025,6 +3033,7 @@ class Option(Parameter):
         self.prompt = prompt_text
         self.confirmation_prompt = confirmation_prompt
         self.prompt_required = prompt_required
+        self.prompt_max_attempts = prompt_max_attempts
         self.hide_input = hide_input
         self.hidden = hidden
 
@@ -3196,6 +3205,11 @@ class Option(Parameter):
                 raise TypeError("'count' is not valid with 'multiple'.")
             if self.is_flag:
                 raise TypeError("'count' is not valid with 'is_flag'.")
+        if self.prompt_max_attempts is not None:
+            if self.prompt is None:
+                raise TypeError("'prompt_max_attempts' requires 'prompt'.")
+            if self.prompt_max_attempts < 1:
+                raise ValueError("'prompt_max_attempts' must be at least 1.")
 
     def to_info_dict(self) -> dict[str, t.Any]:
         """
@@ -3549,6 +3563,7 @@ class Option(Parameter):
             show_choices=self.show_choices,
             confirmation_prompt=self.confirmation_prompt,
             value_proc=lambda x: self.process_value(ctx, x),
+            max_attempts=self.prompt_max_attempts,
             **prompt_kwargs,
         )
 
diff --git a/src/click/termui.py b/src/click/termui.py
index 8fe0085..1fdd6f5 100644
--- a/src/click/termui.py
+++ b/src/click/termui.py
@@ -16,6 +16,7 @@ from . import _compat
 from ._compat import isatty
 from ._compat import strip_ansi
 from .exceptions import Abort
+from .exceptions import ClickException
 from .exceptions import UsageError
 from .globals import resolve_color_default
 from .types import Choice
@@ -147,6 +148,7 @@ def prompt(
     show_default: bool | str = True,
     err: bool = False,
     show_choices: bool = True,
+    max_attempts: int | None = None,
 ) -> str: ...
 
 
@@ -162,6 +164,7 @@ def prompt(
     show_default: bool | str = True,
     err: bool = False,
     show_choices: bool = True,
+    max_attempts: int | None = None,
 ) -> V: ...
 
 
@@ -176,6 +179,7 @@ def prompt(
     show_default: bool | str = True,
     err: bool = False,
     show_choices: bool = True,
+    max_attempts: int | None = None,
 ) -> V:
     """Prompts a user for input.  This is a convenience function that can
     be used to prompt a user for input later.
@@ -205,6 +209,13 @@ def prompt(
                          For example if type is a Choice of either day or week,
                          show_choices is true and text is "Group by" then the
                          prompt will be "Group by (day, week): ".
+    :param max_attempts: Raise a :exc:`ClickException` after this many invalid
+        answers instead of asking again. An answer is invalid if it fails
+        conversion or does not match its confirmation. Empty input that is
+        silently asked for again is not counted. If ``None``, there is no limit.
+
+    .. versionchanged:: 8.6.0
+        Added the ``max_attempts`` parameter.
 
     .. versionchanged:: 8.5.0
         Generically typed: the return type is narrowed by ``type``,
@@ -231,6 +242,8 @@ def prompt(
         Added the `err` parameter.
 
     """
+    if max_attempts is not None and max_attempts < 1:
+        raise ValueError("'max_attempts' must be at least 1.")
 
     def prompt_func(text: str) -> str:
         f = hidden_prompt_func if hide_input else visible_prompt_func
@@ -257,7 +270,9 @@ def prompt(
 
         confirmation_prompt = _build_prompt(confirmation_prompt, prompt_suffix)
 
-    while True:
+    failed_attempts = 0
+
+    while max_attempts is None or failed_attempts < max_attempts:
         while True:
             value = prompt_func(prompt)
             if value:
@@ -273,6 +288,7 @@ def prompt(
         except UsageError as e:
             message = _mask_hidden_input(e.message, value) if hide_input else e.message
             echo(_("Error: {message}").format(message=message), err=err)
+            failed_attempts += 1
             continue
         if not confirmation_prompt:
             return result
@@ -284,6 +300,9 @@ def prompt(
         if value == value2:
             return result
         echo(_("Error: The two entered values do not match."), err=err)
+        failed_attempts += 1
+
+    raise ClickException(_("Too many invalid attempts."))
 
 
 def confirm(

```

# Hidden tests (for coverage only; do not copy them)
```python
from __future__ import annotations

import pytest

import click

INT_ERROR = "Error: 'x' is not a valid integer."
MATCH_ERROR = "Error: The two entered values do not match."
LIMIT_MESSAGE = "Too many invalid attempts."


@pytest.fixture
def run_prompt(runner):
    """Call ``prompt()`` with the given input. Return the value or exception,
    and the captured result.
    """

    def run(input, **kwargs):
        outcome = []

        @click.command()
        def cli():
            try:
                outcome.append(click.prompt("V", **kwargs))
            except (click.ClickException, click.Abort, ValueError) as e:
                outcome.append(e)

        result = runner.invoke(cli, input=input, catch_exceptions=False)
        return outcome[0], result

    return run


def assert_limit(value):
    assert type(value) is click.ClickException
    assert value.message == LIMIT_MESSAGE


@pytest.mark.parametrize("limit", [1, 3])
def test_conversion_limit(run_prompt, limit):
    # A valid answer follows, but must not be read.
    value, result = run_prompt("x\n" * limit + "5\n", type=int, max_attempts=limit)
    assert_limit(value)
    assert result.output == f"V: x\n{INT_ERROR}\n" * limit


@pytest.mark.parametrize("limit", [1, 3])
def test_valid_on_last_attempt(run_prompt, limit):
    value, result = run_prompt(
        "x\n" * (limit - 1) + "5\n", type=int, max_attempts=limit
    )
    assert value == 5
    assert result.output == f"V: x\n{INT_ERROR}\n" * (limit - 1) + "V: 5\n"


def test_none_is_unlimited(run_prompt):
    value, result = run_prompt("x\n" * 50 + "5\n", type=int, max_attempts=None)
    assert value == 5
    assert result.output.count(INT_ERROR) == 50


def test_value_proc_usage_error_counts(run_prompt):
    def reject(value):
        raise click.UsageError(f"no {value}")

    value, result = run_prompt("a\nb\nc\n", value_proc=reject, max_attempts=2)
    assert_limit(value)
    assert result.output == "V: a\nError: no a\nV: b\nError: no b\n"


def test_conversion_and_confirmation_share_limit(run_prompt):
    kwargs = {"type": int, "confirmation_prompt": "Again", "max_attempts": 3}
    failures = "1\n2\nx\n"
    value, result = run_prompt(f"{failures}3\n4\n5\n5\n", **kwargs)
    assert_limit(value)
    assert result.output == (
        f"V: 1\nAgain: 2\n{MATCH_ERROR}\n"
        f"V: x\n{INT_ERROR}\n"
        f"V: 3\nAgain: 4\n{MATCH_ERROR}\n"
    )

    value, _ = run_prompt(f"{failures}5\n5\n", **kwargs)
    assert value == 5


def test_empty_input_not_counted(run_prompt):
    value, result = run_prompt(
        "\n\na\n\n\na\n", confirmation_prompt="Again", max_attempts=1
    )
    assert value == "a"
    assert "Error" not in result.output
    assert result.output.count("V: ") == 3
    assert result.output.count("Again: ") == 3


def test_invalid_default_counts(run_prompt):
    """Empty input that selects a default is an answer, not a silent repeat."""
    value, result = run_prompt("\n\n5\n", type=int, default="x", max_attempts=2)
    assert_limit(value)
    assert result.output.count(INT_ERROR) == 2


@pytest.mark.parametrize("exc", [EOFError, KeyboardInterrupt])
def test_abort_with_attempts_left(monkeypatch, capsys, exc):
    answers = iter(["x"])

    def fake_input(text):
        try:
            return next(answers)
        except StopIteration:
            raise exc() from None

    monkeypatch.setattr("click.termui.visible_prompt_func", fake_input)

    with pytest.raises(click.Abort):
        click.prompt("V", type=int, max_attempts=3)

    assert capsys.readouterr().out == f"{INT_ERROR}\n"


@pytest.mark.parametrize("limit", [0, -1])
def test_prompt_invalid_limit(run_prompt, limit):
    value, result = run_prompt("a\n", max_attempts=limit)
    assert type(value) is ValueError
    assert str(value) == "'max_attempts' must be at least 1."
    assert result.output == ""


def test_option_limit(runner):
    @click.command()
    @click.option("--n", type=int, prompt=True, prompt_max_attempts=2)
    def cli(n):
        click.echo(f"n={n}")

    assert cli.params[0].prompt_max_attempts == 2

    result = runner.invoke(cli, input="x\nx\n5\n")
    assert result.exit_code == 1
    assert result.stdout.count("is not a valid integer.") == 2
    assert "n=" not in result.stdout
    assert result.stderr == f"Error: {LIMIT_MESSAGE}\n"

    result = runner.invoke(cli, input="x\n5\n")
    assert result.exit_code == 0
    assert result.stdout.endswith("n=5\n")

    # The limit only applies to prompted values.
    result = runner.invoke(cli, ["--n", "x"])
    assert result.exit_code == 2
    assert LIMIT_MESSAGE not in result.output


def test_option_callback_counts(runner):
    def validate(ctx, param, value):
        if value < 10:
            raise click.BadParameter("too small")
        return value

    @click.command()
    @click.option(
        "--n", type=int, prompt=True, prompt_max_attempts=2, callback=validate
    )
    def cli(n):
        click.echo(f"n={n}")

    result = runner.invoke(cli, input="1\n2\n10\n")
    assert result.exit_code == 1
    assert result.stdout.count("Error: too small\n") == 2
    assert result.stderr == f"Error: {LIMIT_MESSAGE}\n"

    result = runner.invoke(cli, input="1\n10\n")
    assert result.exit_code == 0
    assert result.stdout.endswith("n=10\n")


def test_option_validation():
    assert click.Option(["--n"]).prompt_max_attempts is None

    # The missing prompt is reported first, even if the limit is also invalid.
    for limit in 0, 1:
        with pytest.raises(TypeError) as type_error:
            click.Option(["--n"], prompt_max_attempts=limit)

        assert str(type_error.value) == "'prompt_max_attempts' requires 'prompt'."

    for limit in 0, -1:
        with pytest.raises(ValueError) as value_error:
            click.Option(["--n"], prompt=True, prompt_max_attempts=limit)

        assert str(value_error.value) == "'prompt_max_attempts' must be at least 1."


def test_bool_flag_unaffected(runner):
    @click.command()
    @click.option("--flag", is_flag=True, prompt=True, prompt_max_attempts=1)
    def cli(flag):
        click.echo(f"flag={flag}")

    result = runner.invoke(cli, input="x\nx\ny\n")
    assert result.exit_code == 0
    assert result.output.count("Error: invalid input") == 2
    assert result.output.endswith("flag=True\n")


def test_password_option(runner):
    @click.command()
    @click.password_option(prompt_max_attempts=2)
    def cli(password):
        click.echo(f"password={password}")

    result = runner.invoke(cli, input="a\nb\nc\nd\ne\ne\n")
    assert result.exit_code == 1
    assert result.stdout.count(MATCH_ERROR) == 2
    assert result.stderr == f"Error: {LIMIT_MESSAGE}\n"

    result = runner.invoke(cli, input="a\nb\ne\ne\n")
    assert result.exit_code == 0
    assert result.stdout.endswith("password=e\n")

```

Return ONLY the markdown document.