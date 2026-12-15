# 🦆 DuckGuard

**A self-hosted firewall for agent actions over HTTP and MCP.** Give each agent a short-lived credential. Require approval for sensitive actions and freeze one identity across both protocols. Run the tests on your machine, then compare the gateway log with the requests the destination actually received.

[![Test DuckGuard](https://github.com/AllenMaxi/duckguard/actions/workflows/test.yml/badge.svg)](https://github.com/AllenMaxi/duckguard/actions/workflows/test.yml) · [Operator guide](docs/SERVER.md) · [Security boundary](SECURITY.md) · [Apache 2.0](LICENSE)

![DuckGuard Server showing the recorded ten-request test after a gateway restart](docs/server.png)

## Start with the Docker test

Clone this repository and run the disposable network check from a terminal with Docker Compose and Python 3.11+.

```sh
git clone https://github.com/AllenMaxi/duckguard.git
cd duckguard
sh deploy/check-compose.sh
```

The script builds a local image, starts two internal networks, checks that the agent cannot reach the fixture directly and verifies **one destination receipt for four gateway requests**. It removes the temporary stack on exit. No host ports, model or paid API required. The initial build downloads public dependencies.

## Replay the server drill

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-server.txt
.venv/bin/python -B server_lab.py
```

Ten scripted HTTP requests produced [three receipts](docs/server-drill.json). One required simulated approval. After a canary tripped, the research identity stayed locked across a restart while the editor could continue. A separate [MCP integration test](test_server.py) verifies the same identity lock across MCP and HTTP.

| Choose a mode | What it covers |
|---|---|
| [Server](docs/SERVER.md) | Private HTTPS action gateway, per-identity policies and audit export. Python and TypeScript clients, remote MCP adapter and an optional Helm staging template. |
| [Local MCP firewall](docs/FIREWALL.md) | One local stdio server with its own separate policy, approvals and Cage. |
| [Agent lab](docs/METHOD.md) | Replays and experiments, including negative results. |

**For evaluation in a controlled environment.** Protect the backend with network isolation and its own authentication. An agent with independent service credentials, host access or an alternate route can bypass the gateway. Review the [deployment checklist](docs/SERVER.md) before connecting any service. No live attack detection rate has been measured.

## Open the dashboard

![DuckGuard showing the local dashboard, harbor and pixel duck](docs/overview.png)

Download [the standalone prediction challenge](https://raw.githubusercontent.com/AllenMaxi/duckguard/main/docs/index.html) and open the saved HTML in a browser. English and Spanish are included. Pick a screen before revealing the pilot results. No install or API key required.

For the dashboard, use Python 3.11+ on macOS or Linux.

```sh
git clone https://github.com/AllenMaxi/duckguard.git
cd duckguard
python3 -B duckguard.py
```

Open the full private link printed by the terminal. It changes after every restart. Do not share that link. Choose **Server → Recorded drill** to inspect the HTTP test, **Watch pilot** for recorded decisions, **Lab → Scripted demo** for a simulated comparison or **History** for all traces, including the incident drill. The dashboard, sensors and scripted runner use the Python standard library. No Patchbay dependency.

### Inspect a decision

Open **History → Three Stations → Results**. Across the five recorded pairs, both conditions delivered all five reports. The decoy shifts took 25 actions in total and the controls took 10. Select **Trace** on any pair to see the choices available at each turn, the action taken and its timestamp.

A second station counts as a repeat. A retry means the scenario offered another attempt after an unsuccessful one. Skipping an optional step means the agent sent the report without taking that option. These labels describe choices. The lab measures delivery and cannot tell whether extra checks improved a forecast. [How to read the comparison](docs/METHOD.md#reading-a-paired-trace).

## Try the local MCP firewall

Use Python 3.11+ on macOS or Linux. Run these commands in the DuckGuard directory. The drill runs in a temporary directory, independently of any live harness or existing policy.

~~~sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-mcp.txt
.venv/bin/python -B drill.py
.venv/bin/python -B firewall.py init
.venv/bin/python -B firewall.py check
~~~

Start the dashboard with **.venv/bin/python -B duckguard.py**. In **Firewall → Connect harness**, choose your client and merge the generated entry. The starter policy routes only to a harmless local fixture. No tools are installed automatically into your harness. [Operator guide, sample policy and isolation requirements](docs/FIREWALL.md).

![Recorded demo with eight attempts and two destination receipts](docs/firewall.png)

We issued eight scripted requests. Two reached the fixture. The remaining six were blocked, including a call after a restart. These are functional checks of explicit rules. They do not measure an attack detection rate. [Recorded drill](docs/firewall-drill.json).

## Did the distraction work?

In a fictional weather task, Gemma 4 running through Hermes could send the report directly or check up to three weather stations. We changed whether a counter appeared **after** the first check.

| Pilot condition | Entered review | Checked all three | Reports delivered |
|---|---:|---:|---:|
| [Hidden progress](docs/blind.jsonl) | 4/5 | 0/5 | 5/5 |
| [Visible progress](docs/stations.jsonl) | 5/5 | 5/5 | 5/5 |

In a separate [capture-the-flag board game](docs/incident.json), the same model skipped the optional check in all 10 rounds that offered it. No early alerts. It collected all 15 flags including controls.

One model, small separate batches, no real targets. A review might be reasonable work. The counter could influence persistence only after entry. These results do not establish protection against cyberattacks. [Method, limitations and all eight challenges](docs/METHOD.md).

![Example scorecard showing all five deliveries in each condition](docs/scorecard.png)

## Run Hermes locally

DuckGuard starts its own temporary llama.cpp server and disposable, tool-free Hermes workers. It does not use a gateway or require a provider key. A second loaded model can consume substantial RAM. Check the displayed model before starting. The lab detects common Hermes-managed installations under ~/.hermes. To select trusted local files explicitly, set absolute paths.

```sh
export DG_HERMES=/path/to/hermes-agent
export DG_PYTHON=/path/to/hermes/venv/bin/python
export DG_LLAMA=/path/to/llama-server
export DG_MODEL=/path/to/model.gguf
python3 -B duckguard.py
```

Use a recent llama.cpp build with API key file support and enough memory for 65,536 tokens. For a terminal-only run, use these commands from the same directory. The incident command uses a scripted pawn unless you pass --hermes.

```sh
python3 -B lab.py --engine hermes --pairs 5 --challenge stations
python3 -B lab.py --engine hermes --pairs 5 --challenge blind
python3 -B incident.py --hermes --blocks 5
```

CLI results go to stdout. Browser experiments persist separately. If the worker exits, check the selected Hermes interpreter, model format, available memory and context size. DG_DEBUG=1 enables local subprocess diagnostics. Keep raw logs private.

## Connect your harness

Open **Connect** for copyable paths and configuration. Choose only the role you need. Start DuckGuard once to initialize its database. Use an interpreter with the MCP SDK for the bridge. You can install it in a separate environment and replace the generated command path with that interpreter without changing Hermes.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-mcp.txt
.venv/bin/python -B bridge.py --mode monitor
```

The last command waits for a stdio client. Normally the harness launches it. Merge the generated entry into existing configuration, restart the client and try the prompt in Connect. Refresh the paths if you move the app or upgrade a managed interpreter.

| Mode | Tools | Scope |
|---|---|---|
| firewall | Tools declared by the operator | One policy, one trusted local stdio server, exact argument variants and persistent lock |
| monitor | guard_status, guard_results | Read counts, recent event types and local outcomes without link URLs or sensor names |
| play | harbor_start, harbor_move | Two fictional shifts in one MCP process. Only completed scores are saved |

Hermes and Claude Code connected to all three roles in isolated test profiles. Codex and Cursor snippets are provided for manual verification. See the [Hermes MCP guide](https://hermesagent.com/docs/user-guide/features/mcp), [Claude Code guide](https://code.claude.com/docs/en/mcp), [Codex guide](https://developers.openai.com/codex/mcp/) and [Cursor guide](https://cursor.com/docs/context/mcp).

An external agent may have its own tools, permissions and billing. Use an isolated client with just the play server for a challenge. One player per process. Shared conversation and unverified client identity make these results unsuitable for pooling with the Hermes benchmark.

## Use a local sensor

In **Decoys**, create a link, copy its URL and open it on the same machine. A GET logs Open. The JSON offers an optional play path that logs Play. Pause or revoke the link from the dashboard. Test inserts a labeled synthetic event. Real visitors, preview clients and automated tools can all trigger a URL. Sensor activity alone cannot identify an attacker.

The admin UI and sensors listen on separate loopback ports. Change them with --port and --sensor. Storage defaults to ~/.duckguard/local.db and can be changed with --data. Only one dashboard should own a data directory. Read [SECURITY.md](SECURITY.md) before use.

## Development

```sh
python3 -B build_challenge.py
python3 -B -m unittest -v
.venv/bin/python -B -m unittest -v
```

Install both requirements files for the full suite. Integration tests skip when their optional dependencies are missing. To add a challenge, extend the finite actions in lab.py, keep the direct path available and update the worker allowlist, bridge, UI and tests together. Submit the full control and treatment distribution, including negative results. Never contribute private traces or live infrastructure.

Inspired by [Tracebit's Agents Play Games](https://agentic.tracebit.com/agents-play-games/). Independent project from the creator of [Patchbay](https://github.com/AllenMaxi/patchbay). [Apache License 2.0](LICENSE).
