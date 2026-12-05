**English** | [简体中文](README.zh-CN.md)

# Examples

One config, three conversions. Everything below is real output from
running the tool on the files in this directory — nothing is mocked up.

Start with [`claude-config.json`](claude-config.json): two stdio
servers (`filesystem`, `git`) and one remote server (`remote-api`).

## Claude → VS Code

```console
$ mcp-config convert claude-config.json --from claude --to vscode -o vscode-config.json
no conversion losses
wrote vscode-config.json (3 server(s), format: vscode)
```

The top-level key changes from `mcpServers` to `servers` and every
stdio entry gains `"type": "stdio"`. See
[`vscode-config.json`](vscode-config.json).

## VS Code → Zed

Zed's `context_servers` shape has no remote-server form, so this is
where something has to give — and the tool says so instead of quietly
dropping it:

```console
$ mcp-config convert vscode-config.json --to zed -o zed-config.json
conversion losses (fields with no equivalent in zed):
  - remote-api: remote URL 'https://mcp.example.com/sse' dropped: Zed context servers have no remote-server form
wrote zed-config.json (3 server(s), format: zed)
```

In [`zed-config.json`](zed-config.json) the two stdio servers are
nested under `command.path` / `command.args` / `command.env` as Zed
expects. The `remote-api` name is kept as an empty shell — deliberate:
deleting the whole entry silently would be worse. Running
`mcp-config validate zed-config.json --client zed` flags it
(`missing 'command.path'`), so the problem is impossible to miss.
With `--strict`, the conversion would have refused to write anything.

## Zed → back to Claude

```console
$ mcp-config convert zed-config.json --to claude -o back-to-claude.json
no conversion losses
wrote back-to-claude.json (3 server(s), format: claude)
```

The two stdio servers come back exactly as they started (same command,
args and env). `remote-api` is still an empty shell — its URL was lost
in the previous step, and no converter can invent it back. That is the
point of the loss report: you find out at conversion time, not after
an afternoon of wondering why a server vanished.

## Cline → VS Code: client-specific fields

Cline entries often carry `disabled` and `alwaysAllow`. No other
supported client has an equivalent for either:

```console
$ mcp-config convert cline-config.json --from cline --to vscode
conversion losses (fields with no equivalent in vscode):
  - filesystem: field 'disabled' dropped: vscode does not understand it
  - filesystem: field 'alwaysAllow' dropped: vscode does not understand it
```
