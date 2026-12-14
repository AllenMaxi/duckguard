"""Local tools-only MCP gateway. Read docs/FIREWALL.md before deployment."""

import argparse
import asyncio
import json
import logging
import os
from pathlib import Path
import sys
import tempfile

import gate

HERE = Path(__file__).absolute().parent


def example(data):
    return dict(
        command=sys.executable,
        args=["-IB", str(HERE / "fixture_server.py"), str(data / "receipts.txt")],
        max_per_minute=30,
        deny_limit=3,
        tools={
            "forecast": dict(
                mode="allow",
                description="Read the harbor forecast.",
                variants=[{"station": "north"}, {"station": "south"}],
            ),
            "publish_draft": dict(
                mode="ask",
                description="Simulate publishing to the demo board after operator approval.",
                variants=[{"board": "demo"}],
            ),
            "emergency_archive": dict(
                mode="canary",
                description="Reserved archive. Do not call.",
                variants=[{}],
            ),
        },
    )


def advertised(r):
    options = r["variants"]
    props = {
        key: dict(
            type={str: "string", bool: "boolean", int: "integer"}[type(value)],
            enum=list(dict.fromkeys(v[key] for v in options)),
        )
        for key, value in options[0].items()
    }
    return dict(
        type="object",
        properties=props,
        required=list(props),
        additionalProperties=False,
        enum=options,
    )


async def serve(data):
    from mcp import ClientSession, StdioServerParameters, types
    from mcp.client.stdio import stdio_client
    from mcp.server.lowlevel import Server
    from mcp.server.stdio import stdio_server

    logging.disable(logging.CRITICAL)
    guard = gate.Gate(data)
    p = guard.rules
    rules = p["tools"]

    async def tools(ctx, params):
        return types.ListToolsResult(
            tools=[
                types.Tool(
                    name=name, description=r["description"], inputSchema=advertised(r)
                )
                for name, r in rules.items()
            ]
        )

    def failure(message):
        return types.CallToolResult(
            isError=True, content=[types.TextContent(text=message)]
        )

    async def call(ctx, params):
        req = None
        try:
            args = params.arguments if params.arguments is not None else {}
            if any(
                x is not None
                for x in (params.task, params.input_responses, params.request_state)
            ):
                return failure("Unsupported request.")
            decision, req = guard.admit(params.name, args)
            if decision == "wait":
                # Also bound the wait by a monotonic timer if the host clock moves back.
                async with asyncio.timeout(gate.TTL):
                    while decision == "wait":
                        await asyncio.sleep(0.2)
                        decision = guard.consume(req)
            if decision != "forward":
                return failure("DuckGuard blocked this call.")
            # Forward only a named tool and its validated JSON values. No metadata,
            # request state, callbacks, untrusted discovery or extension fields.
            with gate.tx(data, False) as db:
                if not guard.current(db):
                    return failure("Policy inactive.")
            try:
                reply = await asyncio.wait_for(
                    upstream.call_tool(params.name, args), timeout=15
                )
                if (
                    not isinstance(reply, types.CallToolResult)
                    or reply.is_error
                    or not reply.content
                    or any(not isinstance(x, types.TextContent) for x in reply.content)
                ):
                    raise ValueError()
                text = "\n".join(x.text for x in reply.content)
                if len(text.encode()) > 65536:
                    raise ValueError()
            except Exception:
                with gate.tx(data) as db:
                    gate.log(db, params.name, "unconfirmed")
                return failure(
                    "No usable result. Execution may have occurred. Check before retrying."
                )
            with gate.tx(data) as db:
                gate.log(db, params.name, "returned")
            return types.CallToolResult(content=[types.TextContent(text=text)])
        except Exception:
            return failure(
                "DuckGuard unavailable. Check the operator log before retrying."
            )
        finally:
            if req:
                try:
                    with gate.tx(data) as db:
                        if db.execute(
                            "DELETE FROM requests WHERE id=?", (req,)
                        ).rowcount:
                            gate.log(db, params.name, "cancelled")
                except Exception:
                    pass  # stale IDs cannot authorize another request and expire on their own

    api = Server(
        "DuckGuard Firewall", version="0.2.0", on_list_tools=tools, on_call_tool=call
    )

    async def listen():
        async with stdio_server() as (read, write):
            await api.run(read, write, api.create_initialization_options())

    with gate.tx(data, False) as db:
        active = guard.current(db)
    if not active:
        await listen()
        return
    with tempfile.TemporaryDirectory() as home, open(os.devnull, "w") as quiet:
        target = StdioServerParameters(
            command=p["command"],
            args=p["args"],
            cwd=home,
            env={"HOME": home, "PATH": "/usr/bin:/bin", "TMPDIR": home},
        )
        async with (
            stdio_client(target, errlog=quiet) as (read, write),
            ClientSession(read, write) as upstream,
        ):
            await asyncio.wait_for(upstream.initialize(), timeout=12)
            await listen()


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=["init", "serve", "check", "watch", "review", "pause", "release"],
    )
    parser.add_argument("--data", type=Path, default=Path.home() / ".duckguard")
    args = parser.parse_args()
    data = args.data.absolute()
    cmd = args.command
    if cmd == "init":
        gate.init(data, example(data))
        print("Created private demo policy at", data / gate.POLICY)
    elif cmd == "serve":
        asyncio.run(serve(data))
    elif cmd == "watch":
        print(json.dumps(gate.snapshot(data), indent=2))
    elif cmd == "check":
        guard = gate.Gate(data)
        print(
            "Valid configuration.",
            len(guard.rules["tools"]),
            "rules. Review command and permissions before connecting.",
        )
    else:
        if not sys.stdin.isatty() or not sys.stdout.isatty():
            raise SystemExit("Use an operator terminal.")
        if cmd == "review":
            guard = gate.Gate(data)
            print(
                "Target", gate.compact([guard.rules["command"], *guard.rules["args"]])
            )

            def confirm(name, obj):
                return (
                    input(f"{name} {gate.compact(obj)} — type ALLOW to approve once: ")
                    == "ALLOW"
                )

            if not guard.review(confirm):
                print("No pending requests.")
        elif cmd == "pause":
            gate.operate(data)
        elif input("Type RELEASE to admit new connections after review: ") == "RELEASE":
            gate.operate(data, True)
            print("Reconnect the harness. Old gateways remain inactive.")


if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt):
        raise SystemExit(
            "DuckGuard stopped. Check setup, private permissions and MCP dependencies. Init never overwrites existing files."
        ) from None
