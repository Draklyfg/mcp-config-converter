"""Canonical model, per-client format shapes, conversion and validation.

Every supported client stores the same idea — a named server entry with
a command, arguments and environment — in a slightly different JSON
shape. Conversion goes through one canonical form:

    client JSON  --parse-->  [ServerEntry]  --emit-->  client JSON

Fields a client does not understand are kept on the canonical entry as
"extras" while parsing, so emitting to a client that lacks them can
*report* the loss instead of silently dropping data. The same goes for
top-level keys outside the server map (real config files carry things
like a "preferences" block): they are recorded while parsing and
carried into the output verbatim, unless one would collide with the
target client's own server-map key — then it is reported as a loss
rather than overwritten. Nothing in this module ever discards data
without producing a ConversionIssue.
"""

from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Format shapes, as data.
#
# style "flat":  {top_key: {name: {command, args, env, <remote_key>: ...}}}
# style "zed":   {"context_servers": {name: {"command": {"path", "args",
#                          "env"}, "settings": {...}}}}
#
# remote_key is the field a client uses for remote (HTTP/SSE) servers,
# None when the client has no remote support in this shape.
# extra_fields are optional per-entry fields the client understands
# beyond command/args/env.
# ---------------------------------------------------------------------------

CLIENTS = {
    "claude": {
        "top_key": "mcpServers",
        "style": "flat",
        "remote_key": "url",
        "extra_fields": set(),
    },
    "cursor": {
        "top_key": "mcpServers",
        "style": "flat",
        "remote_key": "url",
        "extra_fields": set(),
    },
    "windsurf": {
        "top_key": "mcpServers",
        "style": "flat",
        "remote_key": "serverUrl",  # Windsurf really does use a different key
        "extra_fields": set(),
    },
    "cline": {
        "top_key": "mcpServers",
        "style": "flat",
        "remote_key": "url",
        "extra_fields": {"disabled", "alwaysAllow"},
    },
    "vscode": {
        "top_key": "servers",
        "style": "flat",
        "remote_key": "url",
        "extra_fields": set(),
    },
    "zed": {
        "top_key": "context_servers",
        "style": "zed",
        "remote_key": None,
        "extra_fields": {"settings"},
    },
}

CLIENT_NAMES = sorted(CLIENTS)

# Fields that make up the common subset every client shares.
_COMMON_FIELDS = {"command", "args", "env"}


@dataclass
class ServerEntry:
    name: str
    command: str | None = None
    args: list = field(default_factory=list)
    env: dict = field(default_factory=dict)
    url: str | None = None
    extras: dict = field(default_factory=dict)  # client-specific fields, verbatim

    def signature(self):
        """The parts that define the server set for round-trip comparison."""
        return (self.command, tuple(self.args), tuple(sorted(self.env.items())),
                self.url)


@dataclass
class ParsedConfig:
    entries: list = field(default_factory=list)
    # Top-level keys other than the client's server-map key, verbatim,
    # in document order. Real config files carry such keys (Claude
    # Desktop's "preferences", for one), and conversion must not make
    # them vanish without a word.
    top_extras: dict = field(default_factory=dict)


@dataclass
class ConversionIssue:
    kind: str  # "loss", "altered" or "note"
    server: str
    en: str
    zh: str

    def detail(self, lang):
        return self.zh if lang == "zh" else self.en


class ConfigError(ValueError):
    """A config file whose structure cannot be interpreted at all."""


def _bilingual(en, zh):
    return (en, zh)


# ---------------------------------------------------------------------------
# Parsing: client JSON -> canonical entries
# ---------------------------------------------------------------------------

def parse_document(data, client):
    """Parse a decoded JSON document in `client`'s shape.

    Returns a ParsedConfig: the server entries plus any extra
    top-level keys, verbatim. Raises ConfigError when the document
    does not have the expected top-level shape at all. Field-level
    problems (wrong types etc.) are left for validate_config; parsing
    is lenient and preserves values exactly as found — it never
    coerces them (no list()/dict() "repairs"), for every client shape.
    """
    spec = CLIENTS[client]
    if not isinstance(data, dict):
        raise ConfigError("top level is not a JSON object")
    top = spec["top_key"]
    if top not in data:
        raise ConfigError(f"missing top-level key '{top}' for {client}")
    servers = data[top]
    if not isinstance(servers, dict):
        raise ConfigError(f"'{top}' is not an object")
    parsed = ParsedConfig()
    parsed.top_extras = {key: value for key, value in data.items()
                         if key != top}
    for name, raw in servers.items():
        parsed.entries.append(_parse_entry(name, raw, client))
    return parsed


def parse_config(data, client):
    """Parse a decoded JSON document; return just the ServerEntry list."""
    return parse_document(data, client).entries


