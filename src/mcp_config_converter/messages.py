"""Bilingual (EN / 中文) user-facing messages.

Every string the CLI prints on purpose goes through here so that
``--lang zh`` produces a fully Chinese run and ``--lang en`` a fully
English one. Errors are meant to be read by the person holding the
broken config file, so they say what is wrong and what to do about it.
"""

MESSAGES = {
    "wrote": {
        "en": "wrote {path} ({count} server(s), format: {client})",
        "zh": "已写入 {path}（{count} 个服务器，格式：{client}）",
    },
    "merged": {
        "en": "merged {a} + {b} -> {path} ({count} server(s), format: {client})",
        "zh": "已合并 {a} + {b} -> {path}（{count} 个服务器，格式：{client}）",
    },
    "backup_made": {
        "en": "existing file backed up to {path}",
        "zh": "原文件已备份到 {path}",
    },
    "tolerance_used": {
        "en": "note: input was parsed tolerantly ({details}); output is strict JSON",
        "zh": "提示：输入是宽容解析的（{details}），输出为严格 JSON",
    },
    "tolerance_comments": {"en": "comments removed", "zh": "移除了注释"},
    "tolerance_trailing": {"en": "trailing commas removed", "zh": "移除了尾随逗号"},
    "loss_header": {
        "en": "conversion losses (fields with no equivalent in {client}):",
        "zh": "转换损失（以下字段在 {client} 中没有对应项）：",
    },
    "loss_line": {"en": "  - {server}: {detail}", "zh": "  - {server}：{detail}"},
    "no_losses": {
        "en": "no conversion losses",
        "zh": "没有转换损失",
    },
    "strict_losses": {
        "en": "strict mode: refusing to write output because the conversion is lossy",
        "zh": "严格模式：转换会丢失字段，拒绝写入输出",
    },
    "valid_ok": {
        "en": "{path}: valid {client} config, {count} server(s)",
        "zh": "{path}：有效的 {client} 配置，{count} 个服务器",
    },
    "valid_problems": {
        "en": "{path}: {count} problem(s) found",
        "zh": "{path}：发现 {count} 个问题",
    },
    "collision_header": {
        "en": "name collisions (renamed with a suffix):",
        "zh": "名称冲突（已加后缀改名）：",
    },
    "collision_line": {
        "en": "  - {old} (from {source}) -> {new}",
        "zh": "  - {old}（来自 {source}）-> {new}",
    },
    "err_file_exists": {
        "en": "{path} already exists; pass --force to overwrite it (a .bak backup is made first)",
        "zh": "{path} 已存在；如需覆盖请加 --force（会先生成 .bak 备份）",
    },
    "err_read": {
        "en": "cannot read {path}: {reason}",
        "zh": "无法读取 {path}：{reason}",
    },
    "err_bad_json": {
        "en": "{path}: invalid JSON at line {line}, column {col}: {reason}",
        "zh": "{path}：JSON 语法错误，位于第 {line} 行第 {col} 列：{reason}",
    },
    "err_bad_json_hint": {
        "en": "hint: check for a missing comma or quote near that position; "
              "comments and trailing commas are tolerated, other syntax errors are not",
        "zh": "提示：检查该位置附近是否漏了逗号或引号；注释和尾随逗号可以容忍，其他语法错误不行",
    },
    "err_unknown_client": {
        "en": "unknown client '{name}'; supported clients: {clients}",
        "zh": "未知客户端 '{name}'；支持的客户端：{clients}",
    },
    "err_ambiguous": {
        "en": "cannot auto-detect the client from {path}: {reason}",
        "zh": "无法从 {path} 自动判断客户端：{reason}",
    },
    "err_same_io": {
        "en": "input and output are the same file ({path}); refusing to overwrite the input in place",
        "zh": "输入和输出是同一个文件（{path}），拒绝原地覆盖输入",
    },
    "err_bad_types": {
        "en": "{path}: stopped: {reason}. This usually means a field has "
              "the wrong type (for example 'args' written as a number "
              "instead of a list, or 'env' as a list instead of an "
              "object); run validate on the file to find it",
        "zh": "{path}：已停止：{reason}。这通常是某个字段的类型不对"
              "（例如 'args' 写成了数字而不是列表，或 'env' 写成了列表"
              "而不是对象）；可先用 validate 检查这个文件",
    },
    "err_no_from": {
        "en": "--from is required: the shape of {path} matches several clients ({clients})",
        "zh": "需要指定 --from：{path} 的结构与多个客户端相同（{clients}）",
    },
}


def msg(key, lang, **kwargs):
    entry = MESSAGES[key]
    template = entry.get(lang) or entry["en"]
    return template.format(**kwargs)
