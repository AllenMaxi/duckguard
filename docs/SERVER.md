# DuckGuard Server · staging guide

Use this gateway to put a small set of approved JSON actions behind one private service. Start with a low-risk read, a test account and a dedicated environment. This version has one trusted operator, one backend origin and a single gateway replica. The lab runs without paid APIs. Operators provide their own compute, storage, TLS and operational controls.

## Three checks before connecting a real service

1. **Run the scripted client.** From the repository root, install Python 3.11+ and use the following commands. The temporary server is local. No production config is loaded.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-server.txt
.venv/bin/python -B server_lab.py
```

The [destination log](server-drill.json) shows three receipts in ten scripted requests. The operator approved one draft. A canary suspended research through a restart, the editor could still read and revocation invalidated the editor key. The dashboard's **Server → Recorded drill** displays those same results. The HTTP status codes describe this script only.

2. **Verify network separation.** With Docker Compose v2 or newer and Python 3, run `sh deploy/check-compose.sh`. It builds a local image, starts a uniquely named temporary stack and cleans it up on exit. The test checks the known fixture address from the isolated agent container, verifies four gateway decisions and requires exactly one receipt. No host ports are published. To inspect the demo manually, use `docker compose up -d --build --wait gateway` and `docker compose exec gateway python server.py status --root /state/server`. Stop with `docker compose down`. The demo identity expires after an hour. Its volumes persist until explicitly discarded.

3. **Prove the boundary in your environment.** Put clients and backend on different networks. Allow only the gateway to reach the protected endpoint. Give the service a dedicated least-privilege credential and require it on every endpoint. Remove direct connectors, other valid credentials, shared folders and alternate routes. Run agents as unprivileged isolated workloads without host networking, cloud metadata access, administration rights or the Docker socket. Keep operator files outside their environment. Recheck effective connectivity after every infrastructure change. The demo's private container networks are one example. A general-purpose hostile-code sandbox requires independent isolation.

## Configure a private endpoint

The Compose stack uses lab-only HTTP on two internal networks. For other deployments use `server.py serve`. It requires a pinned HTTPS backend origin and certificates on any non-loopback listener. Use a private ingress with authentication, body and header limits, connection deadlines and rate limits. Keep the gateway off the public Internet. Never forward the dashboard or sensor port.

Copy [the policy](../deploy/policy.json) to a private directory. Replace `https://weather.invalid` with a single trusted HTTPS origin without a trailing slash. Define a fixed POST path and a list of safe response fields per action. Replace the example roles, arguments and descriptions. Treat policy contents as visible to authorized operators and agent manifests. No credentials in policy. Configure this before initialization.

```sh
umask 077
mkdir -p "$HOME/.duckguard"
cp -n deploy/policy.json "$HOME/.duckguard/staging.json"
# Edit staging.json before continuing.
.venv/bin/python server.py init --policy "$HOME/.duckguard/staging.json"
.venv/bin/python server.py status
```

Initialization creates `~/.duckguard/server` once. The active file is now `~/.duckguard/server/policy.json`. A custom `--root` names that server directory. The private dashboard uses `<dashboard data>/server` and can read this state when run by the same trusted operator. It does not own the gateway or connect remotely to Docker. The **Local state** tab shows permissions, recent events and Cage status. It cannot verify that clients use the gateway.

Provision a private backend bearer secret (32–512 characters, letters, digits or `._~-`) as a regular file owned by the operator at mode 0600 under a private 0700 directory. Protect the private TLS key independently. Supply a valid server certificate and a trusted CA. Use the same origin as the stored policy. These are sample paths.

```sh
.venv/bin/python server.py serve --origin https://weather.invalid \
  --key-file "$HOME/.duckguard/backend.key" \
  --cert /secure/gateway.crt --cert-key /secure/gateway.key \
  --listen 127.0.0.1 --port 8844 --preview
```

**Preview** runs admission, approvals, rate limits and Cage against local state. Allowed calls return `{"preview":true}` without contacting the backend. Use a separate staging root. Preview can change its own lock state. Only remove `--preview` after verifying routes, certificate trust, upstream permissions and intended responses. Never silently retry a write. A timeout, client disconnect or lost response may occur after a side effect.

## Identity and operator workflow

Issue one identity per workload. The token is an opaque bearer credential. Possession permits that identity's actions until expiry or revocation. Keep it out of prompts, arguments, URLs, logs and source control. The following example redirects the one-time output to a private file for secure distribution. Deliver only that token to the corresponding workload via your secret manager. Do not mount the operator directory.

```sh
umask 077
.venv/bin/python server.py issue research --ttl 900 > "$HOME/.duckguard/research.token"
.venv/bin/python server.py review editor
.venv/bin/python server.py pause research
.venv/bin/python server.py revoke research
.venv/bin/python server.py status
.venv/bin/python server.py export
```

