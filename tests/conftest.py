import json

import pytest

# A config in the shared mcpServers shape exercising the common subset
# plus Cline's extras.
CLAUDE_DOC = {
    "mcpServers": {
        "files": {
            "command": "npx",
            "args": ["-y", "@modelcontextprotocol/server-filesystem", "/home/user/docs"],
            "env": {"LOG_LEVEL": "info"},
        },
        "weather": {
            "command": "python3",
            "args": ["/opt/weather/server.py"],
        },
    }
}

CLINE_DOC = {
    "mcpServers": {
        "files": {
            "command": "npx",
            "args": ["-y", "@modelcontextprotocol/server-filesystem", "/home/user/docs"],
            "env": {"LOG_LEVEL": "info"},
            "disabled": False,
            "alwaysAllow": ["read_file", "list_directory"],
        }
    }
}

VSCODE_DOC = {
    "servers": {
        "files": {
            "command": "npx",
            "args": ["-y", "@modelcontextprotocol/server-filesystem", "/home/user/docs"],
            "env": {"LOG_LEVEL": "info"},
            "type": "stdio",
        }
    }
}

ZED_DOC = {
    "context_servers": {
        "files": {
            "command": {
                "path": "npx",
                "args": ["-y", "@modelcontextprotocol/server-filesystem", "/home/user/docs"],
                "env": {"LOG_LEVEL": "info"},
            },
            "settings": {"root": "/home/user/docs"},
        }
    }
}

REMOTE_CLAUDE_DOC = {
    "mcpServers": {
        "api": {"url": "https://mcp.example.com/sse"},
    }
}


@pytest.fixture
def write(tmp_path):
    def _write(name, doc):
        path = tmp_path / name
        if isinstance(doc, str):
            path.write_text(doc, encoding="utf-8")
        else:
            path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
        return str(path)
    return _write
