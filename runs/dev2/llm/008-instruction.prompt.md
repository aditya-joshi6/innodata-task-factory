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
 "title": "Add a `Duration` parameter type that converts strings like `1h30m` to `timedelta`",
 "summary": "CLI authors who need timeouts, intervals or TTLs have to write their own parser or accept only plain seconds. A built-in `click.Duration` type parses compact duration strings into `datetime.timedelta` and can enforce inclusive bounds.",
 "rules": [
  "`click.Duration(min=None, max=None, default_unit=\"s\")` is a ParamType with `name = \"duration\"`, so its automatic option metavar is `DURATION`. It is exported from the top-level `click` package.",
  "Supported units, case-sensitive: `d` (days), `h` (hours), `m` (minutes), `s` (seconds), `ms` (milliseconds).",
  "A value is one or more `<number><unit>` components with no whitespace between them. Units must go from largest to smallest and each may appear at most once: `1d2h`, `1h30m` and `2s500ms` are valid, while `30m1h` and `1h1h` are invalid.",
  "A number is ASCII digits with an optional fractional part that has digits on both sides of the dot: `1.5h` is 90 minutes, while `.5h` and `1.h` are invalid. Signs are not accepted.",
  "Numbers are not capped by the next larger unit: `90m` equals `timedelta(minutes=90)`.",
  "A string that is only a number uses `default_unit`: `Duration().convert(\"45\", None, None)` is `timedelta(seconds=45)`, and with `default_unit=\"m\"` it is `timedelta(minutes=45)`. A number without a unit is invalid when other components are present (`1h30`).",
  "Leading and trailing whitespace is stripped before parsing. An empty or whitespace-only string is invalid.",
  "Invalid strings, and values too large for `timedelta`, fail with BadParameter and the message `{value!r} is not a valid duration.`, where `value` is the original unstripped input, e.g. `'abc' is not a valid duration.`",
  "A `timedelta` input is returned unchanged if it is within the bounds.",
  "`min` and `max` are `timedelta` or None and are inclusive. They apply to both string and `timedelta` inputs. Violations fail with `{value} is shorter than the minimum of {min}.` or `{value} is longer than the maximum of {max}.`",
  "Durations in bound messages use a canonical form: non-zero components from largest to smallest using d, h, m, s, ms, with no separators, e.g. `1h30m` for 90 minutes. Zero is `0s`, fractions of a millisecond are dropped, and a negative `timedelta` is `-` followed by the form of its absolute value.",
  "The constructor raises ValueError with `'min' must not be greater than 'max'.` if both bounds are given and `min > max`, and with `'default_unit' must be one of 'd', 'h', 'm', 's', 'ms'.` for an unknown unit."
 ],
 "public_api": [
  "click.Duration(min: datetime.timedelta | None = None, max: datetime.timedelta | None = None, default_unit: str = \"s\")"
 ]
}

# Reference implementation (diff)
```diff
diff --git a/CHANGES.md b/CHANGES.md
index 9fdc700..f255d70 100644
--- a/CHANGES.md
+++ b/CHANGES.md
@@ -1,3 +1,10 @@
+## Version 8.6.0
+
+Unreleased
+
+- Add the {class}`Duration` parameter type, which converts strings like `1h30m`
+  to {class}`datetime.timedelta` and can enforce inclusive `min` and `max` bounds.
+
 ## Version 8.5.1
 
 Released 2026-11-09
diff --git a/docs/api.md b/docs/api.md
index df62cf5..23c0d94 100644
--- a/docs/api.md
+++ b/docs/api.md
@@ -256,6 +256,10 @@ classes and functions.
 .. autoclass:: DateTime
 ```
 
+```{eval-rst}
+.. autoclass:: Duration
+```
+
 ```{eval-rst}
 .. autoclass:: Tuple
 ```
diff --git a/docs/parameter-types.md b/docs/parameter-types.md
index 470eb07..8a92b06 100644
--- a/docs/parameter-types.md
+++ b/docs/parameter-types.md
@@ -133,6 +133,11 @@ The supported parameter {ref}`click-api-types` are
        :noindex:
 ```
 
+```{eval-rst}
+*   .. autoclass:: Duration
+       :noindex:
+```
+
 ```{eval-rst}
 *   .. autoclass:: File
        :noindex:
diff --git a/src/click/__init__.py b/src/click/__init__.py
index a34ab02..61f8c42 100644
--- a/src/click/__init__.py
+++ b/src/click/__init__.py
@@ -56,6 +56,7 @@ from .termui import unstyle as unstyle
 from .types import BOOL as BOOL
 from .types import Choice as Choice
 from .types import DateTime as DateTime
