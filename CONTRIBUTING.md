**English** | [简体中文](CONTRIBUTING.zh-CN.md)

# Contributing

Thanks for your interest. This is a small, dependency-free tool and
the bar for changes is simple: conversions must never lose data
silently, and error messages must stay readable by someone who is
already annoyed at their config file.

## Development setup

```console
$ python3 -m venv .venv
$ .venv/bin/pip install -e . pytest
$ .venv/bin/python -m pytest -q
```

## Ground rules

- **Standard library only.** No new runtime dependencies, ever. The
  whole point is a tool you can drop anywhere Python 3.11+ runs.
- **Losses are data, not log noise.** Any change to parsing or
  emitting must keep the invariant that a dropped or altered field
  produces a `ConversionIssue`. If you add support for a field, add
  the loss case for the clients that lack it in the same change.
- **Format shapes live in `core.CLIENTS` as data.** A new client is
  usually a new entry there plus parse/emit handling if its style is
  new — and tests pinning its documented shape.
- **Every user-facing string is bilingual.** Add both the English and
  the Chinese text in `messages.py` / the issue constructors; a
  message that only exists in one language is a bug.
- **Tests for behaviour, not implementation.** Round-trips, loss
  cases, and CLI exit codes are the contract. The all-pairs round-trip
  property test in `tests/test_core.py` must keep passing for the
  common subset.

## Pull requests

- One topic per PR, with tests. Say in the description which client
  shapes you verified against (link the client's docs if you changed
  a shape — formats drift, and a stale shape is worse than none).
- Run the full suite before pushing; CI runs it on Python 3.11 and
  3.12.
