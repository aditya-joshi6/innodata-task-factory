```json
[
  {
    "id": "bytesize-param-type",
    "title": "Add a ByteSize parameter type that parses human-readable sizes like 10K or 1.5GiB",
    "category": "param-type",
    "summary": "CLI authors often accept size limits such as cache sizes or upload limits, and each one writes its own parser for strings like '512M' or '2GiB'. Add a built-in `click.ByteSize` type that converts these strings to an integer number of bytes, with an optional binary mode for the unsuffixed-SI units.",
    "rules": [
      "`click.ByteSize(binary=False)` is a ParamType with `name = \"bytesize\"`, exported from `click` and `click.types`.",
      "An input string is: optional surrounding whitespace, a non-negative decimal number (digits with an optional fractional part, e.g. '1', '1.5', '.5'), optional whitespace, then an optional unit. Unit matching is case-insensitive.",
      "Units and multipliers with binary=False: no unit or 'B' -> 1; 'K'/'KB' -> 1000; 'M'/'MB' -> 1000**2; 'G'/'GB' -> 1000**3; 'T'/'TB' -> 1000**4; 'KiB' -> 1024; 'MiB' -> 1024**2; 'GiB' -> 1024**3; 'TiB' -> 1024**4.",
      "With binary=True, 'K'/'KB', 'M'/'MB', 'G'/'GB', 'T'/'TB' use powers of 1024 instead of 1000. The 'iB' units are always powers of 1024. 'B' and no unit are always 1.",
      "The result is `int(number * multiplier)`, truncated toward zero: '1.5K' -> 1500, '1.5KiB' -> 1536, '0.0001K' -> 0.",
      "If the value is already an `int` (not a bool), it is returned unchanged when >= 0. A negative int fails with the same error as an invalid string.",
      "Any other input fails via `self.fail` with the message `{value!r} is not a valid byte size.`, e.g. `'10X' is not a valid byte size.`. Negative numbers such as '-1K' are invalid. The full CLI error is `Error: Invalid value for '--limit': '10X' is not a valid byte size.`.",
      "`get_metavar` is not overridden, so an option using the type renders the metavar `BYTESIZE` in help.",
      "`to_info_dict()` adds the key `\"binary\"` with the bool value, in addition to the base keys (`param_type`, `name`)."
    ],
    "public_api": [
      "class click.ByteSize(ParamType[int, str | int]): __init__(self, binary: bool = False)"
    ],
    "symbols": ["ByteSize"],
    "files": ["src/click/types.py", "src/click/__init__.py"],
    "test_plan": [
      "Parametrized conversions with binary=False: '0'->0, '512'->512, '1B'->1, '10k'->10000, '10KB'->10000, '2M'->2000000, '1G'->1000000000, '1t'->10**12, '1KiB'->1024, '3mib'->3145728.",
      "Fractional and whitespace handling: '1.5K'->1500, ' 1.5 KiB '->1536, '.5M'->500000, '0.0001K'->0.",
      "binary=True: '1K'->1024, '1MB'->1048576, '1GiB'->1073741824, '7'->7.",
      "Invalid inputs '10X', '', 'K', '-1K', '1..5M' and '1 2K' each produce exit code 2 and the exact error `Invalid value for '--limit': '<value>' is not a valid byte size.`",
      "Passing an int default `default=2048` returns 2048 unchanged. A default of -1 fails on use.",
      "Help output for `@click.option('--limit', type=click.ByteSize())` shows `--limit BYTESIZE`.",
      "`click.ByteSize(binary=True).to_info_dict()` equals `{'param_type': 'ByteSize', 'name': 'bytesize', 'binary': True}`."
    ],
    "difficulty": "easy"
  },
  {
    "id": "key-value-param-type",
    "title": "Add a KeyValue parameter type that parses KEY=VALUE pairs into tuples",
    "category": "param-type",
    "summary": "Options like `--label env=prod` or `--set retries=3` are very common, and authors split and validate them by hand in callbacks. Add `click.KeyValue`, which splits a string on the first separator into a `(key, value)` tuple and optionally converts the value with another type.",
    "rules": [
      "`click.KeyValue(value_type=None, separator='=')` is a ParamType with `name = \"key_value\"`, exported from `click` and `click.types`.",
      "`value_type` is passed through `convert_type`, so it accepts a ParamType, a Python type such as `int`, or None. None means string (`STRING`).",
      "Construction with an empty `separator` raises `ValueError(\"'separator' must be a non-empty string.\")`.",
      "Conversion splits a string on the FIRST occurrence of `separator`: 'a=b=c' -> ('a', 'b=c'). The key is not stripped or otherwise modified.",
      "A string without the separator fails with `{value!r} is not a valid KEY{separator}VALUE pair.`, e.g. `'abc' is not a valid KEY=VALUE pair.`.",
      "An empty key ('=x') fails with `Key must not be empty in {value!r}.`, e.g. `Key must not be empty in '=x'.`.",
      "An empty value ('a=') is allowed and is passed to value_type as ''. With the default string type, 'a=' -> ('a', '').",
      "The value part is converted with `value_type.convert(value_part, param, ctx)`. Its errors propagate unchanged, e.g. `--set n=x` with value_type=int fails with `Invalid value for '--set': 'x' is not a valid integer.`.",
      "A 2-tuple input (e.g. from a default) is returned as `(key, value_type.convert(value, param, ctx))` without splitting.",
      "`get_metavar` returns `KEY{separator}VALUE`, e.g. `KEY=VALUE` or `KEY:VALUE`.",
      "With `multiple=True` the parameter receives a tuple of (key, value) tuples, so `dict(values)` works and the last duplicate key wins."
    ],
    "public_api": [
      "class click.KeyValue(ParamType[tuple[str, Any], str | tuple[str, Any]]): __init__(self, value_type: ParamType | type | None = None, separator: str = '=')"
    ],
    "symbols": ["KeyValue"],
    "files": ["src/click/types.py", "src/click/__init__.py"],
    "test_plan": [
      "'env=prod' -> ('env', 'prod'), and 'a=b=c' -> ('a', 'b=c').",
      "`value_type=int`: 'n=3' -> ('n', 3). 'n=x' exits 2 with the integer error text.",
      "A missing separator yields exactly `Invalid value for '--set': 'abc' is not a valid KEY=VALUE pair.`",
      "An empty key yields exactly `Invalid value for '--set': Key must not be empty in '=x'.`",
      "'a=' -> ('a', '').",
      "With `separator=':'`, 'host:80' -> ('host', '80'), help shows the `KEY:VALUE` metavar, and 'host=80' fails with `... is not a valid KEY:VALUE pair.`",
      "`multiple=True` with `-s a=1 -s b=2 -s a=3` gives `dict(...) == {'a': '3', 'b': '2'}`.",
      "`KeyValue(separator='')` raises ValueError with the exact message.",
      "A default of `('k', '5')` with value_type=int yields ('k', 5)."
    ],
    "difficulty": "easy"
  },
  {
    "id": "option-exclusive-with",
    "title": "Declare mutually exclusive options with Option(exclusive_with=...)",
    "category": "option-semantics",
    "summary": "Many CLIs have options that must not be combined, such as `--json` and `--yaml`, or `--quiet` and `--verbose`, and authors check this manually inside the callback. Add an `exclusive_with` argument on Option that makes Click reject explicit use of conflicting parameters with a consistent usage error.",
    "rules": [
      "`Option(..., exclusive_with: str | Sequence[str] | None = None)`. A single string is treated as a one-item list. Values are parameter *names* (Python identifiers such as 'yaml'), not option flags. Stored as `Option.exclusive_with: tuple[str, ...]` (empty tuple when None).",
      "A parameter counts as 'explicitly provided' when `ctx.get_parameter_source(name)` is `ParameterSource.COMMANDLINE` or `ParameterSource.ENVIRONMENT`. Values from DEFAULT, DEFAULT_MAP and PROMPT never conflict.",
      "The check runs in `Command.parse_args` after all parameters are processed and before `ctx.args` is finalized, so the command callback is never invoked on conflict.",
      "The relation is symmetric: declaring `exclusive_with='yaml'` on `--json` alone also rejects `--yaml --json`.",
      "Options are visited in the command's parameter declaration order, and for each option its `exclusive_with` names in the given order. The first conflicting pair found is reported.",
      "The error is a `UsageError` with the message `Option '{a}' cannot be used together with '{b}'.`. Here {a} is the first entry of `opts` of the option declaring `exclusive_with`, and {b} is the first entry of `opts` of the other parameter (for an Argument, its `human_readable_name`). Example: `Error: Option '--json' cannot be used together with '--yaml'.` with exit code 2.",
      "Names that do not match any parameter of the command are silently ignored.",
      "When `ctx.resilient_parsing` is True, no exclusivity check is performed.",
      "Passing a flag explicitly counts even when its value equals the default, e.g. `--no-json` is explicit.",
      "`Option.to_info_dict()` output is unchanged."
    ],
    "public_api": [
      "Option(..., exclusive_with: str | collections.abc.Sequence[str] | None = None)",
      "Option.exclusive_with: tuple[str, ...]"
    ],
    "symbols": ["exclusive_with"],
    "files": ["src/click/core.py"],
    "test_plan": [
      "`--json --yaml` with `exclusive_with='yaml'` on --json exits 2 with `Error: Option '--json' cannot be used together with '--yaml'.`; the callback is not called.",
      "Reverse order `--yaml --json` gives the same message (declaring side first).",
      "Only `--json`, or only `--yaml`, succeeds.",
      "A conflict via environment variable: `--json` plus `auto_envvar_prefix` env var for yaml also errors.",
      "A default_map value for yaml plus `--json` on the command line does not error.",
      "A list `exclusive_with=['yaml', 'toml']` with `--json --toml` reports '--toml'.",
      "An unknown name in exclusive_with is ignored and the command succeeds.",
      "Shell completion (resilient parsing) with both options on the line does not raise.",
      "`Option(['--json'], exclusive_with='yaml').exclusive_with == ('yaml',)`."
    ],
    "difficulty": "medium"
  },
  {
    "id": "option-multiple-separator",
    "title": "Split each value of a multiple option on a separator, e.g. --tag a,b --tag c",
    "category": "option-semantics",
    "summary": "Users expect `--tag a,b,c` to work alongside `--tag a --tag b`, but Click only supports the repeated form. Add `separator` to `Option` so that each command-line or environment occurrence of a `multiple=True` option is split into several values before type conversion.",
    "rules": [
      "`Option(..., separator: str | None = None)`, stored as `Option.separator`.",
      "If `separator` is not None and `multiple` is False, construction raises `TypeError(\"'separator' requires 'multiple=True'.\")`.",
      "If `separator == ''`, construction raises `TypeError(\"'separator' must be a non-empty string.\")`.",
      "If `separator` is set and `nargs != 1`, construction raises `TypeError(\"'separator' cannot be used with 'nargs' > 1.\")`.",
      "Values whose source is `ParameterSource.COMMANDLINE` or `ParameterSource.ENVIRONMENT` are split: each raw string is split with `str.split(separator)`, each piece is stripped of surrounding whitespace, and empty pieces are dropped. Order is preserved: `--tag a,b --tag c` -> ('a', 'b', 'c').",
      "For environment values, the existing `type.split_envvar_value` splitting (whitespace by default) happens first, then each piece is split on the separator.",
      "Values from `default`, `default_map` and prompts are NOT split.",
      "Each resulting piece is converted individually with the option's type, so `type=int` with `--n 1,2` -> (1, 2), and `--n 1,x` fails with `Invalid value for '--n': 'x' is not a valid integer.`.",
      "If all pieces are empty (e.g. `--tag ,`) that occurrence contributes no values. If no values remain at all, the result is an empty tuple and `required=True` then raises the normal missing-option error.",
      "`Option.to_info_dict()` output is unchanged."
    ],
    "public_api": [
      "Option(..., separator: str | None = None)",
      "Option.separator: str | None"
    ],
    "symbols": ["separator"],
    "files": ["src/click/core.py"],
    "test_plan": [
      "`--tag a,b --tag c` -> ('a', 'b', 'c').",
      "Whitespace and empties: `--tag ' a , ,b '` -> ('a', 'b').",
      "`type=int`: `--n 1,2` -> (1, 2). `--n 1,x` exits 2 with the integer error.",
      "Envvar `TAGS='a,b c'` with `envvar='TAGS'` -> ('a', 'b', 'c').",
      "`default=['x,y']` is not split -> ('x,y',).",
      "`separator=';'` splits on semicolons only: `--tag a,b;c` -> ('a,b', 'c').",
      "`Option(['--t'], separator=',')` without multiple raises TypeError with the exact message.",
      "Empty separator and `nargs=2` each raise TypeError with their exact messages.",
      "`required=True` with `--tag ,` exits 2 with `Missing option '--tag'.`"
    ],
    "difficulty": "medium"
  },
  {
    "id": "command-examples-section",
    "title": "Render an Examples section in command help via Command(examples=...)",
    "category": "help-and-usage",
    "summary": "Users learn CLIs fastest from examples, but Click authors must hand-format them in the docstring or epilog, where rewrapping mangles them. Add an `examples` argument to Command that renders a dedicated, unwrapped `Examples` section in the help page.",
    "rules": [
      "`Command(..., examples: Sequence[str | tuple[str, str]] | None = None)`, stored as `Command.examples: list[str | tuple[str, str]]` (empty list when None). It is accepted by `@click.command` and `@click.group` through the existing attrs passthrough.",
      "New method `Command.format_examples(ctx, formatter)` writes nothing when `examples` is empty. Otherwise it writes the section heading `Examples:` using `formatter.section('Examples')`.",
      "A string example is written as one line: the section indent, then `$ `, then the string verbatim. It is never wrapped, even past the terminal width.",
      "A tuple `(description, command)` is written as two lines: the description at the section indent, then `$ command` indented 2 further spaces. Neither line is wrapped.",
      "No blank lines are written between examples.",
      "`Command.format_help` calls `format_examples` after `format_options` and before `format_epilog`. For a Group, the section therefore appears after `Commands:`.",
      "Expected help for `@click.command(examples=['cli --name x', ('Greet Bob:', 'cli --name Bob')])` named `cli` with only --help ends with: `Options:\\n  --help  Show this message and exit.\\n\\nExamples:\\n  $ cli --name x\\n  Greet Bob:\\n    $ cli --name Bob\\n`.",
      "With an epilog, a blank line separates the Examples section from the epilog, consistent with other sections.",
      "`Command.to_info_dict()` output is unchanged."
    ],
    "public_api": [
      "Command(..., examples: collections.abc.Sequence[str | tuple[str, str]] | None = None)",
      "Command.examples: list[str | tuple[str, str]]",
      "Command.format_examples(self, ctx: Context, formatter: HelpFormatter) -> None"
    ],
    "symbols": ["examples", "format_examples"],
    "files": ["src/click/core.py"],
    "test_plan": [
      "The exact help output for the documented string + tuple example matches.",
      "No examples (None or []) -> help output identical to before, with no 'Examples' text.",
      "A very long example command line (200 chars) with `terminal_width=40` is printed on a single line.",
      "Group with subcommands: 'Examples:' appears after the 'Commands:' section.",
      "With an epilog, the order is Options, Examples, epilog, with a blank line before the epilog.",
      "`Command('x', examples=('a',)).examples == ['a']` (stored as a list).",
      "`to_info_dict()` of a command with examples has no 'examples' key."
    ],
    "difficulty": "easy"
  },
  {
    "id": "group-command-sections",
    "title": "Group subcommands under custom help headings with Command(section=...)",
    "category": "help-and-usage",
    "summary": "Large CLIs with dozens of subcommands become hard to scan as one flat 'Commands' list. Add a `section` attribute to Command so a Group's help page lists subcommands under named headings, such as 'Management Commands', in a deterministic order.",
    "rules": [
      "`Command(..., section: str | None = None)`, stored as `Command.section`. It is accepted by `@group.command(section=...)` via attrs.",
      "`Group.format_commands` collects visible (non-hidden) commands in `list_commands(ctx)` order, as today.",
      "Commands whose `section` is None or equals 'Commands' are listed under the existing `Commands` heading, which is written first.",
      "Every other distinct section name gets its own heading, exactly the section string, written in order of first appearance among the listed commands. Within a section, commands keep `list_commands` order.",
      "A heading is only written if it has at least one visible command. If every command has a custom section, no `Commands` heading appears.",
      "Each section is rendered with `formatter.section(name)` and its own `formatter.write_dl(rows)`, so column widths are computed per section. The short-help limit calculation is unchanged and computed once over all visible commands.",
      "If no command has a custom section, help output is byte-for-byte identical to 8.5.1.",
      "`Command.to_info_dict()` and `Group.to_info_dict()` output is unchanged."
    ],
    "public_api": [
      "Command(..., section: str | None = None)",
      "Command.section: str | None"
    ],
    "symbols": ["section"],
    "files": ["src/click/core.py"],
    "test_plan": [
      "Group with `init` (no section), `start` and `stop` (section='Service'): help shows 'Commands:' with init, then 'Service:' with start and stop.",
      "The order of custom sections follows the first alphabetical command in each: commands a(section='Z'), b(section='A') -> 'Z:' heading before 'A:'.",
      "All commands sectioned -> no 'Commands:' heading.",
      "section='Commands' merges into the default heading.",
      "A hidden command is the only member of a section -> that heading is not shown.",
      "A group without any sections has output identical to an unsectioned group (compare to a fixture string).",
      "`CommandCollection` with sectioned commands from sources also groups by section."
    ],
    "difficulty": "medium"
  },
  {
    "id": "command-aliases",
    "title": "Support subcommand aliases with Command(aliases=[...])",
    "category": "command-structure",
    "summary": "CLIs commonly offer short aliases such as `rm` for `remove`, but Click only documents a recipe that requires subclassing Group. Add an `aliases` argument to Command that Groups honor when resolving subcommands and show in the commands list of the help page.",
    "rules": [
      "`Command(..., aliases: Sequence[str] | None = None)`, stored as `Command.aliases: tuple[str, ...]` (empty tuple when None). It is accepted via `@group.command(aliases=[...])`.",
      "`Group.get_command(ctx, cmd_name)` first looks up `cmd_name` among registered command names. If not found, it returns the registered command whose `aliases` contains `cmd_name`. Real command names always take precedence over aliases.",
      "If two registered commands declare the same alias, the one added last wins.",
      "Aliases are read from the command objects at lookup time, so adding/removing commands via `add_command` or `commands` dict updates aliases automatically.",
      "`Group.list_commands` is unchanged (primary names only). Aliases are not offered by shell completion.",
      "When invoked via an alias, `ctx.info_name` is the primary command name (`resolve_command` already returns `cmd.name`), so `cli rm --help` shows `Usage: cli remove [OPTIONS]`.",
      "In the group's help `Commands` list, a command with aliases is shown as `name (alias1, alias2)` in the left column, aliases in declaration order. Hidden commands remain hidden.",
      "`NoSuchCommand` suggestions are unchanged (computed from primary names).",
      "Token normalization (`token_normalize_func`) applies to alias lookup the same way it applies to names, because it runs before `get_command`.",
      "`to_info_dict()` output is unchanged."
    ],
    "public_api": [
      "Command(..., aliases: collections.abc.Sequence[str] | None = None)",
      "Command.aliases: tuple[str, ...]"
    ],
    "symbols": ["aliases"],
    "files": ["src/click/core.py"],
    "test_plan": [
      "`cli rm x` runs the `remove` command declared with `aliases=['rm', 'del']`.",
      "`cli rm --help` usage line says `Usage: cli remove`.",
      "Group help shows `remove (rm, del)` in the Commands list with its short help.",
      "A command named `rm` and another command aliasing `rm` -> `cli rm` runs the command named `rm`.",
      "Two commands both aliasing `x` -> the last added wins.",
      "`list_commands` returns only primary names, and completion for `cli r` offers only `remove`.",
      "Alias in chain mode: `cli rm a ls` resolves both commands.",
      "Unknown name still yields `No such command 'zz'.` exit code 2."
    ],
    "difficulty": "medium"
  },
  {
    "id": "group-prefix-matching",
    "title": "Resolve unambiguous subcommand prefixes with Group(allow_prefix_match=True)",
    "category": "command-structure",
    "summary": "Tools like hg and many internal CLIs let users type `cli stat` for `cli status`. Add an opt-in `allow_prefix_match` flag on Group that resolves a subcommand by a unique prefix and reports a clear error when the prefix is ambiguous.",
    "rules": [
      "`Group(..., allow_prefix_match: bool = False)`, stored as `Group.allow_prefix_match`. It is accepted by `@click.group(allow_prefix_match=True)`. Subgroups do NOT inherit it.",
      "Matching happens in `Group.resolve_command` only after the exact lookup (including the existing token normalization) fails, and only when `allow_prefix_match` is True and the (normalized) name is non-empty.",
      "Candidates are names from `self.list_commands(ctx)` whose command is not hidden and whose name starts with the (normalized) typed name. Hidden commands are only reachable by exact name.",
      "Exactly one candidate -> that command is used. `ctx.info_name` of the subcommand is the full command name, so usage shows `Usage: cli status`.",
      "Two or more candidates -> `ctx.fail(...)` with the message `Ambiguous command {name!r}: could be {list}.` where {list} is the sorted candidates each formatted with repr and joined by ', '. Example: `Error: Ambiguous command 'st': could be 'start', 'status'.` with exit code 2.",
      "Zero candidates -> the existing `No such command` error unchanged.",
      "With `ctx.resilient_parsing` True, an ambiguous prefix behaves like an unknown command (returns no command, no error).",
      "Works in chain mode for every chained subcommand.",
      "Shell completion candidates are unchanged."
    ],
    "public_api": [
      "Group(..., allow_prefix_match: bool = False)",
      "Group.allow_prefix_match: bool"
    ],
    "symbols": ["allow_prefix_match"],
    "files": ["src/click/core.py"],
    "test_plan": [
      "Commands start/status/stop: `cli stat` runs status, and its `--help` shows `Usage: cli status`.",
      "`cli st` exits 2 with exactly `Error: Ambiguous command 'st': could be 'start', 'status', 'stop'.`",
      "`cli stop` exact match works even though it is also a prefix candidate for others.",
      "Default (flag off): `cli stat` -> `No such command 'stat'.`",
      "Hidden command `stash`: `cli stas` -> No such command; `cli stash` runs.",
      "Chain group: `cli sta sto` with start/stop -> runs start then stop.",
      "Subgroup created by `@cli.group()` does not prefix match unless set.",
      "Combined with `token_normalize_func=str.lower`: `cli STAT` resolves to status."
    ],
    "difficulty": "medium"
  },
  {
    "id": "default-map-key-normalization",
    "title": "Match default_map keys written with dashes or underscores via Context(normalize_default_map_keys=True)",
    "category": "context-and-defaults",
    "summary": "Config files (TOML/YAML) commonly spell keys as `dry-run` while Click parameter names are `dry_run`, and command names are `run-tests` while authors may store them as `run_tests`. Add an opt-in Context setting so default_map lookups accept either spelling.",
    "rules": [
      "`Context(..., normalize_default_map_keys: bool | None = None)`. When None it inherits the parent's value, or False at the root. Stored as `Context.normalize_default_map_keys: bool`. It is settable via `context_settings`.",
      "In `Context.lookup_default(name, call)`, when the setting is True: if `name` is a key in `default_map`, use it. Otherwise, if `name.replace('_', '-')` is a key, use that value. An exact key wins when both exist.",
      "When a child Context derives its `default_map` from `parent.default_map` using `info_name`, with the setting True on the child: try `info_name`, then `info_name.replace('-', '_')`, then `info_name.replace('_', '-')`. The first present key is used.",
      "The effective setting for the child derivation is the child's resolved value (explicit or inherited).",
      "When the setting is False, behaviour is identical to 8.5.1.",
      "A value found through a normalized key reports `ParameterSource.DEFAULT_MAP` from `ctx.get_parameter_source(name)`.",
      "Callable values found via a normalized key are invoked exactly as for exact keys (respecting `call`).",
      "Environment variable resolution is not affected."
    ],
    "public_api": [
      "Context(..., normalize_default_map_keys: bool | None = None)",
      "Context.normalize_default_map_keys: bool"
    ],
    "symbols": ["normalize_default_map_keys"],
    "files": ["src/click/core.py"],
    "test_plan": [
      "`default_map={'dry-run': True}` with option `--dry-run` (name dry_run) and the setting on -> value True, source DEFAULT_MAP.",
      "The same without the setting -> default False.",
      "Both 'dry_run': 1 and 'dry-run': 2 present -> 1 (exact wins).",
      "Group with subcommand `run-tests` and `default_map={'run_tests': {'count': 5}}` with the setting on the root -> subcommand's count is 5.",
      "Subcommand `run_tests` (explicit name) with default_map key 'run-tests' -> found.",
      "The setting set on the root via `context_settings` is inherited by the subcommand context; `ctx.normalize_default_map_keys` is True in the subcommand.",
      "A subcommand that sets `context_settings={'normalize_default_map_keys': False}` while the root is True does not find dashed keys.",
      "A command-line value still overrides a normalized default_map value."
    ],
    "difficulty": "medium"
  },
  {
    "id": "result-check-exit-code",
    "title": "Add Result.check() to assert an exit code with a helpful failure message",
    "category": "testing-utilities",
    "summary": "Tests commonly write `assert result.exit_code == 0`, which on failure shows only two numbers and hides the output and the swallowed exception. Add `Result.check()` which asserts the expected exit code and, on mismatch, raises an AssertionError containing the output and any traceback.",
    "rules": [
      "`Result.check(self, exit_code: int = 0) -> Result`. It returns `self` when `self.exit_code == exit_code`, enabling `runner.invoke(cli).check().output`.",
      "On mismatch it raises `AssertionError(message)`.",
      "The message starts with `Expected exit code {exit_code}, got {self.exit_code}.`",
      "It then appends `\\n\\nOutput:\\n` followed by `self.output` exactly as captured (no stripping).",
      "If `self.exc_info` is not None and `self.exception` is not a `SystemExit`, it then appends `\\n\\nTraceback:\\n` followed by `''.join(traceback.format_exception(*self.exc_info))`.",
      "No other text is added. Exact full message for a command that echoes 'boom' then calls `ctx.exit(3)`, checked with default: `Expected exit code 0, got 3.\\n\\nOutput:\\nboom\\n`.",
      "`check()` never raises anything other than AssertionError and does not modify the Result."
    ],
    "public_api": [
      "Result.check(self, exit_code: int = 0) -> Result"
    ],
    "symbols": ["check"],
    "files": ["src/click/testing.py"],
    "test_plan": [
      "A successful invoke: `result.check() is result`.",
      "`ctx.exit(3)` with `check(3)` returns self, and `check()` raises AssertionError with the exact message including output.",
      "An unhandled ValueError('bad') in the command: the message contains `Expected exit code 0, got 1.`, `Output:` and `Traceback:` and `ValueError: bad`.",
      "A usage error (exit 2): the message includes `Error: No such option` text in the output section and no `Traceback:` section.",
      "Empty output: the message ends with `Output:\\n`.",
      "Chaining: `runner.invoke(cli, ['--name', 'x']).check().output == 'Hello x\\n'`."
    ],
    "difficulty": "easy"
  },
  {
    "id": "prompt-max-attempts",
    "title": "Limit invalid prompt retries with prompt(max_attempts=...) and Option(prompt_max_attempts=...)",
    "category": "terminal-ui",
    "summary": "`click.prompt` loops forever on invalid input, which hangs scripted runs and frustrates users who cannot find a valid value. Add `max_attempts` to `prompt()` (and a matching Option argument) that aborts after a fixed number of failed attempts.",
    "rules": [
      "`click.prompt(..., max_attempts: int | None = None)`. None keeps the current unlimited behaviour.",
      "`max_attempts` < 1 raises `ValueError(\"'max_attempts' must be at least 1.\")` before anything is printed.",
      "A failed attempt is: a value for which `value_proc` raises `UsageError` (after the existing error message is echoed), or a confirmation-prompt mismatch (after `Error: The two entered values do not match.` is echoed).",
      "Empty input with no default re-prompts as today and does NOT count as an attempt.",
      "When the number of failed attempts reaches `max_attempts`, after echoing that attempt's error message, `prompt` raises `click.Abort()`. In standalone mode this prints `Aborted!` and exits with code 1.",
      "A successful conversion returns the value regardless of earlier failures.",
      "`Option(..., prompt_max_attempts: int | None = None)` is stored as `Option.prompt_max_attempts` and forwarded as `max_attempts` by `Option.prompt_for_value`. Constructing an Option with `prompt_max_attempts` < 1 raises the same ValueError message.",
      "`confirm()` is unchanged.",
      "`Option.to_info_dict()` output is unchanged."
    ],
    "public_api": [
      "click.prompt(..., max_attempts: int | None = None)",
      "Option(..., prompt_max_attempts: int | None = None)",
      "Option.prompt_max_attempts: int | None"
    ],
    "symbols": ["max_attempts", "prompt_max_attempts"],
    "files": ["src/click/termui.py", "src/click/core.py"],
    "test_plan": [
      "`prompt('N', type=int, max_attempts=2)` with input 'a\\nb\\n' via CliRunner -> exit code 1, output contains two `Error: 'a' is not a valid integer.`/'b' lines and `Aborted!`.",
      "Input 'a\\n5\\n' with max_attempts=2 -> returns 5.",
      "Empty lines do not count: input '\\n\\na\\n7\\n' with max_attempts=2 -> returns 7.",
      "Confirmation mismatch counts: `hide_input=True, confirmation_prompt=True, max_attempts=1`, input 'x\\ny\\n' -> mismatch message then Aborted!.",
      "max_attempts=None with 5 bad inputs then a good one succeeds.",
      "`prompt('x', max_attempts=0)` raises ValueError with the exact message.",
      "Option with `prompt=True, type=int, prompt_max_attempts=1` and input 'z\\n' -> exit 1 with `Aborted!`.",
      "`Option(['--n'], prompt_max_attempts=0)` raises ValueError."
    ],
    "difficulty": "medium"
  },
  {
    "id": "choice-completion-help",
    "title": "Attach per-choice descriptions to Choice for shell completion via choice_help",
    "category": "shell-completion",
    "summary": "zsh, fish and PowerShell can display a description beside each completion candidate, but `Choice` only yields bare values. Add a `choice_help` mapping to `Choice` so completion items for choices carry help text.",
    "rules": [
      "`Choice(choices, case_sensitive=True, choice_help: Mapping[Any, str] | None = None)`. It is stored as `Choice.choice_help: dict[Any, str]` (empty dict when None).",
      "Every key of `choice_help` must be one of the original `choices` objects (compared with `==`). Otherwise construction raises `ValueError(f\"'choice_help' contains unknown choice {key!r}.\")`, reported for the first unknown key in mapping iteration order.",
      "`Choice.shell_complete` keeps its existing matching rules and candidate order. Each returned `CompletionItem` now has `help` set to `choice_help.get(original_choice)`, i.e. None for choices without an entry.",
      "The completion item's `value` and `type` are unchanged from 8.5.1.",
      "Through `ZshComplete.format_completion`, a choice with help renders as `plain\\n{value}\\n{help}` and a choice without help renders as `plain\\n{value}\\n_`, per the existing formatter. Through `FishComplete`, it renders `plain,{value}\\t{help}`.",
      "Help pages, metavars, error messages and `Choice.to_info_dict()` are unchanged.",
      "Works with Enum choices: keys are the enum members."
    ],
    "public_api": [
      "Choice(choices, case_sensitive: bool = True, choice_help: collections.abc.Mapping[Any, str] | None = None)",
      "Choice.choice_help: dict[Any, str]"
    ],
    "symbols": ["choice_help"],
    "files": ["src/click/types.py"],
    "test_plan": [
      "`Choice(['fast', 'slow'], choice_help={'fast': 'Quick mode'})`: completing '' returns items with values ['fast', 'slow'] and helps ['Quick mode', None].",
      "Completing 'f' returns only 'fast' with its help.",
      "case_sensitive=False: completing 'F' still returns 'fast' with help.",
      "An Enum choice with `choice_help={Color.RED: 'Warm'}` yields help 'Warm' for the 'RED' candidate.",
      "`Choice(['a'], choice_help={'b': 'x'})` raises ValueError `'choice_help' contains unknown choice 'b'.`",
      "Through `click.shell_completion` with a zsh env (`COMP_WORDS`, `COMP_CWORD`, `_CLI_COMPLETE=zsh_complete`), output equals `plain\\nfast\\nQuick mode\\nplain\\nslow\\n_\\n`.",
      "`to_info_dict()` of a Choice with choice_help equals that of the same Choice without it."
    ],
    "difficulty": "easy"
  }
]
```