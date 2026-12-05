"""Top-level keys outside the server map must never vanish silently.

Real config files carry extra top-level keys (Claude Desktop's
"preferences" block, for one). Conversion preserves them verbatim —
with a note — unless one collides with the target's own server-map
key, in which case it is reported as a loss, never overwritten.
"""

import json

import pytest

from mcp_config_converter.cli import main
from mcp_config_converter.core import (CLIENT_NAMES, CLIENTS, convert,
                                       parse_document, validate_config)

from conftest import CLAUDE_DOC

EXTRAS_DOC = {
    "mcpServers": {
        "fs": {"command": "npx", "args": ["-y", "server-fs"]},
    },
    "preferences": {"cowork": True},
    "otherTool": {"x": 1},
}


def losses(issues):
    return [i for i in issues if i.kind == "loss"]


def notes(issues):
    return [i for i in issues if i.kind == "note"]


def test_parse_document_records_top_extras():
    parsed = parse_document(EXTRAS_DOC, "claude")
    assert [e.name for e in parsed.entries] == ["fs"]
    assert parsed.top_extras == {"preferences": {"cowork": True},
                                 "otherTool": {"x": 1}}


@pytest.mark.parametrize("target", CLIENT_NAMES)
def test_extras_preserved_for_every_target(target):
    out, _e, issues = convert(EXTRAS_DOC, "claude", target)
    top = CLIENTS[target]["top_key"]
    assert set(out) == {top, "preferences", "otherTool"}
    assert out["preferences"] == {"cowork": True}
    assert out["otherTool"] == {"x": 1}
    assert not losses(issues)
    noted = " ".join(i.en for i in notes(issues))
    assert "preferences" in noted and "otherTool" in noted


def test_extras_survive_a_round_trip():
    mid, _e, _i = convert(EXTRAS_DOC, "claude", "zed")
    back, _e2, issues = convert(mid, "zed", "claude")
    assert back["preferences"] == {"cowork": True}
    assert back["otherTool"] == {"x": 1}
    assert not losses(issues)


def test_no_extras_means_no_losses_and_no_notes():
    _out, _e, issues = convert(CLAUDE_DOC, "claude", "cursor")
    assert not losses(issues)
    assert not notes(issues)


def test_extra_colliding_with_target_top_key_is_a_loss():
    doc = {"mcpServers": {"fs": {"command": "npx"}},
           "servers": {"legacy": {"command": "old"}}}
    out, _e, issues = convert(doc, "claude", "vscode")
    # The converted server map wins; the stray "servers" block is
    # reported, not merged in and not silently overwritten either way.
    assert set(out["servers"]) == {"fs"}
    dropped = [i for i in losses(issues) if "servers" in i.en]
    assert dropped and "top-level key 'servers' dropped" in dropped[0].en


def test_extra_colliding_in_the_other_direction():
    doc = {"servers": {"fs": {"command": "npx", "type": "stdio"}},
           "mcpServers": {"legacy": {"command": "old"}}}
    out, _e, issues = convert(doc, "vscode", "claude")
    assert set(out["mcpServers"]) == {"fs"}
    assert any("mcpServers" in i.en for i in losses(issues))


# ---------------------------------------------------------------------------
# validate: unknown keys, and the near-miss typo hint
# ---------------------------------------------------------------------------

def texts(problems):
    return " | ".join(en for en, _zh in problems)


def test_validate_missing_key_near_miss_gets_a_typo_hint():
    doc = {"mcpServer": {"fs": {"command": "npx"}}}
    problems = validate_config(doc, "claude")
    assert "typo" in texts(problems)
    assert "'mcpServers'" in texts(problems)


def test_validate_near_miss_alongside_the_real_key():
    doc = {"mcpServers": {"fs": {"command": "npx"}},
           "mcpServer": {"extra": {"command": "x"}}}
    problems = validate_config(doc, "claude")
    assert "typo" in texts(problems)


def test_validate_plain_unknown_key_is_a_plain_warning():
    doc = {"mcpServers": {"fs": {"command": "npx"}},
           "preferences": {"cowork": True}}
    problems = validate_config(doc, "claude")
    assert "unknown top-level key 'preferences'" in texts(problems)
    assert "typo" not in texts(problems)


# ---------------------------------------------------------------------------
# CLI level
# ---------------------------------------------------------------------------

def test_cli_convert_preserves_extras_on_stdout(write, capsys):
    src = write("in.json", EXTRAS_DOC)
    assert main(["convert", src, "--from", "claude", "--to", "cursor"]) == 0
    captured = capsys.readouterr()
    out = json.loads(captured.out)
    assert out["preferences"] == {"cowork": True}
    assert out["otherTool"] == {"x": 1}
    assert "carried over" in captured.err
    assert "no conversion losses" in captured.err


def test_cli_strict_allows_preserved_extras(write, tmp_path):
    src = write("in.json", EXTRAS_DOC)
    out = tmp_path / "out.json"
    rc = main(["convert", src, "--from", "claude", "--to", "vscode",
               "--strict", "-o", str(out)])
    assert rc == 0
    written = json.loads(out.read_text())
    assert written["preferences"] == {"cowork": True}


def test_cli_strict_refuses_a_top_level_collision(write, tmp_path, capsys):
    doc = {"mcpServers": {"fs": {"command": "npx"}},
           "servers": {"legacy": {"command": "old"}}}
    src = write("in.json", doc)
    out = tmp_path / "out.json"
    rc = main(["convert", src, "--from", "claude", "--to", "vscode",
               "--strict", "-o", str(out)])
    assert rc == 1
    assert not out.exists()
    assert "top-level key 'servers' dropped" in capsys.readouterr().err


def test_cli_merge_preserves_extras_from_both_files(write, tmp_path):
    a = write("a.json", {"mcpServers": {"one": {"command": "a"}},
                         "preferences": {"cowork": True}})
    b = write("b.json", {"mcpServers": {"two": {"command": "b"}},
                         "otherTool": {"x": 1}})
    out = tmp_path / "merged.json"
    rc = main(["merge", a, b, "--from", "claude", "-o", str(out)])
    assert rc == 0
    merged = json.loads(out.read_text())
    assert merged["preferences"] == {"cowork": True}
    assert merged["otherTool"] == {"x": 1}


def test_cli_merge_conflicting_extras_are_reported(write, tmp_path, capsys):
    a = write("a.json", {"mcpServers": {"one": {"command": "a"}},
                         "preferences": {"theme": "dark"}})
    b = write("b.json", {"mcpServers": {"two": {"command": "b"}},
                         "preferences": {"theme": "light"}})
    out = tmp_path / "merged.json"
    rc = main(["merge", a, b, "--from", "claude", "-o", str(out)])
    assert rc == 0
    merged = json.loads(out.read_text())
    assert merged["preferences"] == {"theme": "dark"}  # first file wins
    assert "preferences" in capsys.readouterr().err