+from .types import Duration as Duration
 from .types import File as File
 from .types import FLOAT as FLOAT
 from .types import FloatRange as FloatRange
diff --git a/src/click/types.py b/src/click/types.py
index b6e98a9..45f37b9 100644
--- a/src/click/types.py
+++ b/src/click/types.py
@@ -4,11 +4,13 @@ import abc
 import collections.abc as cabc
 import enum
 import os
+import re
 import stat
 import sys
 import typing as t
 import uuid
 from datetime import datetime
+from datetime import timedelta
 from gettext import gettext as _
 from gettext import ngettext
 
@@ -590,6 +592,161 @@ class DateTime(ParamType[datetime]):
         return "DateTime"
 
 
+class DurationInfoDict(ParamTypeInfoDict):
+    min: timedelta | None
+    max: timedelta | None
+    default_unit: str
+
+
+class Duration(ParamType[timedelta]):
+    """Convert duration strings such as ``1h30m`` into
+    :class:`datetime.timedelta` objects.
+
+    A duration is one or more numbers, each followed by a unit: ``d`` (days),
+    ``h`` (hours), ``m`` (minutes), ``s`` (seconds) or ``ms`` (milliseconds).
+    Units are case-sensitive, must go from largest to smallest, and can each be
+    used once. Numbers can have a fractional part, such as ``1.5h``, but not a
+    sign. A single number without a unit uses ``default_unit``.
+
+    Results are rounded to the nearest microsecond, the resolution of
+    :class:`~datetime.timedelta`.
+
+    :param min: The shortest accepted duration, inclusive.
+    :param max: The longest accepted duration, inclusive.
+    :param default_unit: The unit of a number given without one.
+
+    .. versionadded:: 8.6.0
+    """
+
+    name = "duration"
+
+    # Ordered from largest to smallest.
+    _units: t.ClassVar[dict[str, timedelta]] = {
+        "d": timedelta(days=1),
+        "h": timedelta(hours=1),
+        "m": timedelta(minutes=1),
+        "s": timedelta(seconds=1),
+        "ms": timedelta(milliseconds=1),
+    }
+    _number_re: t.ClassVar[re.Pattern[str]] = re.compile(r"[0-9]+(?:\.[0-9]+)?")
+    _duration_re: t.ClassVar[re.Pattern[str]] = re.compile(
+        r"""
+        (?:(?P<d>[0-9]+(?:\.[0-9]+)?)d)?
+        (?:(?P<h>[0-9]+(?:\.[0-9]+)?)h)?
+        (?:(?P<m>[0-9]+(?:\.[0-9]+)?)m)?
+        (?:(?P<s>[0-9]+(?:\.[0-9]+)?)s)?
+        (?:(?P<ms>[0-9]+(?:\.[0-9]+)?)ms)?
+        """,
+        re.VERBOSE,
+    )
+
+    def __init__(
+        self,
+        min: timedelta | None = None,
+        max: timedelta | None = None,
+        default_unit: str = "s",
+    ) -> None:
+        if min is not None and max is not None and min > max:
+            raise ValueError("'min' must not be greater than 'max'.")
+
+        if default_unit not in self._units:
+            units_str = ", ".join(map(repr, self._units))
+            raise ValueError(f"'default_unit' must be one of {units_str}.")
+
+        self.min = min
+        self.max = max
+        self.default_unit = default_unit
+
+    def to_info_dict(self) -> DurationInfoDict:
+        return {
+            "min": self.min,
+            "max": self.max,
+            "default_unit": self.default_unit,
+            **super().to_info_dict(),
+        }
+
+    def _parse(self, value: str) -> timedelta | None:
+        """Parse a duration string. Returns ``None`` if it is not valid."""
+        # Imported here to keep ``import click`` light.
+        from fractions import Fraction
+
+        value = value.strip()
+
+        if self._number_re.fullmatch(value):
+            value += self.default_unit
+
+        match = self._duration_re.fullmatch(value)
+
+        # Every component is optional in the pattern, so it matches "".
+        if not value or match is None:
+            return None
+
+        resolution = timedelta.resolution
+
+        try:
+            # Floats would lose precision for long durations.
+            microseconds = sum(
+                Fraction(number) * (self._units[unit] // resolution)
+                for unit, number in match.groupdict(default="0").items()
+            )
+            return timedelta(microseconds=round(microseconds))
+        except (OverflowError, ValueError):
+            # Too large for timedelta, or more digits than int() accepts.
+            return None
+
+    def _format(self, value: timedelta) -> str:
+        """Format a duration in its canonical form, such as ``1h30m``."""
+        sign = "-" if value < timedelta(0) else ""
+        remainder = abs(value)
+        parts = []
+
+        for unit, size in self._units.items():
+            count, remainder = divmod(remainder, size)
+
+            if count:
+                parts.append(f"{count}{unit}")
+
+        return f"{sign}{''.join(parts) or '0s'}"
+
+    def convert(
+        self, value: t.Any, param: Parameter | None, ctx: Context | None
+    ) -> timedelta:
+        if isinstance(value, timedelta):
+            rv: timedelta | None = value
+        elif isinstance(value, str):
+            rv = self._parse(value)
+        else:
+            rv = None
+
+        if rv is None:
+            self.fail(
+                _("{value!r} is not a valid duration.").format(value=value), param, ctx
+            )
+
+        if self.min is not None and rv < self.min:
+            self.fail(
+                _("{value} is shorter than the minimum of {min}.").format(
+                    value=self._format(rv), min=self._format(self.min)
+                ),
+                param,
+                ctx,
+            )
+
+        if self.max is not None and rv > self.max:
+            self.fail(
+                _("{value} is longer than the maximum of {max}.").format(
+                    value=self._format(rv), max=self._format(self.max)
+                ),
+                param,
+                ctx,
+            )
+
+        return rv
+
+    def __repr__(self) -> str:
+        return "Duration"
+
+
 class _NumberParamTypeBase(
     ParamType[_ValueT_co], t.Generic[_ValueT_contra, _ValueT_co]
 ):

```

# Hidden tests (for coverage only; do not copy them)
```python
from datetime import timedelta

import pytest

import click


def assert_fails(type, value, message):
    with pytest.raises(click.BadParameter) as exc_info:
        type.convert(value, None, None)

    assert exc_info.value.message == message


@pytest.mark.parametrize(
    ("value", "expect"),
    [
        ("2d", timedelta(days=2)),
        ("2h", timedelta(hours=2)),
        ("2m", timedelta(minutes=2)),
        ("2s", timedelta(seconds=2)),
        ("2ms", timedelta(milliseconds=2)),
        ("1d2h", timedelta(days=1, hours=2)),
        ("1h30m", timedelta(hours=1, minutes=30)),
        ("2s500ms", timedelta(seconds=2, milliseconds=500)),
        ("3m5ms", timedelta(minutes=3, milliseconds=5)),
        (
            "1d2h3m4s5ms",
            timedelta(days=1, hours=2, minutes=3, seconds=4, milliseconds=5),
        ),
        ("1.5h", timedelta(minutes=90)),
        ("1.5h0.5m", timedelta(minutes=90, seconds=30)),
        ("0.001ms", timedelta(microseconds=1)),
        ("90m", timedelta(minutes=90)),
        ("1h90m", timedelta(hours=2, minutes=30)),
        ("007s", timedelta(seconds=7)),
        ("0s", timedelta(0)),
        (" \t1h30m\n", timedelta(minutes=90)),
    ],
)
def test_valid(value, expect):
    assert click.Duration().convert(value, None, None) == expect


@pytest.mark.parametrize(
    ("unit", "expect"),
    [
        ("d", timedelta(days=45)),
        ("h", timedelta(hours=45)),
        ("m", timedelta(minutes=45)),
        ("s", timedelta(seconds=45)),
        ("ms", timedelta(milliseconds=45)),
    ],
)
def test_default_unit(unit, expect):
    type = click.Duration(default_unit=unit)
    assert type.convert("45", None, None) == expect
    assert type.convert(" 22.5 ", None, None) == expect / 2
    # An explicit unit wins.
    assert type.convert("45s", None, None) == timedelta(seconds=45)
    assert click.Duration().convert("45", None, None) == timedelta(seconds=45)


@pytest.mark.parametrize(
    "value",
    [
        "abc",
        "",
        "  \t",
        " abc ",
        # Order and repetition.
        "30m1h",
        "1ms1s",
        "1h1h",
        # Missing number or unit.
        "h",
        "1h30",
        "1h m",
        # Inner whitespace.
        "1h 30m",
        "1 h",
        # Unknown units and wrong case.
        "1w",
        "1us",
        "1H",
        "1MS",
        # Malformed numbers.
        ".5h",
        "1.h",
        ".5",
        "1.",
        "1.2.3s",
        "1,5h",
        "1e3s",
        "1_000s",
        "-1h",
        "+1h",
        "-5",
        "1h-30m",
        # Digits that are not ASCII.
        "١h",
        "１",
    ],
)
def test_invalid(value):
    assert_fails(click.Duration(), value, f"{value!r} is not a valid duration.")


@pytest.mark.parametrize("value", ["1000000000d", "9" * 400, "9" * 5000 + "ms"])
def test_too_large(value):
    assert_fails(click.Duration(), value, f"{value!r} is not a valid duration.")


def test_large_values_are_exact():
    value = "999999999d23h59m59s999.999ms"
    assert click.Duration().convert(value, None, None) == timedelta.max


def test_timedelta_is_returned_unchanged():
    value = timedelta(minutes=5, microseconds=1)
    assert click.Duration().convert(value, None, None) is value
    type = click.Duration(min=value, max=value)
    assert type.convert(value, None, None) is value
    negative = timedelta(seconds=-1)
    assert click.Duration().convert(negative, None, None) is negative


def test_bounds():
    type = click.Duration(min=timedelta(minutes=1), max=timedelta(minutes=90))
    # Inclusive.
    assert type.convert("60s", None, None) == timedelta(minutes=1)
    assert type.convert("1h30m", None, None) == timedelta(minutes=90)

    for value in "59.5s", timedelta(seconds=59.5):
        assert_fails(type, value, "59s500ms is shorter than the minimum of 1m.")

    for value in "5401", timedelta(seconds=5401):
        assert_fails(type, value, "1h30m1s is longer than the maximum of 1h30m.")


def test_zero_bounds():
    zero = timedelta(0)
    assert_fails(
        click.Duration(min=zero),
        timedelta(seconds=-90),
        "-1m30s is shorter than the minimum of 0s.",
    )
    assert_fails(
        click.Duration(max=zero), "1ms", "1ms is longer than the maximum of 0s."
    )


@pytest.mark.parametrize(
    ("value", "expect"),
    [
        (timedelta(0), "0s"),
        (timedelta(microseconds=999), "0s"),
        (timedelta(milliseconds=1, microseconds=999), "1ms"),
        (timedelta(days=1, seconds=5), "1d5s"),
        (timedelta(hours=49, minutes=3, milliseconds=20), "2d1h3m20ms"),
        (timedelta(days=-1, hours=-2), "-1d2h"),
        (timedelta(milliseconds=-1, microseconds=-500), "-1ms"),
    ],
)
def test_canonical_form(value, expect):
    type = click.Duration(min=timedelta(days=10))
    assert_fails(type, value, f"{expect} is shorter than the minimum of 10d.")


def test_constructor_errors():
    with pytest.raises(ValueError) as exc_info:
        click.Duration(min=timedelta(seconds=1), max=timedelta(0))

    assert str(exc_info.value) == "'min' must not be greater than 'max'."

    for unit in "w", "S", "":
        with pytest.raises(ValueError) as exc_info:
            click.Duration(default_unit=unit)

        assert str(exc_info.value) == (
            "'default_unit' must be one of 'd', 'h', 'm', 's', 'ms'."
        )


def test_info_dict():
    min = timedelta(seconds=1)
    assert click.Duration(min, default_unit="m").to_info_dict() == {
        "param_type": "Duration",
        "name": "duration",
        "min": min,
        "max": None,
        "default_unit": "m",
    }


def test_option(runner):
    @click.command()
    @click.option(
        "--timeout", type=click.Duration(max=timedelta(hours=1)), default="1m30s"
    )
    def cli(timeout):
        click.echo(repr(timeout))

    result = runner.invoke(cli, ["--help"])
    assert "--timeout DURATION" in result.output

    result = runner.invoke(cli, [])
    assert result.output == f"{timedelta(seconds=90)!r}\n"

    result = runner.invoke(cli, ["--timeout", "2m"])
    assert result.output == f"{timedelta(minutes=2)!r}\n"

    result = runner.invoke(cli, ["--timeout", " abc"])
    assert result.exit_code == 2
    assert (
        "Invalid value for '--timeout': ' abc' is not a valid duration."
        in result.output
    )

    result = runner.invoke(cli, ["--timeout", "90m"])
    assert result.exit_code == 2
    assert (
        "Invalid value for '--timeout': 1h30m is longer than the maximum of 1h."
        in result.output
    )

```

Return ONLY the markdown document.