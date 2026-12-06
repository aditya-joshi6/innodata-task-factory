You are designing realistic feature-development tasks for the Python library `click` (a toolkit for building command-line interfaces), at release 8.5.1 (commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1).

A coding agent will later receive ONLY a written requirement and must implement the feature in the repository; hidden pytest tests will check it. Your job now is to propose 12 candidate features.

# Hard constraints for every feature
1. It is NEW functionality or a deliberate change of behaviour, never a bug fix.
2. It does not exist in the code at 8.5.1, and it is not one of the upstream changes listed below.
3. It is opt-in or backward compatible: every existing test in the repository must still pass unchanged.
4. It is fully testable offline and deterministically (CliRunner, direct API calls). No network, no real terminals, no timing, no OS-specific behaviour.
5. Size: a substantial change of roughly 150-400 lines of library code touching 2-4 source files. The feature must have several interacting rules (precedence between sources, combination with existing options/decorators/contexts, error cases), so a solver has to read and change more than one part of the library. Avoid features that are a single new parameter with one check.
6. It reads like a plausible upstream feature request: it solves a real CLI-author problem and fits the library's existing design and naming.
7. Behaviour is pinned down precisely: exact parameter names, defaults, edge cases, and the exact text of any new error message, so tests can assert on it without guessing.

# Variation
Spread the proposals across these categories (use the category keys exactly), at least one per category where sensible:
- param-type: a new or extended ParamType: how a raw string is converted and validated
- option-semantics: how an Option/Argument gathers, combines, or constrains its values
- help-and-usage: what help pages, usage lines, or error messages render
- command-structure: groups, subcommand lookup/aliasing/chaining, invocation flow
- context-and-defaults: Context settings, default_map, envvar resolution, value sources
- testing-utilities: CliRunner / Result capabilities for testing CLIs
- terminal-ui: prompt/confirm/echo/style/progress behaviour (termui, utils)
- shell-completion: shell completion candidates and behaviour

