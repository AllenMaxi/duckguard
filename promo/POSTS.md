# LinkedIn

I gave an AI agent ten chances to take the bait. It ignored all ten. 🦆

Gemma 4 was playing a capture-the-flag game through Hermes. The decoy produced zero early warnings.

I kept the failed experiment and built a different test.

If an agent is locked out through MCP, can it still reach the service over HTTP?

DuckGuard is my open-source, self-hosted firewall for agent actions. It checks each request against that agent’s permissions. You can approve one sensitive action, pause one identity and inspect the destination log.

In our cross-protocol test, the canary fired through MCP. The next HTTP request using that identity was blocked.

In a separate local drill, ten scripted requests produced three receipts at the test service. The editor kept working while the research agent stayed locked across a restart.

There’s a Docker test for the part that matters most to me. Can the agent reach the backend directly? In our isolated setup, it couldn’t. Your own deployment needs the same network separation and independent service authentication.

The code, tests and original failure are all public.

https://github.com/AllenMaxi/duckguard

Which action would you require a person to approve before an agent can run it?

#OpenSource #AIAgents #Cybersecurity

# X

Gemma ignored the bait 10/10 times in a game. 🦆

So I built DuckGuard.

In our local test, an MCP canary locked one agent. Its next HTTP request was blocked too.

Self-hosted. Open source. Try the Docker lab.

https://github.com/AllenMaxi/duckguard

## X reply

The Docker test checks the destination, too.

4 requests through the gateway.
1 receipt at the test service.
Direct access blocked in the isolated lab.

Clone the repo and run:

sh deploy/check-compose.sh

# Bluesky / Mastodon

What if an agent switches from MCP to HTTP after you pause it?

I built DuckGuard to test that. The same identity stayed locked in our local test. You can reproduce it with a private test service.

🦆 https://github.com/AllenMaxi/duckguard

# Reddit · developer and self-hosting communities

## Title

I built a self-hosted HTTP and MCP firewall and tested what actually reaches the backend

## Body

I maintain DuckGuard, an Apache-2.0 project for people running AI agents. It started with a negative result. In a toy capture-the-flag game through Hermes, Gemma 4 skipped the decoy in 10 of 10 opportunities.

I wanted to test access control independently of model behavior. The gateway now ties exact action arguments, short-lived tokens, one-time approvals and a persistent lock to an identity. The MCP adapter calls the same gateway as the HTTP client.

The repo includes a disposable Docker test. A client and a weather fixture sit on separate internal networks. The check verifies the client cannot connect directly and compares gateway decisions with receipts at the service. Run `sh deploy/check-compose.sh` from the checkout.

It's a single-operator prototype. It assumes the backend authenticates the gateway and the agent has no other route or secret. No live targets were involved.

I’d appreciate feedback on what would make a staging trial easier for your team, especially around credential delivery and operator review.

https://github.com/AllenMaxi/duckguard

# Hermes / Nous Research Discord

I ran a small Hermes + Gemma 4 experiment. In a capture-the-flag board game the agent ignored a decoy in all 10 rounds where it appeared. I published the traces and built a local lab so others can try it.

DuckGuard now also includes a self-hosted HTTP gateway and an MCP adapter with shared identity locks. The scripted demo needs no model key.

https://github.com/AllenMaxi/duckguard

If you repeat the toy experiment, I’d love to hear which model you used and how many times it chose the optional check. Please keep keys and private logs out of replies.

# DEV Community

## Title

I put an MCP firewall in front of an agent. Then I checked the HTTP path.

## Opening

My first security experiment had a duck, a flag and zero early alerts. It taught me to test what actually reaches a protected service.

In this walkthrough I’ll use DuckGuard, a local weather fixture and two Docker networks. We’ll compare the agent’s request, the gateway’s decision and the backend receipt. Then we’ll check what happens when one identity is locked while another keeps working.

## Reproduce the test

```sh
git clone https://github.com/AllenMaxi/duckguard.git
cd duckguard
sh deploy/check-compose.sh
```

The fixture should record one forecast. The client also checks that it cannot connect to the fixture directly. Those properties depend on the network setup. A gateway cannot protect a backend that also accepts an independent credential from the agent.

For a separate ten-request HTTP drill, run the [server walkthrough](https://github.com/AllenMaxi/duckguard/blob/main/docs/SERVER.md). Look at requests six through nine. The research identity trips a canary, the editor still gets a forecast, and the research lock survives a restart. The destination log is the part I would check first in any new deployment.

# YouTube Shorts / Reels

## Title

My AI agent ignored the decoy 10 times 🦆

## Caption

So I tested something else. Can the same agent switch from MCP to HTTP after a lock? Watch the local test and check the receipts yourself. DuckGuard is self-hosted and open source.

https://github.com/AllenMaxi/duckguard

#AIsecurity #OpenSource #MCP
