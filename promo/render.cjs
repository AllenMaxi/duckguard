// Run from the repository root with Playwright, Chromium and ffmpeg available.
const fs = require("node:fs"),
  { spawn } = require("node:child_process"),
  { once } = require("node:events");
const { chromium } = require("playwright");
const fps = 24,
  seconds = 25,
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
    pcm.writeInt16LE(Math.round(24000 * sample), i * 2);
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
    const drill = JSON.parse(
      fs.readFileSync("docs/firewall-drill.json", "utf8"),
    );
    await page.evaluate(
      async ({ drill, narrated }) => {
        await mascot.decode();
        const scene = document.createElement("canvas"),
          out = document.createElement("canvas");
        scene.width = 420;
        scene.height = 130;
        out.width = 1080;
        out.height = 1350;
        const c = out.getContext("2d");
        c.imageSmoothingEnabled = false;
        const w = "#fcf9f4",
          y = "#ffdb58",
          g = "#75edc1",
          r = "#ff8589",
          l = "#b49dff",
          s = "#b4bad3",
          ink = "#10111e",
          edge = "#33344e";
        function rect(x, y, width, height, color, rad = 0) {
          c.fillStyle = color;
          c.beginPath();
          c.roundRect(x, y, width, height, rad);
          c.fill();
        }
        function text(
          str,
          x,
          y,
          size,
          color = w,
          max = 958,
          align = "left",
          mono = false,
        ) {
          c.fillStyle = color;
          c.textAlign = align;
          c.font = "bold " + size + "px " + (mono ? "monospace" : "sans-serif");
          c.fillText(str, x, y, max);
        }
        const center = (str, h, size, col, max = 962) =>
          text(str, 540, h, size, col, max, "center");
        const mono = (str, x, h, col = s, size = 26, max = 944) =>
          text(str, x, h, size, col, max, "left", true);
        const ease = (v) => 1 - (1 - Math.max(0, Math.min(v, 1))) ** 3;
        function panel(x, h, width, height) {
          rect(x, h, width, height, edge, 24);
          rect(x + 2, h + 2, width - 4, height - 4, "#1a1b30", 22);
        }
        function tick(x, h, col, ok) {
          c.strokeStyle = col;
          c.lineWidth = 7;
          c.lineCap = "round";
          c.beginPath();
          if (ok) {
            c.moveTo(x - 15, h);
            c.lineTo(x - 5, h + 11);
            c.lineTo(x + 16, h - 12);
          } else {
            c.moveTo(x - 11, h - 11);
            c.lineTo(x + 11, h + 11);
            c.moveTo(x - 11, h + 11);
            c.lineTo(x + 11, h - 11);
          }
          c.stroke();
        }
        const subtitles = [
          [0, "We tried distracting an AI agent", "in capture the flag."],
          [3.43, "It ignored the bait."],
          [4.96, "So we built a firewall."],
          [7.2, "Meet DuckGuard."],
          [8.7, "In our local test,", "eight MCP tool calls went in."],
          [12.13, "Only two reached the server."],
          [14.2, "One matched the rules."],
          [15.47, "One needed approval."],
          [17.02, "When the canary tripped,", "DuckGuard locked the gate."],
          [20.02, "Even after a restart."],
          [21.72, "Try the open source demo on GitHub."],
        ];
        const cues = [
          0, 3.43, 4.96, 7.2, 8.7, 12.13, 14.2, 15.47, 17.02, 20.02, 21.72,
        ];
        window.frame = (t) => {
          const i = cues.findLastIndex((time) => time <= t),
            u = t - cues[i];
          const moving = ease(u * 3.4),
            accent =
              i === 1 || i === 8 || i === 9
                ? r
                : i === 5 || i === 6 || i === 7
                  ? g
                  : y;
          rect(0, 0, 1080, 1350, ink);
          const gradient = c.createLinearGradient(0, 0, 0, 1200);
          gradient.addColorStop(0, "#211d37");
          gradient.addColorStop(1, ink);
          rect(0, 0, 1080, 1150, gradient);
          for (let x = 14; x < 1080; x += 32)
            for (let h = 12; h < 1120; h += 32) rect(x, h, 2, 2, "#49466350");
          c.drawImage(mascot, 62, 47, 83, 71);
          text("DuckGuard", 159, 101, 46);
          mono(
            narrated ? "VOICE  /  elevenlabs.io" : "MCP FIREWALL   /   v0.2",
            635,
            95,
            s,
            26,
            388,
          );
          rect(64, 148, 952, 2, edge);
          const intro = i < 4 || i === 10;
          const title = (a, b) => {
            c.save();
            c.translate(0, Math.round((1 - moving) * 34));
            center(a, 295, 99, w);
            center(b, 410, 111, accent);
            c.restore();
          };
          if (intro) {
            harbor(scene, t * 1.65);
            const zoom = 1 + 0.025 * Math.sin(t * 1.2);
            c.save();
            c.beginPath();
            c.rect(0, 459, 1080, 594);
            c.clip();
            c.translate(540, 761);
            c.scale(zoom, zoom);
            c.drawImage(scene, -1438, -307, 1974, 611);
            c.restore();
            if (i === 0 || i === 1) {
              title(
                i ? "Every decoy" : "Can a duck",
                i ? "ignored." : "distract AI?",
              );
              mono("01   /   CAPTURE THE FLAG", 64, 214, l, 25);
              rect(100, 654, 14, 219, w);
              for (let j = 0; j < 20; j++)
                rect(
                  114 + j * 7,
                  655 + 5 * Math.sin(j / 4 - t * 5),
                  7,
                  80 - j * 2,
                  g,
                );
              rect(75, 873, 68, 12, w);
              rect(0, 946, 1080, 107, ink);
              for (let j = 0; j < 10; j++) {
                const x = 95 + j * 99;
                rect(x - 34, 972, 68, 63, "#27273d", 12);
                if (t > 0.4 + j * 0.3) tick(x, 1003, r, false);
              }
              center("GEMMA 4     /     0 OF 10 TOOK THE BAIT", 1110, 32, s);
            } else if (i === 2 || i === 3) {
              title(
                i === 2 ? "A firewall for" : "Meet",
                i === 2 ? "MCP tools." : "DuckGuard.",
              );
              for (let j = 0; j < 6; j++) {
                const top =
                  982 -
                  j * 62 +
                  Math.round(600 * (1 - ease((t - 4.96 - j * 0.11) * 2)));
                if (top > 1000) continue;
                for (let k = 0; k < 8; k++) {
                  const x = 35 + k * 137 - (j % 2) * 68;
                  if (j > 1 && x > 226 && x < 770) continue;
                  rect(x, top, 129, 54, "#27254c", 5);
                  rect(x, top, 129, 7, "#7771c2");
                }
              }
              center("CLIENT    →    DUCKGUARD    →    SERVER", 1110, 31, s);
            } else {
              title("Try it.", "Check the logs.");
              rect(0, 900, 1080, 173, ink);
              center("github.com/AllenMaxi/duckguard", 991, 52, y);
              center("OPEN SOURCE      /      APACHE 2.0", 1088, 32, s);
            }
          } else if (i === 4 || i === 5) {
            center(
              i === 4 ? "8 tool calls." : "2 reached the server.",
              305,
              89,
              accent,
            );
            mono("02   /   SCRIPTED LOCAL TEST", 64, 216, l, 25);
            const tools = [
              "forecast",
              "forecast",
              "private_notes",
              "publish_draft",
              "publish_draft",
              "emergency_archive",
              "forecast",
              "forecast",
            ];
            for (let j = 0; j < 8; j++) {
              let h = 359 + j * 92;
              const pass = drill.attempts[j].result === "passed",
                col = pass ? g : r;
              let a = ease((t - 8.8 - j * 0.365) * 4);
              c.save();
              c.globalAlpha = 0.23 + 0.77 * a;
              rect(65, h, 950, 78, i === 5 && pass ? "#153936" : "#202137", 14);
              mono("0" + (j + 1), 93, h + 50, s, 26);
              mono(tools[j], 170, h + 51, w, 32, 418);
              const travel = ease((t - 8.95 - j * 0.365) * 3.1);
              if (travel < 1) {
                rect(624, h + 37, 270 * travel, 6, l);
              } else {
                tick(925, h + 38, col, pass);
                mono(pass ? "PASSED" : "BLOCKED", 712, h + 49, col, 27);
              }
              c.restore();
            }
            center(
              "DESTINATION RECEIPTS    /    " + drill.receipts.length + " OF 8",
              1120,
              31,
              s,
            );
          } else if (i === 6 || i === 7) {
            title("Two ways in.", "Both verified.");
            for (let j = 0; j < 2; j++) {
              let h = 510 + j * 253,
                active = i === j + 6;
              panel(66, h, 948, 220);
              rect(66, h + 24, 8, 172, active ? g : edge, 4);
              mono(
                j ? "02    APPROVED ONCE" : "01    MATCHED POLICY",
                115,
                h + 70,
                active ? g : s,
                29,
              );
              text(drill.receipts[j], 115, h + 157, 65, w, 695);
              if (i >= j + 6) tick(933, h + 112, g, true);
            }
            center("SIMULATED OPERATOR    /    LOCAL FIXTURE", 1100, 30, s);
          } else {
            title(i === 8 ? "Canary tripped." : "Restarted.", "Cage locked.");
            panel(65, 480, 950, 558);
            mono(
              "03    /    " + (i === 8 ? "EMERGENCY_ARCHIVE" : "FORECAST"),
              112,
              551,
              l,
              30,
            );
            c.drawImage(
              mascot,
              400,
              630 + Math.round(Math.sin(t * 4) * 6),
              280,
              240,
            );
            const lock = ease((t - 17.35) * 1.6);
            c.save();
            c.beginPath();
            c.rect(115, 588, 850, 334);
            c.clip();
            for (let j = 0; j < 10; j++) {
              const x = 122 + j * 91;
              rect(x, 590, 11, 330 * lock, "#d7788f");
            }
            rect(115, 585, 850, 12, r);
            rect(115, 585 + 326 * lock, 850, 12, r);
            c.restore();
            center(i === 8 ? "NEW CALLS BLOCKED" : "STILL BLOCKED", 990, 38, r);
            center("SCOPE   /   ROUTED TOOLS ONLY", 1100, 31, s);
          }
          rect(0, 1148, 1080, 202, "#090a12");
          const [, a, b] = subtitles[i];
          center(a, b ? 1224 : 1250, 49, w, 974);
          if (b) center(b, 1283, 49, w);
          rect(0, 1340, (1080 * t) / 25, 10, accent);
          return out.toDataURL("image/jpeg", 0.96).split(",")[1];
        };
      },
      { drill, narrated: !!process.argv[3] },
    );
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
        ...(process.argv[3]
          ? [
              "-i",
              process.argv[3],
              "-filter_complex",
              "[1:a]volume=0.18[bg];[2:a]adelay=70:all=1,volume=1.1[vo];[bg][vo]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.92:level=0[sound]",
              "-map",
              "0:v",
              "-map",
              "[sound]",
              "-metadata",
              "title=DuckGuard MCP Firewall | elevenlabs.io",
            ]
          : []),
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