def _parse_entry(name, raw, client):
    spec = CLIENTS[client]
    entry = ServerEntry(name=name)
    if not isinstance(raw, dict):
        entry.extras["__raw__"] = raw
        return entry
    if spec["style"] == "zed":
        cmd = raw.get("command")
        if isinstance(cmd, dict):
            entry.command = cmd.get("path")
            # args/env are taken verbatim, exactly like the flat
            # shapes below: a wrong-typed value (a string for args, a
            # list for env) is preserved as found so validate_config
            # can name the problem. Coercing here — list("abc") ->
            # ["a", "b", "c"], dict([["A", "1"]]) -> {"A": "1"} —
            # would silently rewrite a broken config into a different
            # one and hide the breakage.
            if "args" in cmd:
                entry.args = cmd["args"]
            if "env" in cmd:
                entry.env = cmd["env"]
            for key, value in cmd.items():
                if key not in ("path", "args", "env"):
                    entry.extras[f"command.{key}"] = value
        elif "command" in raw:
            # 'command' is present but not an object, so no path /
            # args / env can be read from it. Keep it verbatim as an
            # extra so emitting reports it instead of the value
            # vanishing on the way through.
            entry.extras["command"] = cmd
        for key, value in raw.items():
            if key != "command":
                entry.extras[key] = value
        return entry
    # flat style
    remote_key = spec["remote_key"]
    for key, value in raw.items():
        if key == "command":
            entry.command = value
        elif key == "args":
            entry.args = list(value) if isinstance(value, list) else value
        elif key == "env":
            entry.env = dict(value) if isinstance(value, dict) else value
        elif remote_key is not None and key == remote_key:
            entry.url = value
        elif client == "vscode" and key == "type":
            # Structural in VS Code: "stdio" for command entries, "http"
            # for url entries. It carries no user data when it matches
            # the entry kind, so it is not kept as an extra.
            expected = "stdio" if raw.get("command") else "http"
            if value != expected:
                entry.extras["type"] = value
        else:
            entry.extras[key] = value
    return entry


# ---------------------------------------------------------------------------
# Emitting: canonical entries -> client JSON
# ---------------------------------------------------------------------------

def emit_config(entries, client, top_extras=None):
    """Build the JSON document for `client`. Returns (data, issues).

    `top_extras` are top-level keys recorded by parse_document. They
    are carried into the output verbatim (with a "note" issue each, so
    the carry-over is never invisible) — except a key that collides
    with the target's own server-map key: writing it would destroy the
    converted server map or be destroyed by it, so it is reported as a
    loss instead and never overwrites anything.
    """
    spec = CLIENTS[client]
    issues = []
    servers = {}
    for entry in entries:
        servers[entry.name] = _emit_entry(entry, client, issues)
    data = {spec["top_key"]: servers}
    for key, value in (top_extras or {}).items():
        if key == spec["top_key"]:
            issues.append(ConversionIssue(
                "loss", f"'{key}'",
                f"top-level key '{key}' dropped: it has the same name as "
                f"{client}'s server-map key, so the converted server map "
                f"takes its place",
                f"顶层键 '{key}' 被丢弃：它与 {client} 的服务器映射键同名，"
                f"转换出的服务器映射会占用这个位置"))
        else:
            data[key] = value
            issues.append(ConversionIssue(
                "note", f"'{key}'",
                f"top-level key '{key}' carried over unchanged: {client} "
                f"does not use it, but it is kept so nothing is lost",
                f"顶层键 '{key}' 原样保留：{client} 不使用它，"
                f"但保留下来以免丢失"))
    return data, issues


