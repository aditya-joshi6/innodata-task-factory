You are auditing a coding task for fairness. Below is the task statement given to the solver, and the hidden tests used to grade it. List every behaviour a test asserts that a careful solver could NOT derive from the statement (e.g. a name, signature, default, message text, ordering, or edge case that is missing or contradicts the statement). Ignore test helper details.

# Statement
# Add a `Duration` parameter type that converts strings like `1h30m` to `timedelta`

CLI authors often need options for timeouts, intervals or TTLs. Click has no type for these, so authors either write their own parser or accept only plain seconds. Add a built-in `click.Duration` type that parses compact duration strings into `datetime.timedelta` and can enforce inclusive bounds.

## Requirements

### Public API

```python
click.Duration(
    min: datetime.timedelta | None = None,
    max: datetime.timedelta | None = None,
    default_unit: str = "s",
)
```

- `Duration` is a `ParamType` that lives in `click.types` and is exported from the top-level `click` package.
- Its `name` is `"duration"`, so the automatic option metavar is `DURATION`.
- `to_info_dict()` returns the usual `param_type` (`"Duration"`) and `name` keys, plus `min`, `max` and `default_unit` holding the constructor values unchanged (`timedelta` or `None` for the bounds).

The constructor raises `ValueError` with these exact messages:

- If both bounds are given and `min > max`: `'min' must not be greater than 'max'.` Equal bounds are allowed.
- If `default_unit` is not a supported unit: `'default_unit' must be one of 'd', 'h', 'm', 's', 'ms'.`

### Parsing strings

- The supported units are `d` (days), `h` (hours), `m` (minutes), `s` (seconds) and `ms` (milliseconds). They are case-sensitive.
- A value is one or more `<number><unit>` components with no whitespace inside or between them.
- Units must go from largest to smallest, and each may appear at most once. Units may be skipped. `1d2h`, `1h30m`, `2s500ms` and `3m5ms` are valid; `30m1h` and `1h1h` are not.
- A number is one or more ASCII digits (`0`-`9`) with an optional fractional part that has digits on both sides of the dot. `1.5h` is 90 minutes, while `.5h` and `1.h` are invalid. Any component may be fractional, and leading zeros are allowed.
- Signs, exponents, digit separators and non-ASCII digits are invalid.
- Numbers are not capped by the next larger unit: `90m` is 90 minutes and `1h90m` is 2 hours 30 minutes.
- A string that is only a number, including a fractional one, uses `default_unit`: `45` is 45 seconds by default and 45 minutes with `default_unit="m"`. A number without a unit is invalid when other components are present (`1h30`).
- Leading and trailing whitespace is stripped before parsing. Empty and whitespace-only strings are invalid.
- Conversion must be exact to the microsecond across the whole `timedelta` range, without floating-point precision loss. For example, `999999999d23h59m59s999.999ms` equals `timedelta.max`. Round results finer than a microsecond to the nearest microsecond.

Invalid strings fail with `click.BadParameter` and this message, where `value` is the original, unstripped input:

```text
{value!r} is not a valid duration.
```

For example, `'abc' is not a valid duration.` Values too large for `timedelta` fail the same way, however many digits they contain (even thousands). No other exception may escape.

### `timedelta` inputs

A `timedelta` input, including a negative one, is returned unchanged (the same object) if it is within the bounds.

### Bounds

`min` and `max` are inclusive and apply to both string and `timedelta` inputs. Violations fail with `click.BadParameter` and one of these messages:

```text
{value} is shorter than the minimum of {min}.
{value} is longer than the maximum of {max}.
```

In these messages, `{value}`, `{min}` and `{max}` are all durations in canonical form, not the original input:

- Non-zero components from largest to smallest, using `d`, `h`, `m`, `s` and `ms`, with integer numbers and no separators. 90 minutes is `1h30m`, and 59.5 seconds is `59s500ms`.
- Fractions of a millisecond are dropped, not rounded.
- Zero is `0s`, as is a positive duration shorter than one millisecond.
- A negative duration is `-` followed by the form of its absolute value, e.g. `-1m30s` for -90 seconds.

## Constraints

- Keep existing behaviour unchanged and existing tests passing.
- Do not rename or remove existing APIs.
- Do not add runtime dependencies.
- Follow the conventions of the existing parameter types, and add the new type to the documentation and changelog.

## Example

```python
from datetime import timedelta

import click

@click.command()
@click.option("--timeout", type=click.Duration(max=timedelta(hours=1)), default="1m30s")
def cli(timeout):
    click.echo(repr(timeout))
```

```console
$ cli --timeout 2m
datetime.timedelta(seconds=120)

$ cli --timeout 90m
Usage: cli [OPTIONS]
Try 'cli --help' for help.

Error: Invalid value for '--timeout': 1h30m is longer than the maximum of 1h.
```

# Hidden tests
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

Return ONLY JSON: {"fair": true|false, "gaps": ["..."]}