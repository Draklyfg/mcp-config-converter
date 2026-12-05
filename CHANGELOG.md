**English** | [简体中文](CHANGELOG.zh-CN.md)

# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/).

## [0.1.1] - 2026-12-05

### Fixed

- Zed `args` given as a string was silently split into individual
  characters during parsing (`"abc"` became `["a", "b", "c"]`), and a
  dict became its keys. Zed entries are now parsed exactly like the
  flat formats: `args`/`env` values are kept verbatim, and
  `validate` reports the wrong type instead of the value being
  quietly rewritten.
- Zed `env` given as a list of pairs was silently converted into an
  object with `dict(...)`, masking a broken config. It is now kept
  verbatim and flagged by `validate`, like every other client shape.
- A Zed `command` that is not an object (e.g. a plain string) was
  dropped without a word; it is now preserved and reported as a
  conversion loss.
- Wrong-typed field values could crash the CLI with a traceback
  (e.g. Zed `args: 123` raised `TypeError`, Zed `env: "ab"` raised
  `ValueError`). Type errors anywhere in `convert`, `validate` or
  `merge` now produce the standard plain-language error and exit
  code 2.

## [0.1.0] - 2026-12-05

### Added

- `convert` between six client formats: Claude, Cursor, Windsurf,
  Cline, VS Code and Zed, with auto-detection where the shape is
  unambiguous.
- Loss reporting: every field with no equivalent in the target client
  is printed (Cline's `alwaysAllow`/`disabled`, remote URLs headed
  for Zed, Zed's `settings`, unknown fields), and `--strict` refuses
  lossy conversions.
- Field renames that preserve meaning are reported as alterations
  (e.g. `url` → `serverUrl` for Windsurf).
- `validate` with structural checks: missing command/URL, non-list
  `args`, non-string `env` values, case-only duplicate names, fields
  the chosen client ignores.
- `merge` for combining two config files, with explicit collision
  errors or `--suffix` renaming.
- Tolerant JSONC reading (comments and trailing commas) with a note
  when tolerance was needed; output is always strict JSON.
- Overwrite protection: `--force` required for existing outputs, a
  `.bak` backup is made first, and the input file can never be the
  output.
- Bilingual messages (English / 简体中文) via `--lang` or
  `MCP_CONFIG_LANG`.

### Fixed

- Top-level keys outside the server map (e.g. Claude Desktop's
  `preferences`) were silently dropped by `convert` and `merge`,
  which then reported "no conversion losses". They are now carried
  into the output verbatim, with a note printed for each; a key that
  collides with the target's server-map key is reported as a loss
  instead of being overwritten, and `--strict` refuses it.
- `validate` now points at the likely fix when a top-level key looks
  like a typo of the server-map key (`mcpServer` for `mcpServers`),
  instead of only reporting the key as missing or unknown.
