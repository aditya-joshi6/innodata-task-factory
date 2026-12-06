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
