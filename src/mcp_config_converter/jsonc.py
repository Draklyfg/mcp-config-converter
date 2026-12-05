"""Tolerant JSON parsing for real-world client config files.

VS Code settings-style files routinely contain ``//`` comments,
``/* */`` comments and trailing commas. Strict ``json.loads`` rejects
all three, which makes for a useless error message when the file is
otherwise fine. This module strips those two things — carefully,
string literals are never touched — and reports what it had to fix so
the CLI can tell the user the input needed tolerance. Output is always
written with the strict encoder, never through here.
"""

import json


class JsoncError(ValueError):
    """JSON that even the tolerant parser cannot make sense of."""

    def __init__(self, message, line, col):
        super().__init__(message)
        self.message = message
        self.line = line
        self.col = col


def _strip_comments(text):
    """Remove // and /* */ comments outside string literals.

    Returns (cleaned_text, comments_removed).
    """
    out = []
    i = 0
    n = len(text)
    in_string = False
    removed = False
    while i < n:
        ch = text[i]
        if in_string:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_string = False
            i += 1
            continue
        if ch == '"':
            in_string = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            removed = True
            # Skip to (but not including) the newline, keep line numbers stable.
            while i < n and text[i] != "\n":
                i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            removed = True
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                if text[i] == "\n":
                    out.append("\n")  # keep line numbers stable
                i += 1
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out), removed


def _strip_trailing_commas(text):
    """Remove commas that directly precede a closing } or ] (outside strings)."""
    out = []
    i = 0
    n = len(text)
    in_string = False
    removed = False
    while i < n:
        ch = text[i]
        if in_string:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_string = False
            i += 1
            continue
        if ch == '"':
            in_string = True
            out.append(ch)
            i += 1
            continue
        if ch == ",":
            j = i + 1
            while j < n and text[j] in " \t\r\n":
                j += 1
            if j < n and text[j] in "}]":
                removed = True
                i += 1
                continue
        out.append(ch)
        i += 1
    return "".join(out), removed


def parse_jsonc(text):
    """Parse JSON-with-comments.

    Returns (data, tolerance) where tolerance is a list containing
    "comments" and/or "trailing_commas" for each fix that was needed,
    empty when the input was strict JSON already.
    Raises JsoncError with line/column for genuinely broken input.
    """
    cleaned, had_comments = _strip_comments(text)
    cleaned, had_trailing = _strip_trailing_commas(cleaned)
    tolerance = []
    if had_comments:
        tolerance.append("comments")
    if had_trailing:
        tolerance.append("trailing_commas")
    try:
        return json.loads(cleaned), tolerance
    except json.JSONDecodeError as exc:
        raise JsoncError(exc.msg, exc.lineno, exc.colno) from exc
