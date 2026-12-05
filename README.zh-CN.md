[English](README.md) | **简体中文**

# mcp-config-converter

在不同 AI 客户端之间转换 MCP（Model Context Protocol）服务器配置，
并在客户端拿着坏配置乱来之前先帮你校验一遍。

每个 MCP 客户端读的配置文件不一样，结构也不一样。Claude Desktop、
Cursor、Windsurf、Cline 共用 `mcpServers` 结构但细节各异；VS Code
把顶层键改成了 `servers`；Zed 则把一切都嵌套在 `command.path`
下面。换一个客户端，就要把同一批服务器重新手打一遍——或者运行：

```console
$ mcp-config convert claude_desktop_config.json --from claude --to vscode -o mcp.json
no conversion losses
wrote mcp.json (3 server(s), format: vscode)
```

这个转换器只有一条硬规矩：**任何东西都不许悄悄丢掉。** 如果某个
字段在目标客户端里没有对应物——Cline 的 `alwaysAllow`、要去 Zed 的
远程 URL、Zed 的 `settings` 要去任何别的地方——转换照样成功，但
每一处损失都会打印出来；加上 `--strict`，有损失就直接拒绝转换。

服务器映射之外的顶层键也是同样的待遇。真实的 Claude Desktop 配置
文件里常有 `preferences` 这类额外顶层键；这些键会原样带进输出，并
逐个打印提示。唯一的例外：某个额外键与目标客户端的服务器映射键
同名（`mcpServers`、`servers`、`context_servers`）时没法保留——转换
出的服务器映射要占用这个名字——因此它会被作为损失报告出来，加上
`--strict` 时会拒绝转换。`merge` 会带上两个文件的顶层键，两边对同
一个键的值不一致时也会报告。

## 安装

```console
$ pip install .
```

纯 Python 3.11+，只用标准库。命令名是 `mcp-config`。

## 支持的客户端

| 客户端   | 顶层键            | 结构备注                                                  |
|----------|-------------------|-----------------------------------------------------------|
| claude   | `mcpServers`      | 大多数客户端效仿的参考结构                                |
| cursor   | `mcpServers`      | 与 Claude 相同的结构                                      |
| windsurf | `mcpServers`      | 远程服务器用 `serverUrl`，不是 `url`                      |
| cline    | `mcpServers`      | 每个服务器多出 `disabled` 和 `alwaysAllow`                |
| vscode   | `servers`         | 条目带 `"type": "stdio"` / `"http"`                       |
| zed      | `context_servers` | 命令嵌套：`command: {path, args, env}`，外加 `settings`   |

## 用法

### convert（转换）

```console
$ mcp-config convert in.json --from claude --to zed -o out.json
$ mcp-config convert in.json --to cursor            # --from 自动判断
$ mcp-config convert in.json --from cline --to claude --strict
```

结构没有歧义时可以省略 `--from`（VS Code 和 Zed 总能认出来）。
`mcpServers` 结构被四个客户端共用，遇到它工具会请你说清是哪一个
——靠猜就违背了这个工具的初衷。

### validate（校验）

```console
$ mcp-config validate mcp.json --client vscode
mcp.json: valid vscode config, 3 server(s)
```

校验查的都是运行时真会出事的东西：服务器既没有 `command` 也没有
URL、`args` 不是字符串列表、`env` 的值不是字符串（把端口写成数字
是最经典的）、名字只差大小写、以及所选客户端根本会忽略的字段。
每个问题都会报出服务器名和错在哪，绝不会甩给你一串堆栈。

### merge（合并）

```console
$ mcp-config merge mine.json theirs.json --client claude -o merged.json
$ mcp-config merge mine.json theirs.json --suffix   # 冲突时改名为 files-2、……
```

不加 `--suffix` 时，两个文件里的同名服务器是错误，而不是抛硬币
决定留谁。合并结果按输出客户端格式写出时产生的损失，报告方式与
`convert` 相同。

## 真实世界的配置文件很乱，所以解析器是宽容的

野生的配置文件——尤其是 VS Code 的——常带 `//` 注释和尾随逗号。
读取器两者都容忍，并会告诉你它容忍了（`提示：输入是宽容解析的……`），
而写出的永远是严格 JSON。真正写坏的 JSON 会得到行号、列号和一句提示：

```console
$ mcp-config convert broken.json --to claude
broken.json: invalid JSON at line 3, column 18: Expecting value
hint: check for a missing comma or quote near that position; ...
```

（加 `--lang zh` 后上面两行都会是中文。）

## 防呆设计

- 输入、输出路径永远由你显式给出。工具不会自己去找任何真实的
  客户端配置文件，也不会往你没点名的地方写。
- 输出文件已存在时必须加 `--force`，而且会先写一份 `.bak` 备份。
- 输出不允许与输入是同一个文件，加 `--force` 也不行。
- 全部消息双语：`--lang zh`（或环境变量 `MCP_CONFIG_LANG=zh`）
  让整轮运行——包括报错——都是中文。

## 示例

[`examples/`](examples/) 里把一份配置完整走了一遍
Claude → VS Code → Zed → 转回 Claude，包括远程服务器遇到 Zed 时
的那份损失报告。

## 局限

- 只支持 stdio 和远程（URL）服务器；VS Code 用来问密钥的 `inputs`
  这类客户端特有机制不在建模范围内。
- Zed 支持针对的是有文档记载的 `context_servers` 结构（嵌套的
  `command` 对象）。
- 未知字段在解析时保留，目标客户端无处安放时作为损失报告出来
  ——不会被塞进目标反正会忽略的输出里。
- 额外顶层键是唯一会被带进输出的东西（原样保留，并打印提示）；
  只有与目标的服务器映射键同名时，才会变成一处报告出来的损失。
- 类型不对的值（比如 `args` 写成字符串、`env` 写成列表）永远不会
  被强行转成期望的结构：在所有客户端格式中都原样穿过转换，
  由 `validate` 负责把问题指出来。

## 许可证

MIT
