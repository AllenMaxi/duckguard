# Launch plan

1. Lead with the prediction game. Show both screens and ask viewers to pick A or B before revealing the traces. Link the repository and public pilot data.
2. Upload the 24-second square clip natively with the copy in POSTS.md. Pin the exact reproduction commands and invite a replication with another model. Keep the failed incident trial in the clip.
3. Invite pull requests with paired trials and a screenshot. Label demos, external MCP sessions and isolated runs separately. Measure completed independent replications and shared replays. Do not rank models on isolated anecdotes.
4. Publish one community challenge at a time. Include negative results. Never ask for production data.

The video is generated locally by promo/render.cjs using the original DuckGuard pixel scene, a synthesized score and English titles. With Node.js, Playwright, Chromium and ffmpeg available, run node promo/render.cjs from the repository root. Set CHROMIUM to a browser executable if needed. Output is duckguard.mp4.
