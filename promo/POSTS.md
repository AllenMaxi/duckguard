# LinkedIn

I tried to distract an AI agent with a decoy. It walked straight past it. Ten times. 🦆

In a capture-the-flag board game, Gemma 4 running through Hermes collected every flag. In all 10 rounds where the decoy was available, it ignored it. Zero early alerts.

That left me with a better question. What can we stop even when the agent ignores the duck?

I built DuckGuard, an open-source local firewall for MCP tools. You decide which calls are allowed, which need a one-time approval and when to freeze access.

I tested it separately with eight scripted tool calls and checked what actually reached the test server.

• One forecast request passed automatically.
• One draft went through after a simulated approval.
• The other six stayed out. After the canary triggered a lock, even a normally allowed request stayed blocked across a restart.

This is a local test of the rules. It only covers tools routed through DuckGuard. The code, test server and results are public.

Would your agent take the bait? Try the board game with another model and share the score, even if it ignores the duck.

https://github.com/AllenMaxi/duckguard

#OpenSource #AIAgents #Cybersecurity

# X

Gemma 4 ignored my decoy 10/10 times in a capture-the-flag game. 🦆

So I built DuckGuard, an open-source MCP firewall.

Separate local test: 8 scripted calls. Only 2 reached the server.

Would your agent take the bait?

https://github.com/AllenMaxi/duckguard