- One current token per agent. Default TTL is 15 minutes, maximum 24 hours. Issuing another invalidates the first and cancels pending approvals. Only a policy-bound hash and expiry are stored in the database. Keep clocks synchronized.
- `allow` matches an exact JSON variant. `ask` waits up to 45 seconds for one operator confirmation. Check the displayed identity, origin, endpoint and arguments. Only `ALLOW` accepts it. `canary` has no backend route. A call to it freezes that identity. Denial and rate budgets are separate per identity. Anyone holding that credential can deliberately trip its lock.
- `pause` freezes admission and invalidates pending requests. `revoke` also invalidates the credential. Investigate before running `server.py release research` and typing `RELEASE`. A paused token can work again after release if still valid. A revoked token cannot. Reissuing a token alone never lifts Cage. This does not terminate processes or cancel operations already dispatched.
- `export` emits bounded JSON Lines for collection. Deduplicate by installation, agent and sequence. Each agent keeps the latest 500 records. Record failures before authentication are summarized on stderr without request bodies. Forward logs to independent storage for durable auditing. Local files are mutable by the operator.
- Stop the gateway for policy changes. Back up the private state securely, review changes and rotate all tokens. Changes invalidate active policy fingerprints. Use a new root for roster changes and retire previous workers. Never restore an old snapshot into service with old tokens or locks.
- `GET /healthz` reports local readiness. It never contacts the backend. The gateway rejects admission on unavailable state. There is no automatic bypass, distributed coordination or high availability.

## Connect a client

Send `POST /v1/actions/forecast` with `Authorization: Bearer <agent token>` and `Content-Type: application/json`. The body must be an object with a fixed content length of at most 8192 bytes. The sample research action accepts `{"station":"north"}`. Browser-origin requests, duplicate keys, query strings, compressed bodies and chunked requests are unsupported. Keep credentials server-side. The gateway rebuilds the upstream request from the exact policy match, sends its own service credential and projects only allowed scalar fields from an HTTP 200 JSON object. No redirects, caller headers or client-selected target URLs are forwarded.

- [Python client](../clients/duckguard.py) returns a status and result with `call(origin, token, "forecast", {"station":"north"})`.
- [TypeScript client](../clients/duckguard.ts) uses server-side fetch. Call `await callDuckGuard(origin, token, "forecast", {station:"north"})`.
- [MCP adapter](../remote_mcp.py) uses the same server identity and HTTP policy. Install `requirements-mcp.txt` in the client environment. Export just the selected role for tool discovery and transfer it separately. The manifest is advisory. The gateway independently enforces the active policy.

```sh
.venv/bin/python -c 'import json,pathlib; p=json.loads((pathlib.Path.home()/".duckguard/server/policy.json").read_text()); print(json.dumps(p["agents"]["research"]))' > research.json
```

In a trusted harness runtime, point the stdio entry to the client interpreter. Provide a private regular token file in a 0700 directory. Keep both paths inaccessible to untrusted tools. Example entry for a client supporting `mcpServers` follows.

```json
{"mcpServers":{"duckguard":{"command":"/opt/client/.venv/bin/python","args":["-B","/opt/client/remote_mcp.py","https://gateway.example.org:8844","/run/agent/research.token","/opt/client/research.json"]}}}
```

Allow a client deadline longer than the approval window plus transport time. Never expose a second direct connector. The older `firewall.py` local stdio mode has its own policy database. It shares no locks with this server. Use the remote adapter when HTTP and MCP must share a lock.

## Helm staging checklist

The [chart](../deploy/helm) is an opt-in starting point for an isolated namespace. Templates were linted and rendered. A live Kubernetes deployment still requires validation against your cluster.

1. Build the image from the reviewed checkout. Scan and pin your own image digest. Use a NetworkPolicy-capable CNI, reserved pod labels, restricted pod admission and RBAC that prevents workloads changing labels, mounts or policies. Confirm that other additive policies grant no broader access.
2. Provide an existing, exclusive SQLite-compatible persistent claim. Initialize `/state/server` on the mounted claim as UID 10001 with `python server.py init --root /state/server --policy /private/policy.json`. Pre-create a Secret containing `tls.crt`, `tls.key` and `backend`. Use a certificate valid for the private gateway hostname and ensure upstream certificates chain to a trusted root. Restart for secret rotation.
3. Render with `helm template duckguard deploy/helm --set image="$IMAGE_DIGEST",stateClaim="$CLAIM",credentials="$SECRET_NAME",origin="$HTTPS_ORIGIN"`. Review before deployment. Preview defaults to true. Use one replica only. No dashboard service is created.
4. Label only dedicated test pods `duckguard.io/agent=duckguard` and `duckguard.io/backend=duckguard` if the release is named duckguard. The chart allows the agent to reach the gateway on 8844, the gateway to reach the backend on 443, and standard kube-dns for both. Adjust DNS and service port mappings for your CNI. DNS itself may provide egress. Constrain it independently. Rehearse isolation and recovery before onboarding workloads.

See [OWASP REST security](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html), [Docker internal networks](https://docs.docker.com/reference/compose-file/networks/) and [Kubernetes NetworkPolicy limits](https://kubernetes.io/docs/concepts/services-networking/network-policies/).
