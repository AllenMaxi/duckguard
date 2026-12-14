# Product Hunt

## Name

DuckGuard

## Tagline

A self-hosted firewall for AI agents across HTTP and MCP

## Product link

https://github.com/AllenMaxi/duckguard

## Description

Decide which actions each agent can take, approve a sensitive request once and pause one identity across HTTP and MCP. DuckGuard runs on your infrastructure. Its Docker lab lets you check whether an agent can reach a test service directly and compare decisions with what actually arrived. Open source under Apache 2.0. No account or model API required for the demo.

## Maker comment

Hey Product Hunt 👋

I tried to distract an AI agent with a decoy in a capture-the-flag game. Gemma 4 walked past it in every round where it appeared. Ten chances, zero alerts.

That left me with a much more useful question. If I pause an agent through MCP, what happens when the same identity makes an HTTP request?

I built DuckGuard to test that. The server checks each action against an explicit policy. One agent can lose access while another continues working. You can run the demo on your own machine and check the destination log yourself.

The test I care about most is only one command from the repo root.

`sh deploy/check-compose.sh`

It creates two private Docker networks, checks direct connectivity to a test service, verifies four gateway decisions and cleans up. The service should receive exactly one call.

This is an early release for private evaluation. A real deployment needs independent backend authentication and network isolation. I kept the original failed decoy experiment in the lab so you can replay that too.

If you run agents at work, which action would you want a human to approve every single time?

## Submission notes

Choose Free and I made this. Suggested topics are Developer Tools, Open Source and Security, subject to availability. Use Logo.png as the thumbnail. Upload the six gallery images in numeric order. Use the original-score video for promotion.

| File | Alt text |
| --- | --- |
| 01-Overview.png | DuckGuard dashboard with a pixel duck, server controls and the local agent lab. |
| 02-Server.png | Recorded HTTP drill with ten requests, three receipts and a block after restart. |
| 03-Identities.png | Local preview showing research locked while the editor has a separate policy. |
| 04-Firewall.png | Eight scripted MCP decisions including one approved publication. |
| 05-Decoys.png | A private sensor and a clearly labeled test event. |
| 06-Lab.png | Paired experiments comparing agent decisions with and without a decoy. |

[Product Hunt submission guide](https://help.producthunt.com/en/articles/17834537-4-build-your-product-page)
