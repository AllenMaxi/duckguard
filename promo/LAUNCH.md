# Launch kit

- [English posts](POSTS.md) for LinkedIn, X, Bluesky, Mastodon, Reddit, Discord, DEV and video channels.
- [Product Hunt submission](PRODUCT-HUNT.md) with a tagline, description, maker comment and alt text.
- Share the 33-second original-score cut with English captions. The optional voiced community cut is for noncommercial use only. Credit elevenlabs.io or 11.ai in the publication title under the [ElevenLabs Free terms](https://elevenlabs.io/docs/help-center/legal/can-i-publish-the-content-i-generate-on-the-platform). Recordings are excluded from this repository.

## Rebuild locally

From the checkout, use Python 3.11+, Node.js, Playwright with Chromium and ffmpeg. Set CHROMIUM to a browser executable if needed. Set PYTHON to the interpreter path if needed. Captures use a disposable profile.

```sh
node promo/gallery.cjs launch
node promo/render.cjs launch/DuckGuard-Server.mp4
```

Outputs include six 1270 × 760 gallery PNGs, a 240 × 240 logo, raw screenshots and a 1080 × 1350 H.264 MP4. Pass a compatible ElevenLabs narration as a second argument to the renderer only if permitted. Captions are timed to the 33-second community edit.

## Publishing order

Start with the failed decoy on LinkedIn and X. Share the controlled experiment with Hermes users and invite independent replications. Publish the Product Hunt gallery with a link to the runnable repository. In moderated groups, review their project rules first. Write any Hacker News submission personally under the [HN guidelines](https://news.ycombinator.com/newsguidelines.html).

Keep the results separate. The model ignored ten decoys. The HTTP drill recorded three receipts in ten scripted requests. The Docker isolation check recorded one receipt in four routed requests. The shared-identity test went from MCP to HTTP. None of these figures measures an attack prevention rate. Ask for anonymized results and never solicit private credentials, operator URLs or production traces.
