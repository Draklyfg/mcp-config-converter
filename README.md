**English** | [简体中文](README.zh-CN.md)

# mcp-config-converter

Convert MCP (Model Context Protocol) server configurations between AI
clients, and validate them before the client does something unhelpful
with a broken one.

Every MCP client reads its server list from a different file in a
different shape. Claude Desktop, Cursor, Windsurf and Cline share the
`mcpServers` shape but not the details; VS Code renamed the top-level
key to `servers`; Zed nests everything under `command.path`. Switch
clients and you re-type the same servers by hand — or run:

```console
$ mcp-config convert claude_desktop_config.json --from claude --to vscode -o mcp.json
no conversion losses
wrote mcp.json (3 server(s), format: vscode)
```

The converter's one hard rule: **nothing is dropped silently.** If a
field has no equivalent in the target client — Cline's `alwaysAllow`,
a remote URL headed for Zed, Zed's `settings` headed anywhere else —
the conversion still succeeds, but every loss is printed, and
`--strict` turns losses into a refusal.

Top-level keys outside the server map get the same treatment. Real
Claude Desktop files carry extras such as a `preferences` block;
those keys are carried into the output verbatim, with a note printed
for each one. The one exception: an extra key with the same name as
the target's server-map key (`mcpServers`, `servers`,
`context_servers`) cannot be carried over — the converted server map
takes that name — so it is reported as a loss instead, and
`--strict` refuses it. `merge` carries top-level keys from both
files, and reports it when the two files disagree on a key's value.

## Install

```console
$ pip install .
```

Pure Python 3.11+, standard library only. The command is `mcp-config`.

## Supported clients

| Client   | Top-level key     | Shape notes                                             |
|----------|-------------------|---------------------------------------------------------|
| claude   | `mcpServers`      | the reference shape most clients copied                 |
| cursor   | `mcpServers`      | same shape as Claude                                    |
| windsurf | `mcpServers`      | remote servers use `serverUrl`, not `url`               |
| cline    | `mcpServers`      | adds `disabled` and `alwaysAllow` per server            |
| vscode   | `servers`         | entries carry `"type": "stdio"` / `"http"`              |
| zed      | `context_servers` | command nested: `command: {path, args, env}`, plus `settings` |

## Usage

### convert

```console
$ mcp-config convert in.json --from claude --to zed -o out.json
$ mcp-config convert in.json --to cursor            # --from auto-detected
$ mcp-config convert in.json --from cline --to claude --strict
```

`--from` can be omitted when the shape is unambiguous (VS Code and Zed
are always recognised). The `mcpServers` shape is shared by four
clients, so for those the tool asks you to say which one — guessing
would defeat the point.

### validate

```console
$ mcp-config validate mcp.json --client vscode
mcp.json: valid vscode config, 3 server(s)
```

Validation checks the things that actually break at runtime: a server
with neither `command` nor a URL, `args` that is not a list of strings,
`env` values that are not strings (a number port is the classic),
names that differ only by letter case, and fields the chosen client
will ignore. Every problem is reported with the server name and what
is wrong; nothing is a bare stack trace.

### merge

```console
$ mcp-config merge mine.json theirs.json --client claude -o merged.json
$ mcp-config merge mine.json theirs.json --suffix   # collisions renamed files-2, ...
```

Without `--suffix`, a name collision between the two files is an
error, not a coin flip. Losses from writing the merged set in the
output client's format are reported the same way as in `convert`.

## Real-world files are messy, so the parser is tolerant

Config files in the wild — VS Code's especially — contain `//`
comments and trailing commas. The reader tolerates both, tells you it
did (`note: input was parsed tolerantly ...`), and always writes
strict JSON. Genuinely broken JSON gets a line, a column and a hint:

```console
$ mcp-config convert broken.json --to claude
broken.json: invalid JSON at line 3, column 18: Expecting value
hint: check for a missing comma or quote near that position; ...
```

## Safety rails

- Input and output paths are always explicit. The tool never goes
  looking for a real client config, and never writes anywhere you did
  not name.
- An existing output file requires `--force`, and a `.bak` backup is
  written first.
- The output may not be the input file, even with `--force`.
- Messages are bilingual: `--lang zh` (or `MCP_CONFIG_LANG=zh`) gives
  a fully Chinese run, errors included.

## Examples

[`examples/`](examples/) walks one config through
Claude → VS Code → Zed → back to Claude, including the loss report for
the step where a remote server meets Zed.

## Limitations

- Stdio and remote (URL) servers only; client-specific exotica such as
  VS Code's `inputs` prompts for secrets are not modelled.
- Zed support targets the documented `context_servers` shape with the
  nested `command` object.
- Unknown fields are preserved through parsing and reported as losses
  when the target client has no place for them — they are never
  carried into output the target would ignore anyway.
- Extra top-level keys are the one thing that *is* carried into the
  output (verbatim, with a note); only a collision with the target's
  server-map key turns one into a reported loss.
- Values with the wrong type (a string for `args`, a list for `env`)
  are never coerced into the expected shape: they pass through
  conversion untouched, in every client format, and `validate` is
  the tool that names them.

## License

MIT
