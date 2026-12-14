# DuckGuard Firewall · operator guide

DuckGuard sits between a trusted harness runtime and **one trusted local MCP stdio server**. It narrows which tool calls a model can request. The operator owns the process and database. Do not rely on this if the agent can execute arbitrary programs or edit the gateway. A model running as a tool-only client is the intended deployment. No approval or release tools exist on MCP or HTTP.

## Demo

From the checkout, with the Python MCP dependency installed as in the [README](../README.md), run the following.

```sh
.venv/bin/python -B drill.py
.venv/bin/python -B firewall.py init
.venv/bin/python -B firewall.py check
.venv/bin/python -B duckguard.py
```

Init is one-time and refuses to overwrite a policy. The bundled demo uses the interpreter running init. Run it with the interpreter that has the SDK. No live targets are involved. The dashboard reads current decisions in **Firewall**. **Replay drill** opens a separately labeled recording.

1. Choose **Connect harness → MCP firewall**. Merge the generated entry into your client, restart it and check the three tools. Hermes supports `hermes mcp test duckguard_firewall`. Claude Code supports `claude mcp get duckguard_firewall`. Codex and Cursor examples have not been tested end to end.
2. Ask for the forecast for station north. The fixture records only the tool name in receipts.txt. A different station such as offshore must be refused.
3. Ask to publish the demo draft to board demo. Run `.venv/bin/python -B firewall.py review` in a trusted, interactive operator terminal. Check the target, tool and exact arguments. Type ALLOW to approve once. Any other input rejects. The request expires after 45 seconds. Set a longer client timeout for approval workflows.
4. Trigger the demo canary emergency_archive only in a disposable profile. It is local to the gateway. New tool calls across connections sharing that data directory will be blocked. Use `firewall.py watch` to investigate. The lock persists after a restart.
5. The operator can also freeze manually with `firewall.py pause`. Resolve the incident, run `firewall.py release`, type RELEASE and reconnect the harness. Release starts fresh budgets. Old workers remain inactive.

Use a separate private directory per trust boundary. Pass the same absolute `--data /path/to/private-directory` to each firewall subcommand and the dashboard. Default is ~/.duckguard. The dashboard does not need to be running for enforcement. Policy loaded means a local configuration was found, not proof the harness is routing through it.

## Deploy your own server

Start with a disposable service account and a read-only test tool. Stop existing workers. Edit firewall.json in the data directory as the operator. Keep permissions at 0700 on the directory and 0600 on both firewall files. Use trusted absolute paths and fixed startup arguments. A command in this file runs with the operator's privileges. Never import another person's policy without reviewing it.

```json
{
  "command": "/absolute/path/to/trusted-server",
  "args": ["--stdio"],
  "max_per_minute": 30,
  "deny_limit": 3,
  "tools": {
    "weather": {
      "description": "Read public weather observations",
      "mode": "allow",
      "variants": [{"station":"north"},{"station":"south"}]
    },
    "post_summary": {
      "description": "Post the staged summary to the test board",
      "mode": "ask",
      "variants": [{"board":"test"}]
    },
    "reserved_archive": {
      "description": "Reserved. Do not invoke.",
      "mode": "canary",
      "variants": [{}]
    }
  }
}
```

Run check, restart and verify the destination log with allowed and denied test inputs. **Replace the original direct MCP entry**. Remove duplicate connectors, native tools and credentials that reach the same service. Keep the trusted harness and proxy outside the agent's writable workspace. Enforce separate OS permissions or an external sandbox if the agent can use a shell. Review upstream rights independently of DuckGuard. The policy follows the least privilege and complete mediation principles in [OWASP's guidance](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/).

## What the controls do

- **Shield** exposes only operator descriptions and complete argument variants. Keys and types must match, even for empty objects. Use strings, booleans or integers, with the same keys and types in each variant. All variants are visible to the client. Never put secrets in them. There are no wildcard or dynamic paths, arbitrary text, arrays or nested objects. Each ask decision belongs to one pending invocation, policy fingerprint and argument variant. Policy changes require reconnection.
- **Canary** blocks invocation of a reserved tool and freezes the policy. HTTP decoy hits are independent signals. They never lock the gateway automatically. This avoids pausing the agent on a URL preview.
- **Cage** keeps shared admission state in firewall.db. Unknown tools and argument mismatches count toward deny_limit in a rolling 60-second window. Exceeding max_per_minute also locks the policy. Cage invalidates pending requests. It does not kill processes, roll back actions, or disable non-MCP routes.
- **Watch** keeps the last 500 decision events, with the latest 50 on screen. Unknown names collapse to unlisted. Audit entries exclude raw parameters and results. The pending queue uses a variant index and expires logically after 45 seconds. The local log is neither tamper-proof nor a substitute for provider receipts.

The gateway starts one subprocess per connection using stdio, a temporary working directory and home, a restricted PATH and the SDK's default environment subset. No arbitrary environment pass-through. Configure service authentication independently using a trusted operator-managed launcher when required. Never put secrets in arguments. Only plain text results up to 64 KiB are returned. This limit applies after receiving the upstream response. Prompts, resources, task requests, non-text outputs and callbacks are not relayed. Treat every returned string as untrusted. A timeout, cancellation, oversized output or failed receipt may follow an actual side effect. Inspect upstream state before retrying.

[Security assumptions and reporting](../SECURITY.md) · [MCP tool guidance](https://modelcontextprotocol.io/specification/latest/server/tools)
