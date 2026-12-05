"""End-to-end CLI behaviour, including the foolproofing rules."""

import json

from mcp_config_converter.cli import main

from conftest import CLAUDE_DOC, CLINE_DOC


def run(argv):
    return main(argv)


def test_convert_to_stdout(write, capsys):
    src = write("in.json", CLAUDE_DOC)
    assert run(["convert", src, "--from", "claude", "--to", "vscode"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["servers"]["files"]["type"] == "stdio"


def test_convert_ambiguous_shape_needs_from(write, capsys):
    src = write("in.json", CLAUDE_DOC)
    assert run(["convert", src, "--to", "vscode"]) == 2
    assert "--from" in capsys.readouterr().err


def test_convert_detects_vscode_and_zed(write):
    from conftest import VSCODE_DOC, ZED_DOC
    src = write("in.json", VSCODE_DOC)
    assert run(["convert", src, "--to", "claude"]) == 0
    src = write("in2.json", ZED_DOC)
    assert run(["convert", src, "--to", "claude"]) == 0


def test_lossy_conversion_succeeds_but_reports(write, capsys):
    src = write("in.json", CLINE_DOC)
    assert run(["convert", src, "--from", "cline", "--to", "claude"]) == 0
    err = capsys.readouterr().err
    assert "alwaysAllow" in err


def test_strict_mode_refuses_lossy_conversion(write, tmp_path):
    src = write("in.json", CLINE_DOC)
    out = tmp_path / "out.json"
    rc = run(["convert", src, "--from", "cline", "--to", "claude",
              "--strict", "-o", str(out)])
    assert rc == 1
    assert not out.exists()


def test_jsonc_input_is_tolerated_and_reported(write, capsys):
    text = '{\n  // my servers\n  "servers": {\n    "x": {"command": "run",},\n  },\n}'
    src = write("in.json", text)
    assert run(["convert", src, "--to", "claude"]) == 0
    captured = capsys.readouterr()
    assert "tolerantly" in captured.err
    assert json.loads(captured.out)["mcpServers"]["x"]["command"] == "run"


def test_bad_json_reports_line_and_column(write, capsys):
    src = write("bad.json", '{\n  "mcpServers": {\n    "x": {"command": }\n  }\n}')
    assert run(["convert", src, "--from", "claude", "--to", "vscode"]) == 2
    err = capsys.readouterr().err
    assert "line 3" in err
    assert "hint" in err
    assert "Traceback" not in err


def test_unknown_client_lists_supported(write, capsys):
    src = write("in.json", CLAUDE_DOC)
    assert run(["convert", src, "--from", "claude", "--to", "emacs"]) == 2
    err = capsys.readouterr().err
    assert "emacs" in err and "zed" in err


def test_existing_output_needs_force_and_gets_backup(write, tmp_path, capsys):
    src = write("in.json", CLAUDE_DOC)
    out = tmp_path / "out.json"
    out.write_text('{"old": true}', encoding="utf-8")
    argv = ["convert", src, "--from", "claude", "--to", "vscode", "-o", str(out)]
    assert run(argv) == 2
    assert json.loads(out.read_text()) == {"old": True}
    assert run(argv + ["--force"]) == 0
    assert json.loads(out.read_text())["servers"]
    backup = tmp_path / "out.json.bak"
    assert json.loads(backup.read_text()) == {"old": True}
    assert "backed up" in capsys.readouterr().err


def test_output_same_as_input_is_refused(write):
    src = write("in.json", CLAUDE_DOC)
    rc = run(["convert", src, "--from", "claude", "--to", "vscode",
              "-o", src, "--force"])
    assert rc == 2
    assert json.loads(open(src).read()) == CLAUDE_DOC


def test_missing_input_file_is_a_clean_error(capsys):
    assert run(["convert", "/nonexistent/nope.json", "--to", "claude"]) == 2
    assert "Traceback" not in capsys.readouterr().err


def test_validate_ok_and_broken(write, capsys):
    good = write("good.json", CLAUDE_DOC)
    assert run(["validate", good, "--client", "claude"]) == 0
    bad = write("bad.json", {"mcpServers": {"x": {"args": "no"}}})
    assert run(["validate", bad, "--client", "claude"]) == 1
    assert "problem" in capsys.readouterr().err


def test_merge_combines_and_reports_loss(write, tmp_path):
    a = write("a.json", CLAUDE_DOC)
    b = write("b.json", {"mcpServers": {"git": {"command": "uvx", "args": ["mcp-server-git"]}}})
    out = tmp_path / "merged.json"
    assert run(["merge", a, b, "--from", "claude", "-o", str(out)]) == 0
    merged = json.loads(out.read_text())
    assert set(merged["mcpServers"]) == {"files", "weather", "git"}


def test_merge_collision_errors_without_suffix(write, tmp_path, capsys):
    a = write("a.json", CLAUDE_DOC)
    b = write("b.json", {"mcpServers": {"files": {"command": "other"}}})
    out = tmp_path / "merged.json"
    assert run(["merge", a, b, "--from", "claude", "-o", str(out)]) == 1
    assert not out.exists()


def test_merge_collision_with_suffix(write, tmp_path, capsys):
    a = write("a.json", CLAUDE_DOC)
    b = write("b.json", {"mcpServers": {"files": {"command": "other"}}})
    out = tmp_path / "merged.json"
    assert run(["merge", a, b, "--from", "claude", "--suffix", "-o", str(out)]) == 0
    merged = json.loads(out.read_text())
    assert merged["mcpServers"]["files"]["command"] == "npx"
    assert merged["mcpServers"]["files-2"]["command"] == "other"
    assert "files-2" in capsys.readouterr().err


def test_chinese_messages(write, capsys):
    src = write("in.json", CLINE_DOC)
    rc = run(["--lang", "zh", "convert", src, "--from", "cline", "--to", "claude"])
    assert rc == 0
    assert "转换损失" in capsys.readouterr().err
