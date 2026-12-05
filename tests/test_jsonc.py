import pytest

from mcp_config_converter.jsonc import JsoncError, parse_jsonc


def test_strict_json_needs_no_tolerance():
    data, tol = parse_jsonc('{"a": 1}')
    assert data == {"a": 1}
    assert tol == []


def test_line_and_block_comments():
    text = """{
      // a note
      "mcpServers": {
        /* block
           comment */
        "x": {"command": "run"} // trailing
      }
    }"""
    data, tol = parse_jsonc(text)
    assert data["mcpServers"]["x"]["command"] == "run"
    assert tol == ["comments"]


def test_trailing_commas():
    data, tol = parse_jsonc('{"a": [1, 2,], "b": {"c": 3,},}')
    assert data == {"a": [1, 2], "b": {"c": 3}}
    assert tol == ["trailing_commas"]


def test_comment_like_text_inside_strings_survives():
    data, tol = parse_jsonc('{"url": "https://example.com/a//b", "s": "/* not a comment */"}')
    assert data["url"] == "https://example.com/a//b"
    assert data["s"] == "/* not a comment */"
    assert tol == []


def test_comma_like_text_inside_strings_survives():
    data, tol = parse_jsonc('{"s": "a,]", "t": ",}"}')
    assert data == {"s": "a,]", "t": ",}"}
    assert tol == []


def test_broken_json_reports_position():
    with pytest.raises(JsoncError) as excinfo:
        parse_jsonc('{\n  "a": 1,\n  "b": }\n}')
    assert excinfo.value.line == 3


def test_escaped_quotes_do_not_end_strings():
    data, _tol = parse_jsonc(r'{"s": "a\"//still string", "n": 1}')
    assert data["s"] == 'a"//still string'
