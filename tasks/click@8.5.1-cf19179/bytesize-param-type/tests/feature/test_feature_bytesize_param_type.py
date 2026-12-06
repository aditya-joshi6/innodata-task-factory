import pytest

import click
import click.types


def test_exported():
    assert click.ByteSize is click.types.ByteSize
    assert issubclass(click.ByteSize, click.ParamType)
    assert click.ByteSize.name == "bytesize"
    assert click.ByteSize().binary is False


@pytest.mark.parametrize("binary", [False, True])
@pytest.mark.parametrize(
    ("unit", "decimal", "binary_multiplier"),
    [
        ("", 1, 1),
        ("B", 1, 1),
        ("K", 1000, 1024),
        ("KB", 1000, 1024),
        ("M", 1000**2, 1024**2),
        ("MB", 1000**2, 1024**2),
        ("G", 1000**3, 1024**3),
        ("GB", 1000**3, 1024**3),
        ("T", 1000**4, 1024**4),
        ("TB", 1000**4, 1024**4),
        ("KiB", 1024, 1024),
        ("MiB", 1024**2, 1024**2),
        ("GiB", 1024**3, 1024**3),
        ("TiB", 1024**4, 1024**4),
    ],
)
def test_units(unit, decimal, binary_multiplier, binary):
    size = click.ByteSize(binary=binary)
    expected = 3 * (binary_multiplier if binary else decimal)

    for variant in (unit, unit.lower(), unit.upper(), unit.swapcase()):
        assert size.convert(f"3{variant}", None, None) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("0", 0),
        ("007", 7),
        (".5K", 500),
        ("1.5K", 1500),
        ("1.5KiB", 1536),
        ("0.0001K", 0),
        ("1.9", 1),
        ("1.9999K", 1999),
    ],
)
def test_fraction_truncates(value, expected):
    result = click.ByteSize().convert(value, None, None)
    assert result == expected
    assert type(result) is int


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        # As floats, these products land just below the expected integer.
        ("1.001K", 1001),
        ("2.01K", 2010),
        # Too many digits for a float, or for the default decimal context.
        ("9007199254740993", 9007199254740993),
        ("1234567890123456789012345678901K", 1234567890123456789012345678901000),
        ("0.99999999999999999999999999999999", 0),
    ],
)
def test_conversion_is_exact(value, expected):
    assert click.ByteSize().convert(value, None, None) == expected


@pytest.mark.parametrize("value", ["  2K", "2K  ", "2 K", "\t2 \t K\n"])
def test_whitespace(value):
    assert click.ByteSize().convert(value, None, None) == 2000


@pytest.mark.parametrize("value", [0, 1, 5000, 10**30])
def test_int_unchanged(value):
    assert click.ByteSize(binary=True).convert(value, None, None) is value


@pytest.mark.parametrize(
    "value",
    [
        "",
        " ",
        ".",
        "1.",
        "K",
        ".K",
        "10X",
        "10Ki",
        "10iB",
        "10BB",
        "10P",
        "10KBs",
        "10K B",
        "1 0K",
        "1.2.3K",
        "-1",
        "-1K",
        "+1K",
        "1e3",
        "1_000",
        "1,5K",
        "0x10",
        "inf",
        "nan",
        # Not ASCII: an Arabic-Indic digit, and the Kelvin sign.
        "١K",
        "1K",
        # More digits than int() accepts.
        pytest.param("1" * 5000 + "K", id="too many digits"),
        " 10X ",
        -1,
        True,
        False,
        1.5,
        b"1K",
        ["1K"],
        ("1K",),
    ],
)
def test_invalid(value):
    with pytest.raises(click.BadParameter) as exc_info:
        click.ByteSize().convert(value, None, None)

    assert exc_info.value.message == f"{value!r} is not a valid byte size."


@pytest.mark.parametrize("value", ["10X", "-1K"])
def test_cli_error(runner, value):
    @click.command()
    @click.option("--limit", type=click.ByteSize())
    def cli(limit):
        click.echo(limit)

    result = runner.invoke(cli, ["--limit", value])
    assert result.exit_code == 2
    assert result.output.splitlines()[-1] == (
        f"Error: Invalid value for '--limit': {value!r} is not a valid byte size."
    )


@pytest.mark.parametrize(
    ("args", "expected"),
    [([], "2048"), (["--limit", "1.5 gib"], "1610612736"), (["--limit=1K"], "1024")],
)
def test_cli_value_and_default(runner, args, expected):
    @click.command()
    @click.option("--limit", type=click.ByteSize(binary=True), default="2K")
    def cli(limit):
        click.echo(repr(limit))

    result = runner.invoke(cli, args)
    assert result.exit_code == 0
    assert result.output == f"{expected}\n"


def test_help_metavar(runner):
    @click.command()
    @click.option("--limit", type=click.ByteSize())
    def cli(limit):
        pass

    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "--limit BYTESIZE" in result.output
    assert "get_metavar" not in vars(click.ByteSize)


@pytest.mark.parametrize("binary", [False, True])
def test_info_dict(binary):
    assert click.ByteSize(binary=binary).to_info_dict() == {
        "param_type": "ByteSize",
        "name": "bytesize",
        "binary": binary,
    }
