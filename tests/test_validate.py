from mcp_config_converter.core import validate_config


def texts(problems):
    return " | ".join(en for en, _zh in problems)


def test_good_configs_pass():
    from conftest import CLAUDE_DOC, CLINE_DOC, VSCODE_DOC, ZED_DOC
    assert validate_config(CLAUDE_DOC, "claude") == []
    assert validate_config(CLINE_DOC, "cline") == []
    assert validate_config(VSCODE_DOC, "vscode") == []
    assert validate_config(ZED_DOC, "zed") == []


def test_missing_command():
    doc = {"mcpServers": {"broken": {"args": ["x"]}}}
    problems = validate_config(doc, "claude")
    assert "neither 'command'" in texts(problems)


def test_args_not_a_list():
    doc = {"mcpServers": {"x": {"command": "run", "args": "--fast"}}}
    assert "'args' must be a list" in texts(validate_config(doc, "claude"))


def test_args_item_not_string():
    doc = {"mcpServers": {"x": {"command": "run", "args": ["ok", 42]}}}
    assert "args[1] is not a string" in texts(validate_config(doc, "claude"))


def test_env_value_not_string():
    doc = {"mcpServers": {"x": {"command": "run", "env": {"PORT": 8080}}}}
    problems = validate_config(doc, "claude")
    assert "env['PORT'] is not a string" in texts(problems)


def test_env_not_an_object():
    doc = {"mcpServers": {"x": {"command": "run", "env": ["A=1"]}}}
    assert "'env' must be an object" in texts(validate_config(doc, "claude"))


def test_wrong_client_shape_is_called_out():
    from conftest import VSCODE_DOC
    problems = validate_config(VSCODE_DOC, "claude")
    assert "another client" in texts(problems)


def test_unknown_field_warns_for_client():
    doc = {"mcpServers": {"x": {"command": "run", "alwaysAllow": ["a"]}}}
    problems = validate_config(doc, "cursor")
    assert "alwaysAllow" in texts(problems)
    # ... but the same field is fine for Cline.
    assert validate_config(doc, "cline") == []


def test_case_only_duplicate_names():
    doc = {"mcpServers": {"Files": {"command": "a"}, "files": {"command": "b"}}}
    assert "only by letter case" in texts(validate_config(doc, "claude"))


def test_zed_missing_path():
    doc = {"context_servers": {"x": {"command": {"args": []}}}}
    assert "command.path" in texts(validate_config(doc, "zed"))


def test_top_level_not_object():
    assert validate_config([], "claude")


def test_every_problem_is_bilingual():
    doc = {"mcpServers": {"x": {"args": "no", "env": {"A": 1}}}}
    for en, zh in validate_config(doc, "claude"):
        assert en and zh and en != zh