# Repository outline (public API at 8.5.1)
## src/click/__init__.py (144 lines)
## src/click/_compat.py (590 lines)
- def is_ascii_encoding(encoding)
- def get_best_encoding(stream)
- def get_binary_stdin()
- def get_binary_stdout()
- def get_binary_stderr()
- def get_text_stdin(encoding, errors)
- def get_text_stdout(encoding, errors)
- def get_text_stderr(encoding, errors)
- def open_stream(filename, mode, encoding, errors, atomic)
- def strip_ansi(value)
- def should_strip_ansi(stream, color)
- def term_len(x)
- def isatty(stream)
## src/click/_termui_impl.py (970 lines)
- class ProgressBar: __init__(iterable, length, fill_char, empty_char, bar_template, info_sep, hidden, show_eta, show_percent, show_pos, item_show_func, label, file, color, update_min_steps, width); render_finish(); pct(); time_per_iteration(); eta(); format_eta(); format_pos(); format_pct(); format_bar(); format_progress_line(); render_progress(); make_step(n_steps); update(n_steps, current_item); finish(); generator()
- def get_pager_file(color)
- class Editor: __init__(editor, env, require_save, extension); get_editor(); edit_files(filenames); edit(text); edit(text); edit(text)
- def open_url(url, wait, locate)
## src/click/_textwrap.py (188 lines)
- class TextWrapper: extra_indent(indent); indent_only(text)
## src/click/_utils.py (45 lines)
- class Sentinel: 
## src/click/_winconsole.py (292 lines)
- class ConsoleStream: __init__(text_stream, byte_stream); name(); write(x); writelines(lines); isatty()
## src/click/core.py (3825 lines)
- def batch(iterable, batch_size)
- def augment_usage_errors(ctx, param)
- def iter_params_for_processing(invocation_order, declaration_order)
- class ParameterSource: 
- class Context: __init__(command, parent, info_name, obj, auto_envvar_prefix, default_map, terminal_width, max_content_width, resilient_parsing, allow_extra_args, allow_interspersed_args, ignore_unknown_options, help_option_names, token_normalize_func, color, show_default); protected_args(); to_info_dict(); scope(cleanup); meta(); make_formatter(); with_resource(context_manager); call_on_close(f); close(); command_path(); find_root(); find_object(object_type); ensure_object(object_type); lookup_default(name, call); lookup_default(name, call); lookup_default(name, call); fail(message); abort(); exit(code); get_usage(); get_help(); invoke(*args, **kwargs); invoke(*args, **kwargs); invoke(*args, **kwargs); forward(*args, **kwargs); set_parameter_source(name, source); get_parameter_source(name)
- class Command: __init__(name, context_settings, callback, params, help, epilog, short_help, options_metavar, add_help_option, no_args_is_help, hidden, deprecated); to_info_dict(ctx); get_usage(ctx); get_params(ctx); format_usage(ctx, formatter); collect_usage_pieces(ctx); get_help_option_names(ctx); get_help_option(ctx); make_parser(ctx); get_help(ctx); get_short_help_str(limit); format_help(ctx, formatter); format_help_text(ctx, formatter); format_options(ctx, formatter); format_arguments(ctx, formatter); format_epilog(ctx, formatter); make_context(info_name, args, parent, **extra); parse_args(ctx, args); invoke(ctx); shell_complete(ctx, incomplete); main(args, prog_name, complete_var, standalone_mode, **extra); main(args, prog_name, complete_var, standalone_mode, **extra); main(args, prog_name, complete_var, standalone_mode, windows_expand_args, **extra)
- class Group: __init__(name, commands, invoke_without_command, no_args_is_help, subcommand_metavar, chain, result_callback, **kwargs); to_info_dict(ctx); add_command(cmd, name); command(__func); command(*args, **kwargs); command(*args, **kwargs); group(__func); group(*args, **kwargs); group(*args, **kwargs); result_callback(replace); get_command(ctx, cmd_name); list_commands(ctx); collect_usage_pieces(ctx); format_options(ctx, formatter); format_commands(ctx, formatter); parse_args(ctx, args); invoke(ctx); resolve_command(ctx, args); shell_complete(ctx, incomplete)
- class CommandCollection: __init__(name, sources, **kwargs); add_source(group); get_command(ctx, cmd_name); list_commands(ctx)
- class Parameter: __init__(param_decls, type, required, default, callback, nargs, multiple, metavar, expose_value, is_eager, envvar, shell_complete, deprecated, help); to_info_dict(); human_readable_name(); make_metavar(ctx); get_default(ctx, call); get_default(ctx, call); get_default(ctx, call); add_to_parser(parser, ctx); consume_value(ctx, opts); type_cast_value(ctx, value); value_is_missing(value); process_value(ctx, value); resolve_envvar_value(ctx); value_from_envvar(ctx); handle_parse_result(ctx, opts, args); get_help_record(ctx); get_usage_pieces(ctx); get_error_hint(ctx); shell_complete(ctx, incomplete)
- class Option: __init__(param_decls, show_default, prompt, confirmation_prompt, prompt_required, hide_input, is_flag, flag_value, multiple, count, allow_from_autoenv, type, help, hidden, show_choices, show_envvar, deprecated, **attrs); is_bool_flag(); flag_activation_value(); to_info_dict(); get_default(ctx, call); get_error_hint(ctx); add_to_parser(parser, ctx); get_help_spec(ctx); get_help_record(ctx); get_help_extra(ctx); prompt_for_value(ctx); resolve_envvar_value(ctx); value_from_envvar(ctx); consume_value(ctx, opts); process_value(ctx, value)
- class Argument: __init__(param_decls, required, help, **attrs); human_readable_name(); make_metavar(ctx); get_usage_pieces(ctx); get_help_record(ctx); get_error_hint(ctx); add_to_parser(parser, ctx)
## src/click/decorators.py (625 lines)
- def pass_context(f)
- def pass_obj(f)
- def make_pass_decorator(object_type, ensure)
- def pass_meta_key(key, doc_description)
- def command(name)
- def command(name, **attrs)
- def command(name, cls, **attrs)
- def command(name, **attrs)
- def command(name, **attrs)
- def group(name)
- def group(name, **attrs)
- def group(name, cls, **attrs)
- def group(name, **attrs)
- def group(name, **attrs)
- def argument(*param_decls, cls, **attrs)
- def option(*param_decls, cls, **attrs)
- def confirmation_option(*param_decls, **kwargs)
- def password_option(*param_decls, **kwargs)
- def version_option(version, *param_decls, package_name, prog_name, message, **kwargs)
- def custom_version_option(callback, *param_decls, **kwargs)
- def help_option(*param_decls, **kwargs)
## src/click/exceptions.py (378 lines)
- class ClickException: __init__(message); format_message(); show(file)
- class UsageError: __init__(message, ctx); show(file)
- class BadParameter: __init__(message, ctx, param, param_hint); format_message()
- class MissingParameter: __init__(message, ctx, param, param_hint, param_type); format_message()
- class NoSuchOption: __init__(option_name, message, possibilities, ctx); format_message()
- class NoSuchCommand: __init__(command_name, message, possibilities, ctx); format_message()
- class BadOptionUsage: __init__(option_name, message, ctx)
- class BadArgumentUsage: 
- class NoArgsIsHelpError: __init__(ctx); show(file)
- class FileError: __init__(filename, hint); format_message()
- class Abort: 
- class Exit: __init__(code)
## src/click/formatting.py (320 lines)
- def measure_table(rows)
- def iter_rows(rows, col_count)
- def wrap_text(text, width, initial_indent, subsequent_indent, preserve_paragraphs)
- class HelpFormatter: __init__(indent_increment, width, max_width); write(string); indent(); dedent(); write_usage(prog, args, prefix); write_heading(heading); write_paragraph(); write_text(text); write_dl(rows, col_max, col_spacing); section(name); indentation(); getvalue()
- def join_options(options)
## src/click/globals.py (67 lines)
- def get_current_context(silent)
- def get_current_context(silent)
- def get_current_context(silent)
- def push_context(ctx)
- def pop_context()
- def resolve_color_default(color)
## src/click/parser.py (533 lines)
## src/click/shell_completion.py (796 lines)
- def shell_complete(cli, ctx_args, prog_name, complete_var, instruction)
- class CompletionItem: __init__(value, type, help, **kwargs)
- class ShellComplete: __init__(cli, ctx_args, prog_name, complete_var); func_name(); source_vars(); source(); get_completion_args(); get_completions(args, incomplete); format_completion(item); complete()
- class BashComplete: source(); get_completion_args(); format_completion(item)
- class ZshComplete: get_completion_args(); format_completion(item)
- class FishComplete: get_completion_args(); format_completion(item)
- class PowerShellComplete: get_completion_args(); format_completion(item)
- def add_completion_class(name)
- def get_completion_class(shell)
- def get_completion_class(shell)
- def get_completion_class(shell)
- def get_completion_class(shell)
- def get_completion_class(shell)
- def split_arg_string(string)
## src/click/termui.py (1024 lines)
- def hidden_prompt_func(prompt)
- def prompt(text, default, hide_input, confirmation_prompt, type, value_proc, prompt_suffix, show_default, err, show_choices)
- def prompt(text, default, hide_input, confirmation_prompt, type, value_proc, prompt_suffix, show_default, err, show_choices)
- def prompt(text, default, hide_input, confirmation_prompt, type, value_proc, prompt_suffix, show_default, err, show_choices)
- def confirm(text, default, abort, prompt_suffix, show_default, err)
- def get_pager_file(color)
- def echo_via_pager(text_or_generator, color)
- def progressbar(length, label, hidden, show_eta, show_percent, show_pos, fill_char, empty_char, bar_template, info_sep, width, file, color, update_min_steps)
- def progressbar(iterable, length, label, hidden, show_eta, show_percent, show_pos, item_show_func, fill_char, empty_char, bar_template, info_sep, width, file, color, update_min_steps)
- def progressbar(iterable, length, label, hidden, show_eta, show_percent, show_pos, item_show_func, fill_char, empty_char, bar_template, info_sep, width, file, color, update_min_steps)
- def clear()
- def style(text, fg, bg, bold, dim, underline, overline, italic, blink, reverse, strikethrough, reset)
- def unstyle(text)
- def secho(message, file, nl, err, color, **styles)
- def edit(text, editor, env, require_save, extension)
- def edit(text, editor, env, require_save, extension)
- def edit(text, editor, env, require_save, extension, filename)
- def edit(text, editor, env, require_save, extension, filename)
- def launch(url, wait, locate)
- def getchar(echo)
- def raw_terminal()
- def pause(info, err)
## src/click/testing.py (796 lines)
- class EchoingStdin: __init__(input, output); read(n); read1(n); readline(n); readlines()
- class BytesIOCopy: __init__(copy_to); flush(); write(b)
- class StreamMixer: __init__()
- def make_input_stream(input, charset)
- class Result: __init__(runner, stdout_bytes, stderr_bytes, output_bytes, return_value, exit_code, exception, exc_info); output(); stdout(); stderr()
- class CliRunner: __init__(charset, env, echo_stdin, catch_exceptions, capture); get_default_prog_name(cli); make_env(overrides); isolation(input, env, color); invoke(cli, args, input, env, catch_exceptions, color, **extra); isolated_filesystem(temp_dir)
## src/click/types.py (1437 lines)
- class ParamTypeInfoDict: 
- class ParamType: to_info_dict(); get_metavar(param, ctx); get_missing_message(param, ctx); convert(value, param, ctx); split_envvar_value(rv); fail(message, param, ctx); shell_complete(ctx, param, incomplete)
- class CompositeParamType: arity()
- class FuncParamType: __init__(func); to_info_dict(); convert(value, param, ctx)
- class UnprocessedParamType: convert(value, param, ctx)
- class StringParamType: convert(value, param, ctx)
- class Choice: __init__(choices, case_sensitive); to_info_dict(); normalize_choice(choice, ctx); get_metavar(param, ctx); get_missing_message(param, ctx); convert(value, param, ctx); get_invalid_choice_message(value, ctx); shell_complete(ctx, param, incomplete)
- class DateTimeInfoDict: 
- class DateTime: __init__(formats); to_info_dict(); get_metavar(param, ctx); convert(value, param, ctx)
- class IntParamType: 
- class IntRange: 
- class FloatParamType: 
- class FloatRange: __init__(min, max, min_open, max_open, clamp)
- class BoolParamType: str_to_bool(value); convert(value, param, ctx)
- class UUIDParameterType: convert(value, param, ctx)
- class FileInfoDict: 
- class File: __init__(mode, encoding, errors, lazy, atomic); to_info_dict(); resolve_lazy_flag(value); convert(value, param, ctx); shell_complete(ctx, param, incomplete)
- class PathInfoDict: 
- class Path: __init__(exists, file_okay, dir_okay, writable, readable, resolve_path, allow_dash, path_type, executable); to_info_dict(); coerce_path_result(value); convert(value, param, ctx); shell_complete(ctx, param, incomplete)
- class TupleInfoDict: 
- class Tuple: __init__(types); to_info_dict(); name(); arity(); convert(value, param, ctx)
- def convert_type(ty, default)
- def convert_type(ty, default)
- def convert_type(ty, default)
- def convert_type(ty, default)
- class OptionHelpExtra: 
## src/click/utils.py (676 lines)
- def make_str(value)
- def echo(message, file, nl, err, color)
- def open_file(filename, mode, encoding, errors, lazy, atomic)
- def format_filename(filename, shorten)
- def get_app_dir(app_name, roaming, force_posix)

