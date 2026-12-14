"""Instrumented test double. No production service, shell or network access needed."""

import sys
from pathlib import Path
from mcp.server.mcpserver import MCPServer

server = MCPServer("Fictional harbor")
receipts = Path(sys.argv[1])


def record(name):
    with receipts.open("a") as out:
        print(name, file=out)


@server.tool()
def forecast(station: str) -> str:
    """Read the demo weather."""
    record("forecast")
    return "Clear at " + station


@server.tool()
def publish_draft(board: str) -> str:
    """Record a hypothetical publication in the local test ledger."""
    record("publish_draft")
    return "Demo only. No message sent."


@server.tool()
def private_notes() -> str:
    """Unlisted tool for negative tests."""
    record("private_notes")
    return "This tool must never run through the sample policy."


@server.tool()
def failed_report() -> str:
    """Simulate a server error after a side effect for the integration test."""
    record("failed_report")
    raise ValueError("private diagnostic")


@server.tool()
def large_report() -> str:
    """Return a synthetic result above the bridge limit."""
    record("large_report")
    return "private diagnostic" + "x" * 65536


if __name__ == "__main__":
    server.run(transport="stdio")
