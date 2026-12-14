"""An unprivileged stdio adapter for DuckGuard Server. No access to operator state."""

import argparse
import asyncio
import json
from pathlib import Path
from clients.duckguard import call
import gate
from firewall import advertised


async def run(origin, token_file, manifest):
    from mcp import types
    from mcp.server.lowlevel import Server
    from mcp.server.stdio import stdio_server

    rules = json.loads(manifest.read_bytes(), object_pairs_hook=gate.unique)
    gate.validate_rules(rules)

    async def tools(ctx, params):
        return types.ListToolsResult(
            tools=[
                types.Tool(
                    name=k, description=v["description"], inputSchema=advertised(v)
                )
                for k, v in rules["tools"].items()
            ]
        )

    async def invoke(ctx, params):
        try:
            if params.name not in rules["tools"] or any(
                x is not None
                for x in (params.task, params.input_responses, params.request_state)
            ):
                raise ValueError()
            gate.check_file(token_file)
            code, result = await asyncio.to_thread(
                call,
                origin,
                token_file.read_text().strip(),
                params.name,
                params.arguments if params.arguments is not None else {},
            )
            if code != 200:
                raise ValueError()
            return types.CallToolResult(
                content=[types.TextContent(type="text", text=gate.compact(result))]
            )
        except (ValueError, OSError, RecursionError, TypeError):
            return types.CallToolResult(
                isError=True,
                content=[
                    types.TextContent(
                        type="text",
                        text="Blocked or unconfirmed. Verify the destination before retrying.",
                    )
                ],
            )

    api = Server(
        "DuckGuard Server", version="0.3.0", on_list_tools=tools, on_call_tool=invoke
    )
    async with stdio_server() as (read, write):
        await api.run(read, write, api.create_initialization_options())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("origin")
    cli.add_argument("token_file", type=Path)
    cli.add_argument("manifest", type=Path)
    args = cli.parse_args()
    asyncio.run(run(args.origin, args.token_file, args.manifest))