# Recent changelog (style reference; these already exist)
## Version 8.5.1

Released 2026-11-09

- Fix `copy.deepcopy()` and `pickle` on a `Parameter`, `Option` or `Command`. {pr}`3805`
- A `KeyboardInterrupt` arriving while `Command.main()` reports an abort or an error,
  or while it exits, no longer escapes as an unhandled traceback. The command still
  exits with the intended code; only the message may be lost. {issue}`3802`
- Add {meth}`Option.get_help_spec`, which returns the option's left help
  column even when the option is hidden. {meth}`Option.get_help_record` still
  returns `None` for hidden options, so help screens are unchanged. {pr}`3821`
- The `Positional arguments` help section lists every argument of the command,
  not only the documented ones. An argument with no `help` gets an empty
  description, the same way an option with no `help` does. {pr}`3860`
- {meth}`Argument.get_help_record` always returns a tuple. It used to return
  `None` for an argument with no `help`. {pr}`3860`
- Document which types are inferred from `default`, and what an unrecognized
  `type` callable does to a command-line value. {issue}`3036` {pr}`3808`
- `path_type` narrows the converted value's type for `convert` and `prompt`.
  {issue}`3822` {pr}`3858`
- {class}`Parameter` accepts a new `help` argument and {class}`Option` and {class}`Argument`
  inherits it. {meth}`Parameter.to_info_dict` now reports `help` for every kind of parameter.
  {pr}`3861`
