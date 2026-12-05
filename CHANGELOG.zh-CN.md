[English](CHANGELOG.md) | **简体中文**

# 变更日志

本项目所有值得记录的变更都写在这里。
格式遵循 [Keep a Changelog](https://keepachangelog.com/)。

## [0.1.1] - 2026-12-05

### 修复

- Zed 的 `args` 若写成字符串，解析时会被悄悄拆成单个字符
  （`"abc"` 变成 `["a", "b", "c"]`），写成对象时则会变成它的键。
  现在 Zed 条目的解析与扁平格式完全一致：`args`/`env` 的值原样
  保留，类型不对由 `validate` 报告，而不是把值悄悄改掉。
- Zed 的 `env` 若写成键值对列表，会被 `dict(...)` 悄悄转成对象，
  把坏配置掩盖过去。现在与其它客户端结构一样原样保留，并由
  `validate` 指出问题。
- Zed 的 `command` 若不是对象（例如写成普通字符串），此前会被
  无声丢弃；现在会保留下来并作为转换损失报告。
- 字段类型不对时 CLI 可能直接抛出堆栈（如 Zed 的 `args: 123`
  抛 `TypeError`、`env: "ab"` 抛 `ValueError`）。现在 `convert`、
  `validate`、`merge` 中的类型错误统一给出通俗的错误提示并以
  退出码 2 结束。

## [0.1.0] - 2026-12-05

### 新增

- `convert`：在六种客户端格式之间转换——Claude、Cursor、Windsurf、
  Cline、VS Code、Zed；结构无歧义时可自动判断来源格式。
- 损失报告：目标客户端里没有对应物的每个字段都会被打印出来
  （Cline 的 `alwaysAllow`/`disabled`、去往 Zed 的远程 URL、Zed 的
  `settings`、未知字段），`--strict` 会拒绝有损失的转换。
- 含义不变的字段改名作为「变更」报告（如给 Windsurf 时
  `url` → `serverUrl`）。
- `validate` 结构校验：缺少 command/URL、`args` 不是列表、`env`
  值不是字符串、只差大小写的名字、所选客户端会忽略的字段。
- `merge`：合并两个配置文件，冲突时明确报错，或用 `--suffix` 改名。
- 宽容的 JSONC 读取（注释与尾随逗号），用到宽容时会给出提示；
  输出永远是严格 JSON。
- 覆盖保护：覆盖已有输出必须加 `--force` 且先生成 `.bak` 备份，
  输入文件永远不能作为输出。
- 双语消息（English / 简体中文），通过 `--lang` 或
  `MCP_CONFIG_LANG` 切换。

### 修复

- 服务器映射之外的顶层键（如 Claude Desktop 的 `preferences`）
  曾被 `convert` 和 `merge` 悄悄丢弃，事后还报告「没有转换损失」。
  现在这些键会原样带进输出，并逐个打印提示；与目标客户端的服务
  器映射键同名的键会作为损失报告出来，而不是被覆盖，`--strict`
  时会拒绝转换。
- `validate` 现在会在顶层键看起来像服务器映射键的拼写错误时
  （如把 `mcpServers` 写成 `mcpServer`）直接指出可能的改法，
  而不只是报告键缺失或未知。
