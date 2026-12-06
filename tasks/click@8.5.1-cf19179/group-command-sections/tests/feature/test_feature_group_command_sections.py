import pytest

import click
import click.core


class DefinitionOrderGroup(click.Group):
    def list_commands(self, ctx):
        return list(self.commands)


def make_group(*commands, cls=click.Group):
    """Build a group from ``(name, attrs)`` pairs, with the name as help text."""
    group = cls("cli")

    for name, attrs in commands:
        group.add_command(click.Command(name, **{"help": f"Do {name}.", **attrs}))

    return group


def command_help(group, width=80):
    """Return only what ``format_commands`` writes."""
    ctx = click.Context(group, info_name="cli")
    formatter = click.HelpFormatter(width=width)
    group.format_commands(ctx, formatter)
    return formatter.getvalue()


def test_section_attribute():
    assert click.Command("a").section is None
    assert click.Command("a", section="Admin").section == "Admin"
    assert click.Group("a", section="Admin").section == "Admin"


def test_decorators_full_help_page(runner):
    @click.group(epilog="The end.")
    def cli():
        pass

    @cli.command(section="Management Commands")
    def image():
        """Manage images."""

    @cli.group(section="Management Commands")
    def volume():
        """Manage volumes."""

    @cli.command()
    def run():
        """Run a container."""

    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert result.output == (
        "Usage: cli [OPTIONS] COMMAND [ARGS]...\n"
        "\n"
        "Options:\n"
        "  --help  Show this message and exit.\n"
        "\n"
        "Commands:\n"
        "  run  Run a container.\n"
        "\n"
        "Management Commands:\n"
        "  image   Manage images.\n"
        "  volume  Manage volumes.\n"
        "\n"
        "  The end.\n"
    )


@pytest.mark.parametrize(
    ("cls", "expect"),
    [
        # Sorted by name: a, b, c, d, e.
        (
            click.Group,
            "Commands:\n  c  Do c.\n\n"
            "Alpha:\n  a  Do a.\n  d  Do d.\n\n"
            "Zeta:\n  b  Do b.\n  e  Do e.\n",
        ),
        # Definition order: e, d, c, b, a.
        (
            DefinitionOrderGroup,
            "Commands:\n  c  Do c.\n\n"
            "Zeta:\n  e  Do e.\n  b  Do b.\n\n"
            "Alpha:\n  d  Do d.\n  a  Do a.\n",
        ),
    ],
)
def test_order_follows_list_commands(cls, expect):
    group = make_group(
        ("e", {"section": "Zeta"}),
        ("d", {"section": "Alpha"}),
        ("c", {}),
        ("b", {"section": "Zeta"}),
        ("a", {"section": "Alpha"}),
        cls=cls,
    )
    assert command_help(group) == expect


def test_commands_section_merges_with_default():
    group = make_group(
        ("a", {"section": "Commands"}),
        ("b", {"section": "Other"}),
        ("c", {}),
        ("d", {"section": "Commands"}),
    )
    assert command_help(group) == (
        "Commands:\n  a  Do a.\n  c  Do c.\n  d  Do d.\n\nOther:\n  b  Do b.\n"
    )


def test_only_default_sections_match_plain_output():
    plain = make_group(("a", {}), ("long-name", {}))
    explicit = make_group(("a", {"section": "Commands"}), ("long-name", {}))
    expect = "Commands:\n  a          Do a.\n  long-name  Do long-name.\n"
    assert command_help(plain) == expect
    assert command_help(explicit) == expect


def test_no_default_heading_if_all_custom():
    group = make_group(("a", {"section": "One"}), ("b", {"section": "Two"}))
    assert command_help(group) == "One:\n  a  Do a.\n\nTwo:\n  b  Do b.\n"


def test_hidden_commands_do_not_affect_sections():
    group = make_group(
        # Does not write a heading, nor decide the position of "Two".
        ("a", {"section": "Two", "hidden": True}),
        ("b", {"section": "One"}),
        ("c", {"section": "Two"}),
        ("d", {"section": "Secret", "hidden": True}),
        ("e", {"hidden": True}),
    )
    assert command_help(group) == "One:\n  b  Do b.\n\nTwo:\n  c  Do c.\n"

    all_hidden = make_group(("a", {"section": "One", "hidden": True}))
    assert command_help(all_hidden) == ""


def test_section_name_is_used_exactly():
    """Names are not normalized, so only exactly equal names are merged."""
    group = make_group(
        ("a", {"section": "commands"}),
        ("b", {"section": "Commands "}),
        ("c", {"section": ""}),
        ("d", {}),
    )
    assert command_help(group) == (
        "Commands:\n  d  Do d.\n\n"
        "commands:\n  a  Do a.\n\n"
        "Commands :\n  b  Do b.\n\n"
        ":\n  c  Do c.\n"
    )


def test_only_default_heading_is_translated(monkeypatch):
    monkeypatch.setattr(click.core, "_", lambda message: f"<{message}>")
    group = make_group(
        ("a", {}), ("b", {"section": "Commands"}), ("c", {"section": "Options"})
    )
    assert command_help(group) == (
        "<Commands>:\n  a  Do a.\n  b  Do b.\n\nOptions:\n  c  Do c.\n"
    )


def test_widths_per_section_but_shared_short_help_limit():
    limits = {}

    class RecordingCommand(click.Command):
        def get_short_help_str(self, limit=45):
            limits[self.name] = limit
            return super().get_short_help_str(limit)

    group = click.Group("cli")
    text = "one two three four five six seven"
    group.add_command(RecordingCommand("a", help=text))
    group.add_command(RecordingCommand("long-command", help=text, section="Other"))
    # A longer hidden name is not part of the limit.
    group.add_command(
        RecordingCommand("very-long-hidden-command", section="Other", hidden=True)
    )

    # The limit is 40 - 6 - len("long-command") for both sections, although the
    # text would fit next to "a".
    assert command_help(group, width=40) == (
        "Commands:\n"
        "  a  one two three four...\n"
        "\n"
        "Other:\n"
        "  long-command  one two three four...\n"
    )
    assert limits == {"a": 22, "long-command": 22}


def test_command_collection_groups_across_sources():
    first = make_group(("a", {"section": "Shared"}), ("d", {}))
    second = make_group(("b", {}), ("c", {"section": "Shared"}))
    collection = click.CommandCollection("cli", sources=[first, second])
    assert command_help(collection) == (
        "Commands:\n  b  Do b.\n  d  Do d.\n\nShared:\n  a  Do a.\n  c  Do c.\n"
    )


def test_info_dict_unchanged():
    def info(section):
        group = click.Group(
            "cli",
            commands=[click.Command("a", section=section)],
            section=section,
        )
        return group.to_info_dict(click.Context(group))

    result = info("Admin")
    assert result == info(None)
    keys = {"name", "params", "help", "epilog", "short_help", "hidden", "deprecated"}
    assert set(result["commands"]["a"]) == keys
    assert set(result) == keys | {"commands", "chain"}