- A command's short help no longer stops at an abbreviation such as `vs.` or `e.g.`
  inside the first sentence. A period ends the sentence only when it closes the text
  or the next word does not start in lowercase. {pr}`3865`
- With `show_envvar=True`, an option's error message now prints all variables of an
  `envvar` sequence instead of the `repr` of the sequence. {pr}`3884`
- An empty `envvar`, such as `[]` or `""`, shows the same help and error message as
  no `envvar` when `show_envvar=True`. The help screen used to show `[env var: ]`.
  {pr}`3884`
- Align command's deprecated help text to options and arguments: do not translate the
  command's own help text, only the `(DEPRECATED)` label. {pr}`3901`

## Version 8.5.0

Released 2026-08-24

- Add built-in shell completion support for PowerShell (Windows PowerShell
  5.1+ and pwsh 7+) alongside the existing `bash`, `zsh`, and `fish`
  completers. Use `_FOO_BAR_COMPLETE=powershell_source foo-bar` to generate
  the completion script. {issue}`2672` {pr}`3637`
- Supported versions of Windows enable ANSI terminal styles by default.
  Colorama is no longer a dependency and is not used. {issue}`2986` {pr}`3505`
- {class}`Argument` accepts a `help` parameter, and help output includes
  a `Positional arguments` section when argument help is available. {issue}`2983` {pr}`3473`
