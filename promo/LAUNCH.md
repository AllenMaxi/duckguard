# Launch plan

1. Upload the 25-second captioned clip with the original score directly to LinkedIn and X. Use the [English posts](POSTS.md). Link to the [board game](../docs/incident.json) and the separate [firewall receipts](../docs/firewall-drill.json) in a reply.
2. Invite Hermes users to repeat the toy experiment with another model. Ask for the model, harness, number of rounds offering a decoy and number of entries. Keep the control rounds separate. Never request private links, logs, production data or keys.
3. Invite developers to [run the local firewall drill](../README.md#try-the-firewall) and compare their destination receipts. The operator is scripted and the two receipts are expected. Six blocked calls do not estimate the percentage of attacks prevented.
4. Publish follow-up results, including failed replications, with permission. Count independent runs and verified integrations. Keep model trials separate from scripted checks.

## Rebuild the clip

Run `node promo/render.cjs DuckGuard-Firewall.mp4` from the repository root with Node.js, Playwright, Chromium and ffmpeg available. Set CHROMIUM to a browser executable if needed. The default soundtrack is synthesized locally. Output is a 1080 × 1350 MP4 with English captions.

Voice recordings are not included. The separate community cut uses ElevenLabs Free voices. Share that cut only for noncommercial purposes and include elevenlabs.io or 11.ai in the publication title as required by [ElevenLabs](https://elevenlabs.io/docs/help-center/legal/can-i-publish-the-content-i-generate-on-the-platform).
