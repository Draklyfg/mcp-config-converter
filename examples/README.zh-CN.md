[English](README.md) | **简体中文**

# 示例

一份配置，三次转换。下面全部是拿本目录里的文件真实运行工具得到的
输出，没有任何编造。

起点是 [`claude-config.json`](claude-config.json)：两个 stdio 服务器
（`filesystem`、`git`）和一个远程服务器（`remote-api`）。

## Claude → VS Code

```console
$ mcp-config convert claude-config.json --from claude --to vscode -o vscode-config.json
no conversion losses
wrote vscode-config.json (3 server(s), format: vscode)
```

顶层键从 `mcpServers` 变成 `servers`，每个 stdio 条目多出
`"type": "stdio"`。结果见 [`vscode-config.json`](vscode-config.json)。

## VS Code → Zed

Zed 的 `context_servers` 结构没有远程服务器的写法，这一步必然要有
取舍——工具会把损失说出来，而不是悄悄丢掉：

```console
$ mcp-config convert vscode-config.json --to zed -o zed-config.json
conversion losses (fields with no equivalent in zed):
  - remote-api: remote URL 'https://mcp.example.com/sse' dropped: Zed context servers have no remote-server form
wrote zed-config.json (3 server(s), format: zed)
```

在 [`zed-config.json`](zed-config.json) 里，两个 stdio 服务器按 Zed
的要求嵌套在 `command.path` / `command.args` / `command.env` 下面。
`remote-api` 这个名字保留成一个空壳——这是故意的：把整个条目默默
删掉更糟。再跑一次 `mcp-config validate zed-config.json --client zed`
就会报出它的问题（`missing 'command.path'`），想忽略都难。如果加了
`--strict`，这次转换会直接拒绝写入任何文件。

## Zed → 转回 Claude

```console
$ mcp-config convert zed-config.json --to claude -o back-to-claude.json
no conversion losses
wrote back-to-claude.json (3 server(s), format: claude)
```

两个 stdio 服务器和出发时一模一样（command、args、env 都没变）。
`remote-api` 仍然是空壳——它的 URL 在上一步已经丢了，任何转换工具
都没法把它变回来。这正是损失报告的意义：你在转换当下就知道丢了
什么，而不是过一下午才发现有个服务器不见了。

## Cline → VS Code：客户端特有字段

Cline 的条目常带 `disabled` 和 `alwaysAllow`。其他受支持的客户端
都没有这两个字段的对应物：

```console
$ mcp-config convert cline-config.json --from cline --to vscode
conversion losses (fields with no equivalent in vscode):
  - filesystem: field 'disabled' dropped: vscode does not understand it
  - filesystem: field 'alwaysAllow' dropped: vscode does not understand it
```