- `confirm()` and `prompt()` strip ANSI color and style codes from the
  prompt when the output stream does not support them, matching `echo()`.
  This stripping was lost in `8.4.0` when {pr}`2969` began writing the
  prompt with `input()` directly. {issue}`3572` {pr}`3653`
- Fix test failures when using pytest >= 9.1. {pr}`3656`
- {class}`Path` with `allow_dash=True` no longer triggers a `BytesWarning`,
  an error under `python -bb`, when checking a value against the `-`
  convention. {issue}`2877` {pr}`3642`
- Add {func}`custom_version_option`, a `--version` option whose output is
  produced by a callback, covering cases {func}`version_option` intentionally
  does not. The feature set of {func}`version_option` is now frozen. {pr}`3581`
- `style()` and `secho()` no longer silently drop the 256-color index `0`
  (black) passed as `fg` or `bg`, and now validate color arguments. Invalid
  colors raise a `ValueError` instead of a `TypeError`. {pr}`3677`
- The automatic help option stores its value under the reserved name
  `_click_default_help` instead of `help`, so a parameter named `help` no
  longer breaks parsing. The new name is visible in
  {meth}`Command.to_info_dict` output. Parameters that overwrite each other's
  value trigger a warning: an argument sharing its name with another
  parameter, or any parameter claiming the reserved name. Options may still
  share a name to compete for the same value (feature switches).
  {issue}`2819` {pr}`3678`
- `unstyle` and the ANSI handling behind help-text wrapping now strip the full
  CSI escape-sequence grammar. {pr}`3681`
- Streamline `Option` flag handling: the flag-kind, type, lazy-default and
  validation steps in `Option.__init__` move into focused helpers, and
  `flag_value` and `default` keep their unset sentinel at construction
  (resolved lazily on read) so `is UNSET` reliably tells a user-supplied value
  from an auto-derived one. Runtime behavior is unchanged, but
  {meth}`Parameter.to_info_dict` now resolves `default=True` on a feature
  switch to its `flag_value`, matching what the function receives at call
  time. {pr}`3641`
- {func}`get_binary_stream` and {func}`get_text_stream` are deprecated and
  will be removed in Click 9.0. {issue}`3481` {pr}`3695`
- The following `click.utils` names were never intentionally public and are
  now private (`_`-prefixed). The old names remain available with a
  `DeprecationWarning` until Click 9.0: `LazyFile`, `KeepOpenFile`,
  `make_default_short_help`, `PacifyFlushWrapper`, and `safecall`.
  {issue}`3099` {pr}`3695`
