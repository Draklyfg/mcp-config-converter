"""Command line interface: convert / validate / merge.

Design rules:
- Input and output paths are always explicit. The tool never goes
  looking for a real client config file on its own, and never writes
  to one unless the user named that exact path.
- An existing output file is never overwritten silently: --force is
  required, and a .bak backup is written first.
- The input file is never overwritten, even with --force.
- All diagnostics go to stderr; stdout carries only config JSON when
  no -o path is given.
"""

import argparse
import json
import os
import shutil
import sys

from .core import (CLIENT_NAMES, CLIENTS, ConfigError, ConversionIssue,
                   convert, detect_client, emit_config, parse_document,
                   validate_config)
from .jsonc import JsoncError, parse_jsonc
from .messages import msg

EXIT_OK = 0
EXIT_PROBLEMS = 1
EXIT_USAGE = 2


def _err(text):
    print(text, file=sys.stderr)


def _pick_lang(cli_lang):
    if cli_lang:
        return cli_lang
    env = os.environ.get("MCP_CONFIG_LANG", "")
    if env in ("en", "zh"):
        return env
    return "en"


def _load(path, lang):
    """Read and tolerantly parse a config file. Returns (data, tolerance)
    or None after printing a plain-language error."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        _err(msg("err_read", lang, path=path, reason=exc.strerror or str(exc)))
        return None
    except UnicodeDecodeError:
        _err(msg("err_read", lang, path=path,
                 reason="not valid UTF-8 text" if lang == "en" else "不是有效的 UTF-8 文本"))
        return None
    try:
        data, tolerance = parse_jsonc(text)
    except JsoncError as exc:
        _err(msg("err_bad_json", lang, path=path, line=exc.line, col=exc.col,
                 reason=exc.message))
        _err(msg("err_bad_json_hint", lang))
        return None
    if tolerance:
        details = ", ".join(
            msg("tolerance_comments" if t == "comments" else "tolerance_trailing", lang)
            for t in tolerance)
        _err(msg("tolerance_used", lang, details=details))
    return data, tolerance


def _resolve_from(path, data, from_arg, lang):
    """Determine the source client. Returns a client name or None."""
    if from_arg:
        if from_arg not in CLIENTS:
            _err(msg("err_unknown_client", lang, name=from_arg,
                     clients=", ".join(CLIENT_NAMES)))
            return None
        return from_arg
    candidates, certain = detect_client(data)
    if certain:
        return certain
    if candidates:
        _err(msg("err_no_from", lang, path=path, clients=", ".join(candidates)))
        return None
    _err(msg("err_ambiguous", lang, path=path,
             reason=("no known top-level key (mcpServers / servers / context_servers)"
                     if lang == "en" else
                     "没有已知的顶层键（mcpServers / servers / context_servers）")))
    return None


def _report_issues(issues, to_client, lang):
    losses = [i for i in issues if i.kind == "loss"]
    altered = [i for i in issues if i.kind == "altered"]
    notes = [i for i in issues if i.kind == "note"]
    for issue in altered + notes:
        _err(msg("loss_line", lang, server=issue.server, detail=issue.detail(lang)))
    if losses:
        _err(msg("loss_header", lang, client=to_client))
        for issue in losses:
            _err(msg("loss_line", lang, server=issue.server,
                     detail=issue.detail(lang)))
    return losses


def _write_output(out_path, data, force, lang, input_paths=()):
    """Write strict JSON. Returns True on success."""
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if out_path is None:
        sys.stdout.write(text)
        return True
    abs_out = os.path.abspath(out_path)
    for in_path in input_paths:
        if in_path and os.path.abspath(in_path) == abs_out:
            _err(msg("err_same_io", lang, path=out_path))
            return False
    if os.path.exists(out_path):
        if not force:
            _err(msg("err_file_exists", lang, path=out_path))
            return False
        backup = out_path + ".bak"
        try:
            shutil.copyfile(out_path, backup)
        except OSError as exc:
            _err(msg("err_read", lang, path=backup,
                     reason=exc.strerror or str(exc)))
            return False
        _err(msg("backup_made", lang, path=backup))
    try:
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(text)
    except OSError as exc:
        _err(msg("err_read", lang, path=out_path,
                 reason=exc.strerror or str(exc)))
        return False
    return True


# Exceptions a malformed field type can raise deep in parse / emit /
# validate (iterating a number, dict()-ing a string, ...). They are
# user-input problems, so they surface as the standard plain-language
# error with exit code 2 — never as a traceback.
_TYPE_ERRORS = (TypeError, ValueError, AttributeError, KeyError)


def _type_error(path, lang, exc):
    _err(msg("err_bad_types", lang, path=path,
             reason=f"{type(exc).__name__}: {exc}"))
    return EXIT_USAGE


def _check_client(name, lang):
    if name not in CLIENTS:
        _err(msg("err_unknown_client", lang, name=name,
                 clients=", ".join(CLIENT_NAMES)))
        return False
    return True


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------

def cmd_convert(args, lang):
    if not _check_client(args.to, lang):
        return EXIT_USAGE
    loaded = _load(args.input, lang)
    if loaded is None:
        return EXIT_USAGE
    data, _tol = loaded
    from_client = _resolve_from(args.input, data, args.from_client, lang)
    if from_client is None:
        return EXIT_USAGE
    try:
        out, _entries, issues = convert(data, from_client, args.to)
    except ConfigError as exc:
        _err(f"{args.input}: {exc}")
        return EXIT_USAGE
    except _TYPE_ERRORS as exc:
        return _type_error(args.input, lang, exc)
    losses = _report_issues(issues, args.to, lang)
    if losses and args.strict:
        _err(msg("strict_losses", lang))
        return EXIT_PROBLEMS
    if not losses and not any(i.kind == "altered" for i in issues):
        _err(msg("no_losses", lang))
    if not _write_output(args.output, out, args.force, lang,
                         input_paths=(args.input,)):
        return EXIT_USAGE
    if args.output:
        count = len(out[CLIENTS[args.to]["top_key"]])
        _err(msg("wrote", lang, path=args.output, count=count, client=args.to))
    return EXIT_OK


def cmd_validate(args, lang):
    loaded = _load(args.path, lang)
    if loaded is None:
        return EXIT_USAGE
    data, _tol = loaded
    client = args.client
    check_fields = True
    if client:
        if not _check_client(client, lang):
            return EXIT_USAGE
    else:
        candidates, certain = detect_client(data)
        if certain:
            client = certain
        elif candidates:
            # Shared mcpServers shape: validate the structure, but do not
            # guess which client's field rules apply.
            client = candidates[0]
            check_fields = False
            _err("note: shape is shared by " + ", ".join(candidates) +
                 "; structural checks only. Pass --client to check client-specific fields."
                 if lang == "en" else
                 "提示：该结构由 " + ", ".join(candidates) +
                 " 共用；只做结构检查。指定 --client 可检查各客户端特有的字段。")
        else:
            _err(msg("err_ambiguous", lang, path=args.path,
                     reason=("no known top-level key" if lang == "en"
                             else "没有已知的顶层键")))
            return EXIT_USAGE
    try:
        problems = validate_config(data, client, check_fields=check_fields)
    except _TYPE_ERRORS as exc:
        return _type_error(args.path, lang, exc)
    if problems:
        _err(msg("valid_problems", lang, path=args.path, count=len(problems)))
        for en, zh in problems:
            _err("  - " + (zh if lang == "zh" else en))
        return EXIT_PROBLEMS
    top = CLIENTS[client]["top_key"]
    count = len(data.get(top, {})) if isinstance(data, dict) else 0
    _err(msg("valid_ok", lang, path=args.path, client=client, count=count))
    return EXIT_OK


def cmd_merge(args, lang):
    if not _check_client(args.client, lang):
        return EXIT_USAGE
    all_entries = []
    seen = {}
    renames = []
    top_extras = {}
    extras_source = {}
    extra_issues = []
    for path in (args.a, args.b):
        loaded = _load(path, lang)
        if loaded is None:
            return EXIT_USAGE
        data, _tol = loaded
        from_client = _resolve_from(path, data, args.from_client, lang)
        if from_client is None:
            return EXIT_USAGE
        try:
            parsed = parse_document(data, from_client)
        except ConfigError as exc:
            _err(f"{path}: {exc}")
            return EXIT_USAGE
        except _TYPE_ERRORS as exc:
            return _type_error(path, lang, exc)
        entries = parsed.entries
        for key, value in parsed.top_extras.items():
            if key not in top_extras:
                top_extras[key] = value
                extras_source[key] = path
            elif top_extras[key] != value:
                extra_issues.append(ConversionIssue(
                    "loss", f"'{key}'",
                    f"top-level key '{key}' has different values in the two "
                    f"files; the value from {extras_source[key]} is kept",
                    f"顶层键 '{key}' 在两个文件中的值不同；保留了来自 "
                    f"{extras_source[key]} 的值"))
        for entry in entries:
            if entry.name in seen:
                if not args.suffix:
                    _err(f"merge: server name '{entry.name}' exists in both files; "
                         f"pass --suffix to rename the second one"
                         if lang == "en" else
                         f"合并：服务器名 '{entry.name}' 在两个文件中都存在；"
                         f"加 --suffix 可给后者改名")
                    return EXIT_PROBLEMS
                base = entry.name
                n = 2
                while f"{base}-{n}" in seen:
                    n += 1
                entry.name = f"{base}-{n}"
                renames.append((base, path, entry.name))
            seen[entry.name] = entry
            all_entries.append(entry)
    try:
        out, issues = emit_config(all_entries, args.client,
                                  top_extras=top_extras)
    except _TYPE_ERRORS as exc:
        return _type_error(args.a, lang, exc)
    issues = extra_issues + issues
    if renames:
        _err(msg("collision_header", lang))
        for old, source, new in renames:
            _err(msg("collision_line", lang, old=old, source=source, new=new))
    losses = _report_issues(issues, args.client, lang)
    if losses and args.strict:
        _err(msg("strict_losses", lang))
        return EXIT_PROBLEMS
    if not _write_output(args.output, out, args.force, lang,
                         input_paths=(args.a, args.b)):
        return EXIT_USAGE
    if args.output:
        _err(msg("merged", lang, a=args.a, b=args.b, path=args.output,
                 count=len(all_entries), client=args.client))
    return EXIT_OK


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def build_parser():
    parser = argparse.ArgumentParser(
        prog="mcp-config",
        description="Convert and validate MCP server configs between AI clients.")
    parser.add_argument("--lang", choices=["en", "zh"], default=None,
                        help="message language: en or zh (default: MCP_CONFIG_LANG or en)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("convert", help="convert a config from one client format to another")
    p.add_argument("input")
    p.add_argument("--from", dest="from_client", default=None,
                   help="source client (default: auto-detect)")
    p.add_argument("--to", required=True, help="target client")
    p.add_argument("-o", "--output", default=None,
                   help="output file (default: stdout)")
    p.add_argument("--strict", action="store_true",
                   help="fail if the conversion would lose any field")
    p.add_argument("--force", action="store_true",
                   help="overwrite an existing output file (a .bak backup is made first)")
    p.set_defaults(func=cmd_convert)

    p = sub.add_parser("validate", help="validate a config file's structure")
    p.add_argument("path")
    p.add_argument("--client", default=None,
                   help="client to validate against (default: auto-detect)")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("merge", help="merge two config files into one")
    p.add_argument("a")
    p.add_argument("b")
    p.add_argument("--from", dest="from_client", default=None,
                   help="source client for both inputs (default: auto-detect each)")
    p.add_argument("--client", default="claude",
                   help="output client format (default: claude)")
    p.add_argument("-o", "--output", default=None)
    p.add_argument("--suffix", action="store_true",
                   help="rename colliding server names with -2, -3, ... instead of failing")
    p.add_argument("--strict", action="store_true",
                   help="fail if writing the merged config would lose any field")
    p.add_argument("--force", action="store_true",
                   help="overwrite an existing output file (a .bak backup is made first)")
    p.set_defaults(func=cmd_merge)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    lang = _pick_lang(args.lang)
    try:
        return args.func(args, lang)
    except BrokenPipeError:
        return EXIT_OK
    except ConfigError as exc:  # last-resort guard: never a traceback
        _err(str(exc))
        return EXIT_USAGE
    except _TYPE_ERRORS as exc:  # same guard for type errors anywhere else
        return _type_error("input", lang, exc)


if __name__ == "__main__":
    sys.exit(main())
