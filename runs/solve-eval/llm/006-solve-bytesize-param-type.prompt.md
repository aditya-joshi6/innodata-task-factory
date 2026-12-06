You are working in a git checkout of the Python library `click`. Implement the task below in the library source. The task statement is the complete specification.

You may run the existing test suite and write your own tests with this interpreter:
  PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider tests/
Do not modify or delete existing tests. Do not commit. Finish with a 3-line summary.

--- TASK STATEMENT ---
# Add a `ByteSize` parameter type for human-readable sizes

Command line tools often accept size limits, such as a maximum cache size or an upload limit. Users want to write these as `512M` or `1.5GiB`, but Click has no built-in type for this, so each author writes their own parser, with differing unit rules, rounding and error messages. Add a built-in `click.ByteSize` parameter type that converts these strings to an integer number of bytes.

## Requirements

### Public API

- Add the class `ByteSize(binary: bool = False)`, a subclass of `ParamType`, in `click.types`. Export it from `click` as well, so that `click.ByteSize is click.types.ByteSize`.
- Its `name` is the class attribute `"bytesize"`.
- The `binary` argument is stored as the public instance attribute `binary`.
- Do not override `get_metavar`. An option using the type shows the metavar `BYTESIZE` in help, e.g. `--limit BYTESIZE`.
- `to_info_dict()` returns the base keys (`param_type`, which is `"ByteSize"`, and `name`) plus `"binary"` with the bool value.

### String format

A valid string consists of, in order:

1. Optional surrounding whitespace.
2. A non-negative decimal number: ASCII digits with an optional fractional part. `1`, `007`, `1.5` and `.5` are valid. A decimal point must be followed by at least one digit, so `1.` and `.` are invalid.
3. Optional whitespace.
4. An optional unit from the table below, matched case-insensitively. Only ASCII letters are accepted.

Whitespace includes tabs and newlines. It is not allowed within the number or within the unit.

| Unit | `binary=False` | `binary=True` |
| --- | --- | --- |
| none, `B` | 1 | 1 |
| `K`, `KB` | 1000 | 1024 |
| `M`, `MB` | 1000**2 | 1024**2 |
| `G`, `GB` | 1000**3 | 1024**3 |
| `T`, `TB` | 1000**4 | 1024**4 |
| `KiB` | 1024 | 1024 |
| `MiB` | 1024**2 | 1024**2 |
| `GiB` | 1024**3 | 1024**3 |
| `TiB` | 1024**4 | 1024**4 |

No other units are supported. For example, `10Ki`, `10iB` and `10P` are invalid.

### Conversion

- The result is an `int`: the number multiplied by the unit's multiplier, truncated toward zero. `1.5K` is `1500`, `1.5KiB` is `1536`, `1.9` is `1`, and `0.0001K` is `0`.
- The calculation must be mathematically exact before truncation, for any number of digits that is accepted. It must not be affected by floating point error or limited decimal precision. For example, `1.001K` is `1001`, `2.01K` is `2010`, `9007199254740993` is unchanged, and `1234567890123456789012345678901K` is exactly that number times 1000.
- A value that is already an `int` (but not a `bool`) and is at least 0 is returned unchanged, regardless of `binary`.

### Errors

Every other input fails through the type's `fail` method, raising `click.BadParameter` with exactly this message:

```
{value!r} is not a valid byte size.
```

`value` is the original input, unmodified. For example, the string `" 10X "` is reported with its surrounding whitespace.

Invalid inputs include:

- Empty or whitespace-only strings, and units without a number (`K`).
- Signed numbers, such as `-1K` and `+1K`.
- Other number syntax, such as `1e3`, `1_000`, `1,5K`, `0x10`, `inf` and `nan`.
- Non-ASCII digits, and non-ASCII characters that case-fold or lowercase to a unit letter, such as the Kelvin sign (U+212A).
- Numbers with more digits than Python's `int()` accepts from a string (4300 by default). These must produce the error above, not an uncaught `ValueError`.
- Negative integers, `bool` values, and any other type, such as `float`, `bytes`, `list` or `tuple`.

On the command line, an invalid value exits with code 2, and the final line of output is, for example:

```
Error: Invalid value for '--limit': '10X' is not a valid byte size.
```

## Constraints

- Keep all existing behaviour unchanged and all existing tests passing.
- Do not rename or remove existing APIs.
- Do not add third-party dependencies.
- Follow the project's conventions for type annotations, translatable messages, API documentation and the changelog.

## Example

```python
import click

@click.command()
@click.option("--limit", type=click.ByteSize(binary=True), default="2K")
def cli(limit):
    click.echo(limit)
```

```console
$ cli
2048
$ cli --limit "1.5 gib"
1610612736
$ cli --limit 1K
1024
```

