# LinkedIn

I gave an AI agent a progress counter and a rubber duck. 🦆

The agent had one job. Deliver a weather report. It could also check three weather stations before sending it.

With progress hidden, Gemma completed all three optional checks in 0 of 5 trials. With the counter visible after the first check, it completed them in 5 of 5. Every report still arrived.

Then I changed the task. In a toy capture-the-flag drill, the agent ignored the decoy in all 10 rounds where it was available. Zero early alerts.

That distinction matters for defenders. Getting an agent to keep going and getting it to engage in the first place are different problems.

I built DuckGuard to let anyone test that distinction locally. The code, paired trials and replays are open. This is a small, single-model experiment with Hermes and Gemma 4, with no live attacks.

Can your agent ignore the duck? Try it and share your replay, especially if nothing happens.

https://github.com/AllenMaxi/duckguard

#OpenSource #AIAgents #Cybersecurity

# X

I gave Gemma 4 a progress counter. 🦆

Full optional reviews in a toy task
Hidden → 0/5
Visible → 5/5

Then it ignored the bait in 10/10 capture-the-flag simulations.

Can your agent ignore the duck?

https://github.com/AllenMaxi/duckguard
