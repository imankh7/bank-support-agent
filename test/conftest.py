import pytest

from bank_agent import mcp_client, mcp_server

REAL_SERVER = mcp_client.server


@pytest.fixture(autouse=True)
def in_memory_mcp(monkeypatch):
    monkeypatch.setattr(mcp_client, "server", lambda: mcp_server.mcp)