- Deprecate {meth}`CliRunner.isolated_filesystem`. It relies on
  {func}`os.chdir`, which mutates process-global state and is not
  thread-safe. The helper predates Python 3 and modern pytest: use a
  temporary directory ({class}`tempfile.TemporaryDirectory` or pytest's
  `tmp_path` fixture) with absolute paths instead. For running tests in
  parallel, use process-based isolation (such as `pytest-xdist`) rather
  than threads, since {meth}`CliRunner.invoke` also redirects the
  process-global standard streams. {issue}`3501` {issue}`3700` {pr}`3704`
- `prompt()` is now generically typed and returns the type produced by
  `type`, `value_proc`, or a matching `default` instead of `Any`.
  {class}`ParamType` takes a second optional type parameter describing the
  input value it accepts (`ParamType[int, str]` for a type converting
  strings to integers), defaulting to `Any`. {pr}`3407`
- {meth}`Command.get_help_option_names` returns the help option names in the
  order they were declared. {pr}`3728`
- {func}`get_pager_file` yields a text stream on Windows again. The temporary
  file backend opened its file in binary mode, so writing a `str` to the pager
  raised `TypeError: a bytes-like object is required, not 'str'`, and the
  `color` argument was ignored on that path. Regression introduced in `8.4.0`
  by {pr}`1572`. {issue}`3731` {issue}`3732` {issue}`3740` {pr}`3739`
- {func}`progressbar` settles on its final position when `update_min_steps`
  does not divide the total. Steps below that threshold are applied when the
  bar finishes, so `show_pos` renders `20/20` rather than the last multiple
  it reached. {issue}`3571` {pr}`3769`
- An error raised while writing

# Upstream changes after 8.5.1 (do NOT propose these)
- Python 3.11 cleanups (#3921)
- Drop `Sentinel.__copy__` and `__deepcopy__`, test its `object()` values
- Use `t.Self` and `catch_warnings()` filter arguments
- Drop support for Python 3.10 (#3920)
- The parameter receives an open file object, not a path (#3918)
- Help pages no longer break a line within a hyphenated word (#3902)
- Drop support for Python 3.10
- The parameter receives an open file object, not a path
- Help pages no longer break a line within a hyphenated word
- Merge stable into main (#3911)
- Document Click UI scope and direction (#3898)
- Add `context_settings` parameter to `CliRunner.invoke` (#3896)
- Add Python 3.15 to the test matrix (#3909)
- Merge stable into main (#3910)
- Merge branch 'main' into stable
- Release 8.5.1 (#3908)
- Document Click UI scope and give `click-contrib` its own section
- Add `context_settings` parameter to `CliRunner.invoke`
- Add Python 3.15 to the test matrix
- Print `\x04` and `\x1a` input bytes as `^D` and `^Z` in `CliRunner` (#3878)
- Print `\x04` and `\x1a` input bytes as `^D` and `^Z` in `CliRunner`
- Add `Parameter.spec` and deprecate `human_readable_name` (#3877)
- Add `Parameter.spec` and deprecate `human_readable_name`
- Deprecate parameter names that are: not a Python identifier, or a Python Keyword, or not lower-cased (#3866)
- Deprecate a parameter name that Click 9.0 will refuse or lower case
- Start 8.6.0.
- Merge stable into main (#3876)
- Stable (#3851)


# Output
Return ONLY a JSON array of 12 objects with these keys:
- "id": short kebab-case slug, e.g. "option-mutually-exclusive"
- "title": one line
- "category": one of the category keys
- "summary": 2-3 sentences: the user problem and the feature
- "rules": array of precise behavioural rules (inputs -> outputs/errors, defaults, edge cases, exact messages)
- "public_api": array of new/changed public names with signatures, e.g. "Option(..., exclusive_with: str | list[str] | None = None)"
- "symbols": array of 1-4 distinctive new identifiers (parameter/class/function names) introduced
- "files": array of source files likely touched, e.g. "src/click/core.py"
- "test_plan": array of 5-10 concrete test scenarios
- "difficulty": "easy" | "medium" | "hard"


IMPORTANT: you have no tools in this step. Do not write tool calls. Use the outline above and reply with ONLY the JSON array of feature objects.