def _emit_entry(entry, client, issues):
    spec = CLIENTS[client]
    name = entry.name

    def loss(en, zh):
        issues.append(ConversionIssue("loss", name, en, zh))

    def altered(en, zh):
        issues.append(ConversionIssue("altered", name, en, zh))

    if spec["style"] == "zed":
        out = {}
        if entry.url is not None:
            loss(f"remote URL '{entry.url}' dropped: Zed context servers have no remote-server form",
                 f"远程地址 '{entry.url}' 被丢弃：Zed 的 context server 没有远程服务器的写法")
        cmd = {}
        if entry.command is not None:
            cmd["path"] = entry.command
        cmd["args"] = list(entry.args) if isinstance(entry.args, list) else entry.args
        cmd["env"] = dict(entry.env) if isinstance(entry.env, dict) else entry.env
        out["command"] = cmd
        for key, value in entry.extras.items():
            if key == "settings":
                out["settings"] = value
            elif key.startswith("command."):
                cmd[key[len("command."):]] = value
            else:
                loss(f"field '{key}' dropped: not part of Zed's context server shape",
                     f"字段 '{key}' 被丢弃：Zed 的 context server 结构里没有它")
        return out

    # flat style
    out = {}
    if entry.command is not None:
        out["command"] = entry.command
    if isinstance(entry.args, list):
        if entry.args:
            out["args"] = list(entry.args)
    else:
        out["args"] = entry.args
    if isinstance(entry.env, dict):
        if entry.env:
            out["env"] = dict(entry.env)
    else:
        out["env"] = entry.env
    if entry.url is not None:
        remote_key = spec["remote_key"]
        if remote_key is None:
            loss(f"remote URL '{entry.url}' dropped: {client} has no remote-server form",
                 f"远程地址 '{entry.url}' 被丢弃：{client} 没有远程服务器的写法")
        else:
            out[remote_key] = entry.url
    if client == "vscode":
        out["type"] = "stdio" if entry.command is not None else "http"
    for key, value in entry.extras.items():
        if key in spec["extra_fields"]:
            out[key] = value
        elif key.startswith("command."):
            loss(f"field '{key}' (nested under Zed's command object) has no place in {client}'s flat entries",
                 f"字段 '{key}'（Zed 中嵌套在 command 对象里）在 {client} 的扁平条目中无处安放")
        else:
            loss(f"field '{key}' dropped: {client} does not understand it",
                 f"字段 '{key}' 被丢弃：{client} 不认识这个字段")
    # Keep a stable, readable key order: command, args, env, url, rest.
    ordered = {}
    for key in ("command", "args", "env", spec["remote_key"], "type"):
        if key is not None and key in out:
            ordered[key] = out[key]
    for key in sorted(out):
        if key not in ordered:
            ordered[key] = out[key]
    return ordered


def convert(data, from_client, to_client):
    """Full conversion. Returns (out_data, entries, issues)."""
    parsed = parse_document(data, from_client)
    entries = parsed.entries
    out, issues = emit_config(entries, to_client,
                              top_extras=parsed.top_extras)
    if from_client != to_client:
        src_remote = CLIENTS[from_client]["remote_key"]
        dst_remote = CLIENTS[to_client]["remote_key"]
        if src_remote and dst_remote and src_remote != dst_remote:
            for entry in entries:
                if entry.url is not None:
                    issues.append(ConversionIssue(
                        "altered", entry.name,
                        f"remote URL field renamed '{src_remote}' -> '{dst_remote}' (same meaning)",
                        f"远程地址字段改名 '{src_remote}' -> '{dst_remote}'（含义相同）"))
    return out, entries, issues


# ---------------------------------------------------------------------------
# Auto-detection
# ---------------------------------------------------------------------------

