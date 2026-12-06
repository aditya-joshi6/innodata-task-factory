[
  {
    "id": "duration-param-type",
    "title": "Add a `Duration` parameter type that converts strings like `1h30m` to `timedelta`",
    "category": "param-type",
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
    ],
    "symbols": ["Duration", "default_unit"],
    "files": ["src/click/types.py", "src/click/__init__.py"],
    "test_plan": [
      "Parametrize valid strings (`1h30m`, `1d2h`, `2s500ms`, `1.5h`, `90m`, ` 10s `) and compare with the expected timedelta",
      "Parametrize invalid strings (empty, `abc`, `30m1h`, `1h1h`, `1h 30m`, `1h30`, `-5s`, `.5h`, `1H`) and assert the exact message",
      "Convert a bare number with the default unit and with `default_unit=\"m\"`",
      "Check that values equal to `min` and `max` are accepted, and that values outside them give the exact canonical messages",
      "Pass a timedelta as an option default and receive it unchanged in the callback",
      "Convert a huge number of days and get the invalid duration message rather than OverflowError",
      "Check both constructor ValueErrors",
      "Check that the help page shows `--timeout DURATION` and that invalid CLI input exits with code 2"
    ],
    "difficulty": "medium"
  },
  {
    "id": "choice-allow-prefix",
    "title": "Let `Choice` accept unambiguous prefixes of its choices",
    "category": "param-type",
    "summary": "Long choice values are tedious to type, and many tools accept any unique abbreviation. An opt-in `allow_prefix` flag on `Choice` resolves a unique prefix to the full choice and reports ambiguous prefixes clearly.",
    "rules": [
      "`Choice` gains the keyword `allow_prefix: bool = False`, stored as `self.allow_prefix`. With the default, behaviour is unchanged.",
      "An exact match, using the existing normalization rules, always wins, even if the value is also a prefix of other choices: with choices `log` and `login`, `log` resolves to `log`.",
      "If there is no exact match and the value is a string, its normalized form is compared as a prefix against each normalized choice. Normalization includes `case_sensitive=False` and the context's `token_normalize_func`.",
      "If exactly one choice matches, `convert` returns the original choice object, as an exact match does. For enum choices this is the enum member.",
      "If several choices match, conversion fails with BadParameter and the message `{value!r} is ambiguous; it matches {matches}.`, where `matches` is the repr of each matching normalized choice, joined by `, ` in declaration order. Example: `'sta' is ambiguous; it matches 'start', 'status'.`",
      "If no choice matches, the existing invalid choice message is used unchanged.",
      "An empty string is never treated as a prefix and gives the existing invalid choice message, unless the empty string is itself a choice.",
      "Prefix matching applies wherever the type converts a string, including environment variables, `default_map` and prompts.",
      "The metavar, missing-parameter message, shell completion and `to_info_dict` output are unchanged."
    ],
    "public_api": [
      "Choice(choices, case_sensitive: bool = True, *, allow_prefix: bool = False)"
    ],
    "symbols": ["allow_prefix"],
    "files": ["src/click/types.py"],
    "test_plan": [
      "Resolve `sto` to `stop` through a CLI option",
      "Check that `sto` is still rejected with the existing message when `allow_prefix` is not set",
      "Check that `sta` with `start` and `status` gives the exact ambiguity message and exit code 2",
      "Check that `log` resolves exactly when `login` is also a choice",
      "Use `case_sensitive=False` with an upper-case prefix and receive the choice in its original case",
      "Resolve a prefix of an enum member name to the enum member",
      "Apply a `token_normalize_func` from context settings before prefix matching",
      "Check that an empty string gives the normal invalid choice message",
      "Resolve a prefix supplied through an environment variable"
    ],
    "difficulty": "easy"
  },
  {
    "id": "option-value-separator",
    "title": "Split each value of a `multiple` option on a separator",
    "category": "option-semantics",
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
    ],
    "symbols": ["value_separator"],
    "files": ["src/click/core.py"],
    "test_plan": [
      "Combine repeated and separated values and check the order",
      "Convert separated integers, and check the error for one invalid piece",
      "Strip whitespace around pieces",
      "Check the exact error for `a,,b`, a trailing separator and an empty string",
      "Read `a,b c` from an environment variable and get `(\"a\", \"b c\")`",
      "Compare a string in `default_map` (split) with a list in `default_map` (items not split)",
      "Check that `default=[\"a,b\"]` stays a single value",
      "Check the automatic metavar and an explicit metavar in the help output",
      "Check each constructor TypeError",
      "Check that `multiple=True` without a separator keeps `a,b` as one value"
    ],
    "difficulty": "medium"
  },
  {
    "id": "option-requires",
    "title": "Declare that an option requires other parameters",
    "category": "option-semantics",
    "summary": "Options such as `--password` often only make sense together with another option such as `--username`, and authors repeat that check by hand in callbacks. A `requires` parameter on `Option` declares the dependency and produces a consistent usage error.",
    "rules": [
      "`Option` gains `requires: str | Sequence[str] | None = None`. Entries are parameter names as passed to the callback (`username`, not `--username`). It is stored as the tuple `self.requires`: a single string becomes a one-item tuple and None becomes an empty tuple.",
      "The requirement is active when the option's parameter source is COMMANDLINE, ENVIRONMENT or PROMPT. It is inactive when the source is DEFAULT or DEFAULT_MAP.",
      "An active requirement is satisfied when the required parameter's source is anything other than DEFAULT, so a `default_map` value satisfies it but a declared `default` does not.",
      "The value is not considered: `--no-feature` on a boolean flag counts as supplying the option.",
      "Sources are looked up by parameter name, so options that share a name get no special treatment.",
      "A violation raises UsageError with the message `Option {hint} requires {missing}.`, where `hint` is the option's `get_error_hint(ctx)` and `missing` is the `get_error_hint(ctx)` of each unsatisfied parameter, joined by `, ` in the order listed in `requires`. Example: `Option '--password' requires '--username'.`",
      "Required parameters may be options or arguments of the same command.",
      "The check runs in command parsing after all parameters are processed, so it does not depend on command-line order. Errors from individual parameters, including missing required parameters, are reported first. It runs before the check for unexpected extra arguments.",
      "If several options have violations, only the first one in declaration order is reported.",
      "The check is skipped with `resilient_parsing=True`, and `--help` works regardless of requirements.",
      "If `requires` names a parameter the command does not have, parsing raises RuntimeError with `Option {name!r} requires unknown parameter {required!r}.`, using parameter names. This happens whether or not the option was supplied.",
      "Naming the option itself raises TypeError at construction with `'requires' cannot name the option itself.`"
    ],
    "public_api": [
      "Option(..., requires: str | Sequence[str] | None = None)"
    ],
    "symbols": ["requires"],
    "files": ["src/click/core.py"],
    "test_plan": [
      "Supply only the dependent option and check the exact error and exit code 2",
      "Supply both options in either order and succeed",
      "Supply neither option and succeed",
      "List several requirements with two missing, and check their order in the message",
      "Check that a declared default on the required option does not satisfy the requirement, but a `default_map` value does",
      "Check that an environment variable activates the requirement, and that a default on the dependent option does not",
      "Require an optional argument",
      "Check that `--help` and `resilient_parsing=True` skip the check",
      "Check the RuntimeError for an unknown name and the TypeError for a self reference"
    ],
    "difficulty": "medium"
  },
  {
    "id": "option-help-group",
    "title": "Organize options into named sections on the help page",
    "category": "help-and-usage",
    "summary": "Commands with many options render one long `Options` list that is hard to scan. A `help_group` parameter on `Option` places the option under its own heading without a custom command class.",
    "rules": [
      "`Option` gains `help_group: str | None = None`, stored as `self.help_group`. If no option sets it, help output is unchanged.",
      "Options with `help_group=None`, including the automatic help option, are listed in the existing `Options` section.",
      "Each distinct `help_group` gets its own section, with the group name as the heading, rendered as `{help_group}:`.",
      "Named sections come directly after the `Options` section, ordered by the first visible option of each group in `get_params` order. Within a section, options keep their `get_params` order.",
      "Options of the same group are merged into one section even if they are not declared next to each other.",
      "Group names are compared exactly and are case-sensitive. `help_group=\"Options\"` places the option in the default `Options` section rather than in a second section with the same heading.",
      "Hidden options are omitted. A group whose options are all hidden has no section and does not affect the order.",
      "If no option belongs in the `Options` section, for example with `add_help_option=False`, that section is omitted and the named sections are still rendered.",
      "Each section aligns its description column independently.",
      "The `Positional arguments` section keeps its position relative to the `Options` section. For a `Group`, the `Commands` section comes after all option sections.",
      "An empty or whitespace-only `help_group` raises ValueError at construction with `'help_group' must not be empty.`",
      "Usage lines, parsing and `to_info_dict` output are unchanged."
    ],
    "public_api": [
      "Option(..., help_group: str | None = None)"
    ],
    "symbols": ["help_group"],
    "files": ["src/click/core.py"],
    "test_plan": [
      "Check the exact help output of a command with ungrouped options and two named groups",
      "Declare options of two groups alternately, and check merging and section order",
      "Check that a hidden option is omitted and that a fully hidden group has no heading",
      "Check that a hidden first option does not determine the order of its group",
      "Use `help_group=\"Options\"` and check that only one `Options:` heading is rendered",
      "Use `add_help_option=False` with only grouped options and check that `Options:` is absent",
      "Check that `Commands:` comes after the named sections on a Group",
      "Check the ValueError for empty and whitespace-only names",
      "Check that a grouped option still parses normally"
    ],
    "difficulty": "easy"
  },
  {
    "id": "command-examples",
    "title": "Add an `Examples` section to command help",
    "category": "help-and-usage",
    "summary": "Usage examples are among the most useful parts of a help page, but authors must put them in the docstring or epilog with `\\b` markers and hard-code the program name. An `examples` parameter on `Command` renders them in a dedicated section with the actual command path.",
    "rules": [
      "`Command` gains `examples: Sequence[str | tuple[str, str]] | None = None`, stored as the list `self.examples` (empty for None). `Group` and the `command` and `group` decorators accept it through their existing keyword arguments.",
      "A string entry holds the arguments that follow the command path. A tuple entry is `(arguments, description)`.",
      "The section heading is `Examples`. It comes after the options and, for groups, the commands, and before the epilog.",
      "A string entry renders as one line, indented by 2 spaces: `  $ {ctx.command_path} {arguments}`.",
      "A tuple entry renders the description first, indented by 2 spaces and wrapped to the help width, followed by the command line indented by 4 spaces: `    $ {ctx.command_path} {arguments}`.",
      "If `arguments` is an empty string, the line is `$ {ctx.command_path}` with no trailing space.",
      "Command lines are never wrapped or re-flowed, even when longer than the help width, and repeated spaces inside them are kept.",
      "Entries are rendered in the given order with no blank lines between them.",
      "With None or an empty sequence, no section is rendered and help output is unchanged.",
      "If `arguments` contains a newline, the constructor raises ValueError with `Examples must be a single line: {arguments!r}.`",
      "Rendering is done by a new overridable method, `Command.format_examples(ctx, formatter)`, which `format_help` calls just before `format_epilog`.",
      "`to_info_dict` output is unchanged."
    ],
    "public_api": [
      "Command(..., examples: Sequence[str | tuple[str, str]] | None = None)",
      "Command.format_examples(ctx: Context, formatter: HelpFormatter) -> None"
    ],
    "symbols": ["examples", "format_examples"],
    "files": ["src/click/core.py"],
    "test_plan": [
      "Check the exact section for a single string entry",
      "Check the exact section for a mix of string and tuple entries",
      "Check that a subcommand's examples include the parent command name",
      "Check that an empty argument string leaves no trailing space",
      "Check that a command line longer than `terminal_width` stays on one line while a long description wraps",
      "Check the order of options, commands, examples and epilog on a Group",
      "Check that None and an empty list render no heading",
      "Check the ValueError for an entry containing a newline",
      "Override `format_examples` in a subclass and check that its output is used"
    ],
    "difficulty": "easy"
  },
  {
    "id": "command-aliases",
    "title": "Support aliases for subcommands",
    "category": "command-structure",
    "summary": "Offering `rm` as a short form of `remove` currently needs a custom Group subclass or a duplicate registration that clutters the help page. An `aliases` parameter on `Command` makes the command reachable by other names while listing it once.",
    "rules": [
      "`Command` gains `aliases: Sequence[str] | None = None`, stored as the tuple `self.aliases` (empty for None). `Group` and the `command` and `group` decorators accept it through their existing keyword arguments.",
      "Passing a plain string raises TypeError with `'aliases' must be a sequence of strings, not a string.`",
      "`Group.get_command(ctx, name)` first looks for a command registered under that name. If there is none, it returns the first command in registration order that has the name in its `aliases`.",
      "A registered name therefore always wins over an alias, regardless of registration order. Conflicts do not raise an error.",
      "When a command is invoked through an alias, its context's `info_name` and the parent's `ctx.invoked_subcommand` are the name it is registered under, not the alias. Usage lines, error messages and `default_map` lookup therefore match an invocation by the registered name.",
      "If a command is registered with `add_command(cmd, name=\"other\")`, the registered name is `other`, and its aliases still work.",
      "`Group.resolve_command` applies `token_normalize_func` as it does today: the original token is tried first, as a name and then as an alias, followed by the normalized token in the same way.",
      "Aliases work for every subcommand in a `chain=True` group, and for commands reached through a `CommandCollection`, including the registered-name rule. The order in which a collection searches its sources is unchanged.",
      "`list_commands` returns registered names only.",
      "In the `Commands` section, a command with aliases is listed as `{name} ({alias1}, {alias2})`, with aliases in declared order. The column width and short help limit account for this longer label. Commands without aliases render as before.",
      "Hidden commands stay hidden but can be invoked through their aliases.",
      "Shell completion of subcommand names offers registered names only. Completion after an alias works as it does after the registered name.",
      "Suggestions for unknown commands and `to_info_dict` output are unchanged."
    ],
    "public_api": [
      "Command(..., aliases: Sequence[str] | None = None)"
    ],
    "symbols": ["aliases"],
    "files": ["src/click/core.py"],
    "test_plan": [
      "Invoke a command through each of two aliases and through its name",
      "Check that `info_name` and `invoked_subcommand` are the registered name when an alias is used",
      "Check that a usage error after an alias shows the registered name in the usage line",
      "Check that a registered name wins over another command's alias in both registration orders",
      "Register a command under an explicit different name and invoke it by alias",
      "Use aliases in a chained group and through a CommandCollection",
      "Check the exact `Commands` section with aliased and plain commands",
      "Check that subcommand completion omits aliases and that option completion works after an alias",
      "Check that `default_map` values for the registered name apply when an alias is used",
      "Check the TypeError for a plain string"
    ],
    "difficulty": "hard"
  },
  {
    "id": "group-default-command",
    "title": "Run a default subcommand when none is named",
    "category": "command-structure",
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
    ],
    "symbols": ["default_command"],
    "files": ["src/click/core.py"],
    "test_plan": [
      "Invoke the group with no arguments and check that the default command runs",
      "Pass an unknown first token with trailing options and check the values the default command receives",
      "Check that a named subcommand still runs instead of the default",
      "Pass only a group option and check that both callbacks run in order",
      "Check that an option unknown to the group is an error and is not forwarded",
      "Check `ctx.invoked_subcommand`, and the usage line of an error in the default command",
      "Check that `no_args_is_help=True` shows help only when there are no arguments",
      "Check the usage metavar with the default and with an explicit value",
      "Check the RuntimeError for an unregistered default command",
      "Check both constructor ValueErrors"
    ],
    "difficulty": "medium"
  },
  {
    "id": "strict-default-map",
    "title": "Reject unknown keys in `default_map`",
    "category": "context-and-defaults",
    "summary": "When `default_map` is loaded from a configuration file, a misspelled key is silently ignored and the user never learns that the setting had no effect. A `strict_default_map` context setting turns unknown keys into a usage error.",
    "rules": [
      "`Context` gains `strict_default_map: bool | None = None`, which can be set through `context_settings`. None inherits the parent context's value, or False for a root context. The resolved boolean is available as `ctx.strict_default_map`.",
      "With False, behaviour is unchanged.",
      "With True, each command checks the top-level keys of its own `ctx.default_map` while parsing.",
      "A key is known if it equals the name of any parameter returned by `get_params(ctx)`, including hidden parameters and those with `expose_value=False`.",
      "For a `Group`, a key is also known if `get_command(ctx, key)` returns a command. This lookup is made only for keys that are not parameter names.",
      "The contents of a subcommand's section are checked only when that subcommand is invoked, against that subcommand's own parameters.",
      "One unknown key raises UsageError with `Unknown default_map key {key!r}.` Several raise a single UsageError with `Unknown default_map keys {keys}.`, where `keys` is the repr of each unknown key, joined by `, ` in mapping order.",
      "The check runs after all parameters are processed, so it also covers a `default_map` assigned by an eager option callback such as `--config`, and errors from individual parameters are reported first. It runs before the check for unexpected extra arguments.",
      "For a group, the check runs before the group callback and before any subcommand is parsed.",
      "A `default_map` that is None or empty always passes.",
      "The check is skipped with `resilient_parsing=True`, and `--help` works even with unknown keys.",
      "A child can opt out of an inherited True with `context_settings={\"strict_default_map\": False}`."
    ],
    "public_api": [
      "Context(..., strict_default_map: bool | None = None)",
      "Context.strict_default_map: bool"
    ],
    "symbols": ["strict_default_map"],
    "files": ["src/click/core.py"],
    "test_plan": [
      "Check that an unknown key is ignored by default",
      "Check the exact error and exit code 2 for one unknown key in strict mode",
      "Check the plural message and key order for several unknown keys",
      "Check that known parameter keys, including hidden ones, are accepted and applied",
      "Check that subcommand names are accepted as keys on a group",
      "Check that an unknown key in a subcommand section fails only when that subcommand is invoked",
      "Check inheritance from the parent and an explicit opt-out on the child",
      "Assign `ctx.default_map` in an eager option callback and check that unknown keys are reported",
      "Check that the group callback does not run when the group's map has an unknown key",
      "Check that `--help` and `resilient_parsing=True` skip the check"
    ],
    "difficulty": "medium"
  },
  {
    "id": "result-check-exit-code",
    "title": "Add `Result.check()` and `expected_exit_code` for informative test failures",
    "category": "testing-utilities",
    "summary": "A failing `assert result.exit_code == 0` says nothing about why the command failed, so authors repeatedly add debugging prints to their tests. `Result.check()` raises an AssertionError that includes the captured output and the original exception, and `CliRunner.invoke` can run the check directly.",
    "rules": [
      "`Result.check(expected=0)` returns the same Result object if `exit_code` matches, so calls can be chained: `runner.invoke(cli).check().output`.",
      "`expected` is an int or a sequence of ints. For a sequence, any listed code matches. An empty sequence raises ValueError with `'expected' must not be empty.`",
      "If the code does not match, AssertionError is raised. Only `exit_code` is compared, so a result with an exception passes if its exit code is expected.",
      "The message consists of blocks joined by one blank line (`\\n\\n`), in this order: summary, exception, stdout, stderr. It has no trailing newline.",
      "The summary block is `Expected exit code {expected}, got {exit_code}.` For a sequence, the codes are joined by ` or ` in the given order, e.g. `Expected exit code 0 or 3, got 1.`",
      "The exception block is `Exception: {exception!r}`. It is included only if `result.exception` is set and is not a SystemExit.",
      "The stdout block is `stdout:\\n{text}` and the stderr block is `stderr:\\n{text}`, using `result.stdout` and `result.stderr` with trailing whitespace removed. A block is omitted if its text is then empty.",
      "When the exception block is included, the AssertionError's `__cause__` is the original exception. Otherwise `__cause__` is None.",
      "`CliRunner.invoke` gains the keyword-only parameter `expected_exit_code: int | Sequence[int] | None = None`. If it is not None, `invoke` calls `result.check(expected_exit_code)` before returning the result. It is not forwarded to `Command.main`.",
      "With None, `invoke` behaves as before.",
      "The check in `invoke` runs after the isolated environment and standard streams are restored.",
      "With `catch_exceptions=False`, an unhandled exception propagates as it does today and no check is made."
    ],
    "public_api": [
      "Result.check(expected: int | Sequence[int] = 0) -> Result",
      "CliRunner.invoke(..., *, expected_exit_code: int | Sequence[int] | None = None, **extra)"
    ],
    "symbols": ["check", "expected_exit_code"],
    "files": ["src/click/testing.py"],
    "test_plan": [
      "Check that a successful result returns itself from `check()`",
      "Check the exact message for a command that writes to stdout and stderr and exits with code 3",
      "Check the exact message and `__cause__` for an unhandled ValueError",
      "Check that a usage error has no exception block and that `__cause__` is None",
      "Check matching and non-matching sequences, including the ` or ` wording",
      "Check that a command with no output produces only the summary block",
      "Check the ValueError for an empty sequence",
      "Use `expected_exit_code` in `invoke` with matching and non-matching codes",
      "Check that `catch_exceptions=False` still propagates the original exception"
    ],
    "difficulty": "easy"
  },
  {
    "id": "prompt-max-attempts",
    "title": "Limit the number of invalid answers to a prompt",
    "category": "terminal-ui",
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
    ],
    "symbols": ["max_attempts", "prompt_max_attempts"],
    "files": ["src/click/termui.py", "src/click/core.py"],
    "test_plan": [
      "Give two invalid integers with `max_attempts=2`, and check both error lines, the final message and exit code 1",
      "Give one invalid and then one valid integer with `max_attempts=2`, and check the returned value",
      "Check that `max_attempts=1` stops after one invalid answer",
      "Check that a confirmation mismatch and a conversion error count toward the same limit",
      "Check that empty lines are not counted",
      "Check that input ending before the limit still aborts",
      "Use `prompt_max_attempts` on an option whose callback raises BadParameter",
      "Use `password_option(prompt_max_attempts=2)` with mismatching confirmations",
      "Check the ValueErrors and the TypeError for invalid configuration",
      "Check that the default still allows many invalid answers"
    ],
    "difficulty": "medium"
  },
  {
    "id": "choice-descriptions",
    "title": "Describe individual choices in shell completion",
    "category": "shell-completion",
    "summary": "Shells such as Zsh and Fish can show a description next to each candidate, but `Choice` completions never provide one, so users see bare values without explanation. A `descriptions` mapping on `Choice` supplies that text to completion and to the list shown when a required choice is missing.",
    "rules": [
      "`Choice` gains the keyword `descriptions: Mapping[choice, str] | None = None`. With None or an empty mapping, behaviour is unchanged.",
      "Keys are the original choice objects as passed in `choices`. For an enum class, the keys are the enum members.",
      "Descriptions may cover only some of the choices.",
      "A key that is not one of the choices raises ValueError at construction with `Description given for unknown choice {key!r}.`, reporting the first such key in mapping order. Keys are compared with the original choices without case or token normalization.",
      "The mapping is copied at construction, so later changes to the caller's mapping have no effect.",
      "`Choice.get_description(choice)` returns the description for an original choice, or None if it has none or is not a valid choice.",
      "`Choice.shell_complete` sets `help` on each returned CompletionItem to the choice's description, or None if it has none. The values, their order and the prefix filtering are unchanged, and descriptions are not searched.",
      "`case_sensitive=False` and `token_normalize_func` do not affect which description belongs to a choice.",
      "The message from `Choice.get_missing_message` shows a described choice as `{choice}: {description}` and an undescribed one as `{choice}`. The rest of the message is unchanged, e.g. `Choose from:\\n\\tfast: Skip checks,\\n\\tsafe`.",
      "The metavar, help page, invalid choice message and `to_info_dict` output are unchanged.",
      "A `shell_complete` function set on the parameter still takes precedence over the type's completion."
    ],
    "public_api": [
      "Choice(choices, case_sensitive: bool = True, *, descriptions: Mapping[ParamTypeValue, str] | None = None)",
      "Choice.get_description(choice: ParamTypeValue) -> str | None"
    ],
    "symbols": ["descriptions", "get_description"],
    "files": ["src/click/types.py"],
    "test_plan": [
      "Use `ShellComplete.get_completions` on an option and check the value and help of each item",
      "Check that choices without a description have `help` set to None",
      "Check that filtering by an incomplete value keeps the right descriptions",
      "Use an enum class with members as keys",
      "Use `case_sensitive=False` with a mixed-case choice and check its description",
      "Check the exact `get_missing_message` text with partial descriptions",
      "Check the ValueError for an unknown key, including one that differs only in case",
      "Change the original mapping after construction and check that nothing changes",
      "Check that the help page and the invalid choice message are the same with and without descriptions",
      "Check that a custom `shell_complete` on the parameter takes precedence"
    ],
    "difficulty": "easy"
  }
]