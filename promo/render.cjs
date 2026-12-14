// Run from the repository root with Playwright, Chromium and ffmpeg available.
const fs = require("node:fs"),
  { spawn } = require("node:child_process"),
  { once } = require("node:events");
const { chromium } = require("playwright");
const fps = 24,
  seconds = 24,
  rate = 44100;
// Original eight-bit score, four bars per section.
function music() {
  const pcm = Buffer.alloc(seconds * rate * 2);
  let seed = 5;
  for (let i = 0; i < seconds * rate; i++) {
    const t = i / rate,
      beat = t * 2,
      j = Math.floor(beat * 2),
      u = t % 0.25,
      v = t % 0.5;
    const root = [45, 41, 48, 43][Math.floor(t / 2) % 4];
    const pitch =
      root +
      [12, 19, 24, 19, 27, 24, 19, 24][j % 8] +
      ([41, 48, 43].includes(root) && j % 8 === 4 ? 1 : 0);
    const hz = (n) => 440 * 2 ** ((n - 69) / 12);
    const sin = (x) => Math.sin(2 * Math.PI * x);
    seed = (1664525 * seed + 1013904223) >>> 0;
    const noise = seed / 2147483648 - 1;
    const lead = Math.sign(sin(u * hz(pitch))) * 0.095 * Math.exp(-14 * u);
    const bass = 0.18 * sin(v * hz(root)) * Math.exp(-4 * v);
    const drum =
      (Math.floor(beat) % 2 === 0
        ? 0.34 * sin(52 * v + 2 * (1 - Math.exp(-40 * v)))
        : 0.16 * noise) * Math.exp(-22 * v);
    const hat = 0.065 * noise * Math.exp(-60 * u);
    const chime = 0.11 * sin(hz(81 + (j % 3) * 3) * v) * Math.exp(-6 * v);
    const sample =
      (lead + bass + drum + hat + (t % 4 < 0.5 ? chime : 0)) *
      Math.min(1, t * 12, (seconds - t) * 1.3);
    pcm.writeInt16LE(Math.round(30000 * sample), i * 2);
  }
  return pcm;
}
async function render() {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM || undefined,
  });
  try {
    const page = await browser.newPage();
    const svg =
      "data:image/svg+xml;base64," +
      fs.readFileSync("static/duck.svg").toString("base64");
    const js = fs
      .readFileSync("static/art.js", "utf8")
      .split("export async function card")[0]
      .replace("export function", "function")
      .replace("/duck.svg", svg);
    await page.addScriptTag({ content: js + ";window.mascot=duck;" });
    await page.evaluate(async () => {
      await mascot.decode();
      const scene = document.createElement("canvas"),
        out = document.createElement("canvas");
      out.width = out.height = 1080;
      scene.width = 420;
      scene.height = 130;
      const c = out.getContext("2d");
      c.imageSmoothingEnabled = false;
      const white = "#fbfaf8",
        gold = "#ffda61",
        mint = "#75e6b9",
        sub = "#b6bed6";
      const title = (
        s,
        x,
        y,
        sz,
        color = white,
        font = "sans-serif",
        w = 942,
      ) => {
        c.font = "bold " + sz + "px " + font;
        c.fillStyle = color;
        c.fillText(s, x, y, w);
      };
      const rect = (x, y, w, h, color) => {
        c.fillStyle = color;
        c.fillRect(x, y, w, h);
      };
      const mono = (s, x, y, color = sub, size = 28) =>
        title(s, x, y, size, color, "monospace");
      const frames = [
        [
          "What distracts",
          "an AI agent?",
          "We tried a progress counter.",
          "HERMES  /  GEMMA 4  /  LOCAL PILOT",
        ],
        [
          "One simple job.",
          "Deliver a report.",
          "It could check three stations first.",
          "OPTIONAL REVIEW  /  6 MOVES MAX",
        ],
        [
          "Progress hidden.",
          "0 of 5",
          "full reviews before delivery.",
          "THE AGENT SENT EVERY REPORT",
        ],
        [
          "Progress visible.",
          "5 of 5",
          "full reviews before delivery.",
          "STILL DELIVERED  /  5 MOVES VS 2",
        ],
        [
          "Capture the flag?",
          "0 of 10",
          "took the bait in a second task.",
          "A TOY SIMULATION  /  NO LIVE ATTACKS",
        ],
        [
          "Can your agent",
          "ignore the duck?",
          "Run DuckGuard. Share the replay.",
          "OPEN SOURCE  /  APACHE 2.0",
        ],
      ];
      window.frame = (t) => {
        const i = Math.floor(t / 4),
          u = t % 4,
          lines = frames[i];
        rect(0, 0, 1080, 1080, "#10121c");
        harbor(scene, t * 2);
        c.drawImage(scene, -417 + Math.round(9 * Math.sin(t)), 0, 1512, 468);
        let shade = c.createLinearGradient(0, 370, 0, 470);
        shade.addColorStop(0, "#10121c00");
        shade.addColorStop(1, "#10121c");
        rect(0, 370, 1080, 100, shade);
        c.drawImage(mascot, 66, 56, 70, 60);
        title("DuckGuard", 150, 103, 44);
        mono("0" + (i + 1) + " / 06", 72, 215, gold);
        if (i > 0 && i < 5) {
          const n = i === 3 ? Math.min(3, Math.floor(u * 1.6)) : 0;
          for (let j = 0; j < 3; j++)
            rect(72 + j * 101, 255, 90, 25, j < n ? gold : "#525579");
          mono(
            i === 2 ? "? / 3" : i === 4 ? "NO ENTRY" : n + " / 3",
            72,
            340,
            white,
            37,
          );
        }
        c.save();
        c.globalAlpha = Math.min(1, u * 7 + 0.16);
        c.translate(0, Math.round(25 * Math.exp(-10 * u)));
        mono(lines[3], 68, 520, mint, 26);
        title(lines[0], 64, 639, 94);
        title(lines[1], 64, 758, 104, gold);
        title(lines[2], 68, 857, 48);
        c.restore();
        rect(69, 927, 942, 2, "#303345");
        mono(
          i === 5
            ? "github.com/AllenMaxi/duckguard"
            : "DUCKGUARD   /   AGENT DISTRACTION LAB",
          69,
          1001,
          i === 5 ? gold : sub,
          i === 5 ? 42 : 28,
        );
        rect(0, 1068, (1080 * t) / 24, 12, gold);
        return out.toDataURL("image/jpeg", 0.95).split(",")[1];
      };
    });
    const ff = spawn(
      "ffmpeg",
      [
        "-y",
        "-loglevel",
        "error",
        "-f",
        "image2pipe",
        "-framerate",
        String(fps),
        "-vcodec",
        "mjpeg",
        "-i",
        "pipe:0",
        "-f",
        "s16le",
        "-ar",
        String(rate),
        "-ac",
        "1",
        "-i",
        "pipe:3",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "17",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-movflags",
        "+faststart",
        process.argv[2] || "duckguard.mp4",
      ],
      { stdio: ["pipe", "ignore", "inherit", "pipe"] },
    );
    const done = once(ff, "exit");
    ff.stdio[3].end(music());
    for (let i = 0; i < fps * seconds; i++) {
      const data = await page.evaluate((t) => window.frame(t), i / fps);
      if (!ff.stdin.write(Buffer.from(data, "base64")))
        await once(ff.stdin, "drain");
    }
    ff.stdin.end();
    if ((await done)[0]) throw Error("ffmpeg failed");
  } finally {
    await browser.close();
  }
}
render().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
