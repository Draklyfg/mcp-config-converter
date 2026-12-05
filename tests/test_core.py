"""Parse/emit round-trips per client and cross-conversion behaviour."""

import pytest

from mcp_config_converter.core import (CLIENT_NAMES, ConfigError, convert,
                                       detect_client, emit_config, parse_config)

from conftest import (CLAUDE_DOC, CLINE_DOC, REMOTE_CLAUDE_DOC, VSCODE_DOC,
                      ZED_DOC)

DOCS = {
    "claude": CLAUDE_DOC,
    "cline": CLINE_DOC,
    "vscode": VSCODE_DOC,
    "zed": ZED_DOC,
}


@pytest.mark.parametrize("client", CLIENT_NAMES)
def test_round_trip_same_client_is_stable(client):
    doc = DOCS.get(client, CLAUDE_DOC)
    out, _entries, _issues = convert(doc, client, client)
    out2, _e, _i = convert(out, client, client)
    assert out == out2


def test_claude_shape_parses():
    entries = parse_config(CLAUDE_DOC, "claude")
    assert [e.name for e in entries] == ["files", "weather"]
    files = entries[0]
    assert files.command == "npx"
    assert files.args[1] == "@modelcontextprotocol/server-filesystem"
    assert files.env == {"LOG_LEVEL": "info"}


def test_claude_to_vscode_changes_top_key_and_adds_type():
    out, _e, issues = convert(CLAUDE_DOC, "claude", "vscode")
    assert set(out) == {"servers"}
    assert out["servers"]["files"]["type"] == "stdio"
    assert out["servers"]["files"]["command"] == "npx"
    assert not [i for i in issues if i.kind == "loss"]


def test_vscode_to_claude_drops_structural_type_without_loss():
    out, _e, issues = convert(VSCODE_DOC, "vscode", "claude")
    assert out["mcpServers"]["files"]["command"] == "npx"
    assert "type" not in out["mcpServers"]["files"]
    assert not [i for i in issues if i.kind == "loss"]


def test_claude_to_zed_nests_command():
    out, _e, issues = convert(CLAUDE_DOC, "claude", "zed")
    files = out["context_servers"]["files"]
    assert files["command"]["path"] == "npx"
    assert files["command"]["env"] == {"LOG_LEVEL": "info"}
    assert not [i for i in issues if i.kind == "loss"]


def test_zed_to_claude_unnests_and_keeps_settings_as_loss():
    out, _e, issues = convert(ZED_DOC, "zed", "claude")
    files = out["mcpServers"]["files"]
    assert files["command"] == "npx"
    assert files["args"][0] == "-y"
    losses = [i for i in issues if i.kind == "loss"]
    assert losses and "settings" in losses[0].en


def test_zed_round_trip_keeps_settings():
    out, _e, issues = convert(ZED_DOC, "zed", "zed")
    assert out["context_servers"]["files"]["settings"] == {"root": "/home/user/docs"}
    assert not [i for i in issues if i.kind == "loss"]


def test_cline_extras_survive_cline_to_cline():
    out, _e, issues = convert(CLINE_DOC, "cline", "cline")
    files = out["mcpServers"]["files"]
    assert files["alwaysAllow"] == ["read_file", "list_directory"]
    assert files["disabled"] is False
    assert not [i for i in issues if i.kind == "loss"]


def test_cline_to_claude_reports_alwaysallow_and_disabled_losses():
    _out, _e, issues = convert(CLINE_DOC, "cline", "claude")
    lost_fields = " ".join(i.en for i in issues if i.kind == "loss")
    assert "alwaysAllow" in lost_fields
    assert "disabled" in lost_fields


def test_remote_url_claude_to_windsurf_is_renamed_not_lost():
    out, _e, issues = convert(REMOTE_CLAUDE_DOC, "claude", "windsurf")
    assert out["mcpServers"]["api"]["serverUrl"] == "https://mcp.example.com/sse"
    assert not [i for i in issues if i.kind == "loss"]
    assert any(i.kind == "altered" for i in issues)


def test_remote_url_to_zed_is_a_loss():
    _out, _e, issues = convert(REMOTE_CLAUDE_DOC, "claude", "zed")
    assert any(i.kind == "loss" for i in issues)


def test_unknown_field_is_preserved_as_extra_and_reported():
    doc = {"mcpServers": {"x": {"command": "run", "frobnicate": 3}}}
    out, _e, issues = convert(doc, "claude", "cursor")
    assert "frobnicate" not in out["mcpServers"]["x"]
    assert any("frobnicate" in i.en for i in issues if i.kind == "loss")


def test_detect_clients():
    assert detect_client(ZED_DOC) == (["zed"], "zed")
    assert detect_client(VSCODE_DOC) == (["vscode"], "vscode")
    candidates, certain = detect_client(CLAUDE_DOC)
    assert certain is None
    assert set(candidates) == {"claude", "cursor", "windsurf", "cline"}
    assert detect_client({"nope": {}}) == ([], None)


def test_parse_wrong_shape_raises():
    with pytest.raises(ConfigError):
        parse_config({"servers": {}}, "claude")
    with pytest.raises(ConfigError):
        parse_config([], "claude")


def test_round_trip_property_common_subset_all_pairs():
    """claude -> X -> claude preserves the server set for common-subset entries."""
    base_entries = parse_config(CLAUDE_DOC, "claude")
    base = {e.name: e.signature() for e in base_entries}
    for client in CLIENT_NAMES:
        mid, _e, _i = convert(CLAUDE_DOC, "claude", client)
        back, _e2, _i2 = convert(mid, client, "claude")
        back_entries = parse_config(back, "claude")
        assert {e.name: e.signature() for e in back_entries} == base, client
