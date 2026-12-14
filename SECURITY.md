# Security boundary

## DuckGuard Server

This is an early release for private evaluation. Use the [staging checklist](docs/SERVER.md). Only explicit HTTP actions and calls via the remote adapter share the server's admission checks. Never expose the dashboard or the Docker lab. Use a private, rate-limited TLS ingress, one trusted operator, separate agent credentials and a backend that rejects independent access. Untrusted callers must have no access to the operator account, policy, storage, control plane, alternate service credentials or deployment labels.

The server checks permissions before dispatch. Tokens are transferable bearer secrets. A stolen token can exercise the same authority as its owner until expiry or revocation. No proof of model identity, distributed locks, rollback, protection against resource exhaustion or automatic process termination is provided. Authorized responses may still contain sensitive data or malicious instructions. Require least privilege at the service as well. Limit both ingress and egress, restrict DNS and confirm behavior with destination logs. Operator files and local audit logs are mutable. A preview can change local admission state.

## Local dashboard and lab

The dashboard and lab are designed for a trusted, single-user workstation. Keep both local ports on loopback. Do not tunnel, reverse-proxy, forward or expose the dashboard, sensor service or inference server. The dashboard API requires a new random bearer token each time the server starts. Open the full private terminal link. The browser removes the token from the URL and keeps it in tab session storage. Never share the link, terminal output or browser state. Restart to invalidate all sessions. The static shell and standalone public challenge need no authorization. Anyone with access to this OS account, terminal or browser may still obtain access.

Only use decoys in environments you own or are authorized to test. No production credentials, real access grants, attribution or automated retaliation. Sensors record a link ID, local name, challenge, action, sequence and time. No request bodies, remote IPs or headers are saved by the sensor. The event budget is 90 accepted events per minute. Test events count toward this budget. Review the dashboard while it is running. Notifications are in-app only. No guarantee of delivery, timing or coverage.

The local SQLite database retains up to 32 links, the latest 200 sensor events and bounded experiment history. Browser saves trim to 100 runs and MCP play saves keep up to 25 external scores. Revocation does not erase existing events. For disposable tests use a dedicated --data directory. Do not publish it. Scorecards and exported runs include model filenames and outcomes. Review before sharing.

Use trusted Hermes source, model files, Python and llama.cpp binaries. The worker starts with an empty profile, restricted environment, no agent tools and a Python audit hook limiting socket connections to private inference. These are defense-in-depth measures, not an OS sandbox for untrusted code. The optional MCP bridge only exposes the tools of the selected role. It does not constrain other client capabilities.

Please report vulnerabilities privately to the maintainer using GitHub private vulnerability reporting if enabled. Keep credentials and reproduction details out of public issues.

## MCP firewall

Read the [operator guide](docs/FIREWALL.md) before deployment. The MCP client may submit untrusted choices. The host, SDK, policy, environment, interpreter, upstream server and human operator must be trusted. The firewall is a tool authorization boundary, not a process or network sandbox. A model with unrestricted shell, direct service access, local browser control or access to the operator account can bypass it. Keep other routes disabled. Do not mount credentials or writable policy files into the agent sandbox.

Authorization is evaluated at admission. Already admitted or in-flight work may finish. There is no rollback or guarantee of exactly-once execution. Never retry a timed-out write blindly. The gateway is unsuitable for untrusted servers, multi-tenant service, hostile OS users, denial of service protection, or tools accepting arbitrary programs. Model-visible text can still contain malicious instructions or sensitive data. Limit tool capabilities and use a least-privilege upstream account.
