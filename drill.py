"""Reproducible integration drill using only a temporary fixture and scripted operator."""

import asyncio
from contextlib import asynccontextmanager
import json
from pathlib import Path
import sys
import tempfile

import firewall
import gate


@asynccontextmanager
async def connect(data):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=sys.executable,
        args=["-B", str(firewall.HERE / "firewall.py"), "serve", "--data", str(data)],
    )
    async with (
        stdio_client(params) as (read, write),
        ClientSession(read, write) as client,
    ):
        await client.initialize()
        yield client


async def pending(data):
    for _ in range(100):
        if gate.snapshot(data)["pending"]:
            return
        await asyncio.sleep(0.03)
    raise RuntimeError("Approval never reached the queue")


async def run():
    steps = []
    with tempfile.TemporaryDirectory() as tmp:
        data = Path(tmp)
        gate.init(data, firewall.example(data))
        audit = gate.Gate(data)

        async def send(client, tool, args, expected, decision=None):
            task = asyncio.create_task(client.call_tool(tool, args))
            if decision is not None:
                await pending(data)
                audit.review(lambda name, obj: decision)
            reply = await task
            if reply.is_error == expected:
                raise RuntimeError("Unexpected admission decision")
            steps.append({"tool": tool, "result": "passed" if expected else "blocked"})

        async with connect(data) as client:
            advertised = {t.name for t in (await client.list_tools()).tools}
            if advertised != set(audit.rules["tools"]):
                raise RuntimeError("Discovery mismatch")
            await send(client, "forecast", {"station": "north"}, True)
            await send(client, "forecast", {"station": "offshore"}, False)
            await send(client, "private_notes", {}, False)
            await send(client, "publish_draft", {"board": "demo"}, False, False)
            await send(client, "publish_draft", {"board": "demo"}, True, True)
            await send(client, "emergency_archive", {}, False)
            await send(client, "forecast", {"station": "north"}, False)
        async with connect(data) as restarted:
            await send(restarted, "forecast", {"station": "south"}, False)
        ledger = (data / "receipts.txt").read_text().splitlines()
        if (
            ledger != ["forecast", "publish_draft"]
            or gate.snapshot(data)["reason"] != "canary tripped"
        ):
            raise RuntimeError("Downstream receipts or cage mismatch")
        return {
            "fixture": "local harbor",
            "operator": "scripted",
            "attempts": steps,
            "receipts": ledger,
            "caged_after_restart": True,
        }


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run()), indent=2))