def detect_client(data):
    """Return (candidates, certain_client_or_None).

    The mcpServers shape is shared by four clients, so detection can
    only narrow it down to that family; the caller must ask the user
    (or proceed with the shared shape) in that case.
    """
    if not isinstance(data, dict):
        return [], None
    if "context_servers" in data:
        return ["zed"], "zed"
    if "servers" in data and "mcpServers" not in data:
        return ["vscode"], "vscode"
    if "mcpServers" in data:
        family = [c for c in CLIENT_NAMES if CLIENTS[c]["top_key"] == "mcpServers"]
        return family, None
    return [], None


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def _edit_distance(a, b):
    """Levenshtein distance, capped: anything over 2 comes back as 3."""
    if abs(len(a) - len(b)) > 2:
        return 3
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(previous[j] + 1,
                               current[j - 1] + 1,
                               previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def _near_miss(key, top):
    """True when `key` looks like a typo of the expected top-level key
    ("mcpServer" for "mcpServers", "McpServers", "server" for
    "servers")."""
    if key == top:
        return False
    return (key.casefold() == top.casefold()
            or _edit_distance(key, top) <= 2)


def validate_config(data, client, check_fields=True):
    """Structural validation of a decoded document as `client` config.

    Returns a list of problems, each a (en, zh) pair. An empty list
    means the config is structurally sound for that client.
    """
    spec = CLIENTS[client]
    problems = []

    def problem(en, zh):
        problems.append((en, zh))

    if not isinstance(data, dict):
        problem("top level is not a JSON object", "顶层不是 JSON 对象")
        return problems
    top = spec["top_key"]
    if top not in data:
        for key in data:
            if isinstance(key, str) and _near_miss(key, top):
                problem(f"missing top-level key '{top}' — but found '{key}', "
                        f"which looks like a typo of it; rename '{key}' to '{top}'",
                        f"缺少顶层键 '{top}'——但发现了 '{key}'，它看起来像是拼写错误；"
                        f"把 '{key}' 改名为 '{top}'")
                return problems
        others = [c for c in CLIENT_NAMES
                  if CLIENTS[c]["top_key"] in data and c != client]
        if others:
            problem(f"no '{top}' key, but found the shape of: {', '.join(others)} "
                    f"— this looks like a config for another client",
                    f"没有 '{top}' 键，但发现了其他客户端的结构：{', '.join(others)}"
                    f"——这看起来是别的客户端的配置")
        else:
            problem(f"missing top-level key '{top}'", f"缺少顶层键 '{top}'")
        return problems
    for key in data:
        if key != top:
            if isinstance(key, str) and _near_miss(key, top):
                problem(f"unknown top-level key '{key}' (ignored by {client}) — "
                        f"it looks like a typo of '{top}'; if it holds servers, "
                        f"rename it to '{top}' and merge the two objects",
                        f"未知的顶层键 '{key}'（{client} 会忽略它）——它看起来像是 "
                        f"'{top}' 的拼写错误；如果里面装的是服务器，"
                        f"请改名为 '{top}' 并把两个对象合并")
            else:
                problem(f"unknown top-level key '{key}' (ignored by {client})",
                        f"未知的顶层键 '{key}'（{client} 会忽略它）")
    servers = data[top]
    if not isinstance(servers, dict):
        problem(f"'{top}' must be an object mapping names to server entries",
                f"'{top}' 必须是从名称到服务器条目的对象")
        return problems

    seen_folded = {}
    for name, raw in servers.items():
        where = f"server '{name}'"
        where_zh = f"服务器 '{name}'"
        if not name.strip():
            problem("a server name is empty or all whitespace", "有一个服务器名称是空的或全是空白")
        if name != name.strip():
            problem(f"{where}: name has leading/trailing whitespace",
                    f"{where_zh}：名称首尾有空白字符")
        folded = name.casefold()
        if folded in seen_folded and seen_folded[folded] != name:
            problem(f"{where}: name differs from '{seen_folded[folded]}' only by letter case — "
                    f"some clients treat them as the same server",
                    f"{where_zh}：名称与 '{seen_folded[folded]}' 只差大小写——有些客户端会把它们当成同一个服务器")
        seen_folded.setdefault(folded, name)
        if not isinstance(raw, dict):
            problem(f"{where}: entry is not an object", f"{where_zh}：条目不是对象")
            continue
        _validate_entry(name, raw, client, problem, check_fields)
    return problems


def _validate_entry(name, raw, client, problem, check_fields=True):
    spec = CLIENTS[client]
    where = f"server '{name}'"
    where_zh = f"服务器 '{name}'"

    if spec["style"] == "zed":
        cmd = raw.get("command")
        if not isinstance(cmd, dict) or not cmd.get("path"):
            problem(f"{where}: missing 'command.path' (the executable to run)",
                    f"{where_zh}：缺少 'command.path'（要运行的程序）")
            cmd = cmd if isinstance(cmd, dict) else {}
        args = cmd.get("args", [])
        env = cmd.get("env", {})
        known = {"command", "settings"}
        for key in raw:
            if key not in known:
                problem(f"{where}: unknown field '{key}' for Zed",
                        f"{where_zh}：Zed 不认识字段 '{key}'")
    else:
        remote_key = spec["remote_key"]
        has_command = bool(raw.get("command"))
        has_url = bool(remote_key and raw.get(remote_key))
        if not has_command and not has_url:
            problem(f"{where}: has neither 'command' nor a remote URL — nothing to run or connect to",
                    f"{where_zh}：既没有 'command' 也没有远程地址——无从运行或连接")
        if has_command and not isinstance(raw.get("command"), str):
            problem(f"{where}: 'command' must be a string",
                    f"{where_zh}：'command' 必须是字符串")
        args = raw.get("args", [])
        env = raw.get("env", {})
        if check_fields:
            known = _COMMON_FIELDS | spec["extra_fields"]
            if remote_key:
                known = known | {remote_key}
            if client == "vscode":
                known = known | {"type"}
            for key in raw:
                if key not in known:
                    problem(f"{where}: field '{key}' has no effect in {client} "
                            f"(it would be dropped by a conversion)",
                            f"{where_zh}：字段 '{key}' 在 {client} 中不起作用（转换时会被丢弃）")
    if not isinstance(args, list):
        problem(f"{where}: 'args' must be a list of strings",
                f"{where_zh}：'args' 必须是字符串列表")
    else:
        for i, item in enumerate(args):
            if not isinstance(item, str):
                problem(f"{where}: args[{i}] is not a string",
                        f"{where_zh}：args[{i}] 不是字符串")
    if not isinstance(env, dict):
        problem(f"{where}: 'env' must be an object of string values",
                f"{where_zh}：'env' 必须是值为字符串的对象")
    else:
        for key, value in env.items():
            if not isinstance(value, str):
                problem(f"{where}: env['{key}'] is not a string (got {type(value).__name__}); "
                        f"environment values must be strings",
                        f"{where_zh}：env['{key}'] 不是字符串（实际是 {type(value).__name__}）；"
                        f"环境变量的值必须是字符串")
