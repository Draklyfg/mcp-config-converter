"""Type safety: wrong-typed args/env are preserved verbatim and
flagged by validate — never silently coerced, never a traceback.

Regression tests for three audited defects, all in how types were
handled: Zed string args were split into characters by list(...),
Zed env given as a list was silently dict()-ed into an object, and
several wrong-typed values crashed the CLI with a traceback. The
project's rule (the flat shapes always followed it): parsing keeps
values exactly as found, conversion passes them through untouched,
and validate names the problem.
"""

import json

import pytest

from mcp_config_converter import cli
from mcp_config_converter.cli import main
from mcp_config_converter.core import convert, parse_config, validate_config


def zed_doc(command):
    return {"context_servers": {"s": {"command": command}}}


# ---------------------------------------------------------------------------
# C-01: Zed args must never be list()-coerced
# ---------------------------------------------------------------------------

def test_zed_string_args_are_not_split_into_characters():
    doc = zed_doc({"path": "python", "args": "abc"})
    entry = parse_config(doc, "zed")[0]
    assert entry.args == "abc"  # not ["a", "b", "c"]


def test_zed_string_args_convert_verbatim_and_validate_flags_them():
    doc = zed_doc({"path": "python", "args": "abc"})
    out, _entries, _issues = convert(doc, "zed", "claude")
    assert out["mcpServers"]["s"]["args"] == "abc"
    problems = validate_config(doc, "zed")
    assert any("'args' must be a list" in en for en, _zh in problems)


def test_zed_dict_args_are_not_turned_into_their_keys():
    doc = zed_doc({"path": "python", "args": {"a": 1}})
    assert parse_config(doc, "zed")[0].args == {"a": 1}


def test_zed_numeric_args_do_not_crash_parsing():
    doc = zed_doc({"path": "python", "args": 123})
    assert parse_config(doc, "zed")[0].args == 123


# ---------------------------------------------------------------------------
# C-02: Zed env must never be dict()-coerced
# ---------------------------------------------------------------------------

def test_zed_env_list_of_pairs_is_not_coerced_to_a_dict():
    doc = zed_doc({"path": "python", "env": [["A", "1"], ["B", "2"]]})
    entry = parse_config(doc, "zed")[0]
    assert entry.env == [["A", "1"], ["B", "2"]]  # not {"A": "1", "B": "2"}


def test_zed_env_list_converts_verbatim_and_validate_flags_it():
    doc = zed_doc({"path": "python", "env": [["A", "1"]]})
    out, _entries, _issues = convert(doc, "zed", "claude")
    assert out["mcpServers"]["s"]["env"] == [["A", "1"]]
    problems = validate_config(doc, "zed")
    assert any("'env' must be an object" in en for en, _zh in problems)


def test_zed_env_string_and_number_do_not_crash_parsing():
    assert parse_config(zed_doc({"path": "p", "env": "ab"}), "zed")[0].env == "ab"
    assert parse_config(zed_doc({"path": "p", "env": 123}), "zed")[0].env == 123


def test_zed_non_object_command_is_reported_not_dropped():
    doc = {"context_servers": {"s": {"command": "python server.py"}}}
    out, _entries, issues = convert(doc, "zed", "claude")
    assert any(issue.kind == "loss" and "command" in issue.en
               for issue in issues)


def test_flat_shapes_keep_the_same_preserve_rule():
    doc = {"mcpServers": {"s": {"command": "python", "env": [["A", "1"]]}}}
    assert parse_config(doc, "claude")[0].env == [["A", "1"]]
    assert any("'env' must be an object" in en
               for en, _zh in validate_config(doc, "claude"))


# ---------------------------------------------------------------------------
# C-03: the CLI never answers a type error with a traceback
# ---------------------------------------------------------------------------

def test_cli_convert_zed_numeric_args(write, capsys):
    src = write("in.json", zed_doc({"path": "python", "args": 123}))
    assert main(["convert", src, "--from", "zed", "--to", "claude"]) == 0
    captured = capsys.readouterr()
    assert json.loads(captured.out)["mcpServers"]["s"]["args"] == 123
    assert "Traceback" not in captured.err


def test_cli_convert_zed_string_env(write, capsys):
    src = write("in.json", zed_doc({"path": "python", "env": "ab"}))
    assert main(["convert", src, "--from", "zed", "--to", "claude"]) == 0
    captured = capsys.readouterr()
    assert json.loads(captured.out)["mcpServers"]["s"]["env"] == "ab"
    assert "Traceback" not in captured.err


def test_cli_convert_zed_string_args_stay_whole(write, capsys):
    src = write("in.json", zed_doc({"path": "python", "args": "abc"}))
    assert main(["convert", src, "--from", "zed", "--to", "vscode"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["servers"]["s"]["args"] == "abc"


@pytest.mark.parametrize("doc,client,field", [
    ({"mcpServers": {"s": {"command": "python", "args": 123}}}, "claude", "args"),
    ({"mcpServers": {"s": {"command": "python", "env": "x"}}}, "claude", "env"),
    ({"context_servers": {"s": {"command": {"path": "p", "args": "abc"}}}}, "zed", "args"),
    ({"context_servers": {"s": {"command": {"path": "p", "env": [["A", "1"]]}}}}, "zed", "env"),
])
def test_cli_validate_reports_type_errors_without_traceback(write, capsys,
                                                            doc, client, field):
    src = write("in.json", doc)
    assert main(["validate", src, "--client", client]) == 1
    err = capsys.readouterr().err
    assert field in err
    assert "Traceback" not in err


def test_cli_merge_with_type_broken_zed_inputs(write, tmp_path, capsys):
    a = write("a.json", zed_doc({"path": "python", "args": 123}))
    b = write("b.json", {"context_servers": {
        "t": {"command": {"path": "node", "env": "oops"}}}})
    out = tmp_path / "merged.json"
    rc = main(["merge", a, b, "--from", "zed", "--client", "claude",
               "-o", str(out)])
    assert rc == 0
    merged = json.loads(out.read_text())
    assert merged["mcpServers"]["s"]["args"] == 123
    assert merged["mcpServers"]["t"]["env"] == "oops"
    assert "Traceback" not in capsys.readouterr().err


def test_cli_type_error_guard_convert(write, capsys, monkeypatch):
    def boom(*_a, **_k):
        raise TypeError("'int' object is not iterable")

    monkeypatch.setattr(cli, "convert", boom)
    src = write("in.json", {"mcpServers": {"s": {"command": "python"}}})
    rc = main(["convert", src, "--from", "claude", "--to", "vscode"])
    assert rc == 2
    err = capsys.readouterr().err
    assert "wrong type" in err
    assert "Traceback" not in err


def test_cli_type_error_guard_validate(write, capsys, monkeypatch):
    def boom(*_a, **_k):
        raise ValueError("dictionary update sequence element #0")

    monkeypatch.setattr(cli, "validate_config", boom)
    src = write("in.json", {"mcpServers": {"s": {"command": "python"}}})
    rc = main(["validate", src, "--client", "claude"])
    assert rc == 2
    err = capsys.readouterr().err
    assert "wrong type" in err
    assert "Traceback" not in err
