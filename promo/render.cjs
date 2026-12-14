// Run from the repository root with Playwright, Chromium and ffmpeg available.
const fs = require("node:fs"),
  { spawn } = require("node:child_process"),
  { once } = require("node:events");
const { chromium } = require("playwright");
const fps = 24,
  seconds = 33,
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
    const drill = JSON.parse(fs.readFileSync("docs/server-drill.json", "utf8"));
    await page.evaluate(
      async ({ drill, narrated, screens }) => {
        const shots = await Promise.all(
          screens.map(async (src) => {
            const img = new Image();
            img.src = src;
            await img.decode();
            return img;
          }),
        );
        function shot(i, x, y, width, height, sx, sy, sw, sh) {
          c.save();
          c.imageSmoothingEnabled = true;
          c.imageSmoothingQuality = "high";
          c.beginPath();
          c.roundRect(x, y, width, height, 17);
          c.clip();
          c.drawImage(shots[i], sx, sy, sw, sh, x, y, width, height);
          c.restore();
        }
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
          [3.52, "It ignored the bait."],
          [5.09, "So we built a firewall."],
          [7.28, "Meet DuckGuard Server."],
          [9.08, "One policy per agent,", "across HTTP and MCP."],
          [13.32, "In a local drill, ten scripted", "requests went in."],
          [16.4, "Only three reached the service."],
          [18.4, "One needed approval."],
          [19.9, "A canary locked out", "the research agent,"],
          [22.03, "even after a restart."],
          [23.68, "The editor kept working."],
          [25.47, "In Docker, direct access", "was blocked."],
          [28.2, "Replay the tests yourself.", "Open source, on GitHub."],
        ];
        const cues = subtitles.map((line) => line[0]);
        window.frame = (t) => {
          const i = cues.findLastIndex((time) => time <= t),
            u = t - cues[i];
          const moving = ease(u * 3.4),
            accent =
              i === 1 || i === 8 || i === 9 || i === 11
                ? r
                : i === 5 || i === 6 || i === 7 || i === 10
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
            narrated ? "VOICE  /  elevenlabs.io" : "HTTP + MCP    /    v0.3",
            635,
            95,
            s,
            26,
            388,
          );
          rect(64, 148, 952, 2, edge);
          const intro = i < 4 || i === 12;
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
                i === 2 ? "A firewall for" : "DuckGuard",
                i === 2 ? "agent calls." : "Server.",
              );
              if (i === 3) {
                rect(0, 445, 1080, 655, ink);
                shot(0, 34, 467, 1012, 586, 0, 0, 1160, 672);
              }
              if (i === 2)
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
          } else if (i === 4) {
            title("One policy", "per agent.");
            panel(65, 475, 950, 565);
            shot(2, 79, 488, 922, 535, 38, 220, 543, 315);
            center("HTTP     +     MCP    /    SHARED IDENTITY", 1100, 30, s);
          } else if (i === 5 || i === 6) {
            mono("02    /    SCRIPTED HTTP DRILL", 64, 213, l, 26);
            center(
              i === 5 ? "10 requests." : "3 reached the service.",
              310,
              85,
              i === 5 ? w : g,
            );
            let count = 0;
            drill.attempts.forEach((v, j) => {
              let a = ease((t - 13.53 - j * 0.24) * 5),
                h = 361 + j * 68,
                pass = v.status === 200,
                col = pass ? g : r;
              if (pass && a === 1) count++;
              c.save();
              c.globalAlpha = 0.22 + 0.78 * a;
              rect(65, h, 950, 59, i === 6 && pass ? "#153936" : "#202137", 11);
              mono(String(j + 1).padStart(2, "0"), 95, h + 40, s, 25);
              mono(v.agent, 170, h + 40, w, 30);
              mono(v.action, 438, h + 40, s, 28);
              if (a < 1) rect(699, h + 27, 234 * a, 6, l);
              else {
                mono(String(v.status), 800, h + 40, col, 28);
                tick(949, h + 29, col, pass);
              }
              c.restore();
            });
            center(
              "DESTINATION RECEIPTS     /     " + count + " OF 10",
              1105,
              33,
              s,
            );
          } else if (i === 7) {
            title("One approval.", "One draft.");
            panel(65, 482, 950, 536);
            mono("EDITOR     /     POST", 118, 573, l, 32);
            text("publish", 118, 690, 82, w);
            mono('{ "draft": "demo" }', 118, 785, s, 51);
            if (u > 0.3) {
              rect(116, 853, 844 * ease((u - 0.3) * 4), 96, "#184038", 17);
              center("APPROVED ONCE", 917, 48, g);
            }
            center("SCRIPTED OPERATOR    /    LOCAL FIXTURE", 1090, 30, s);
          } else if (i === 8 || i === 9 || i === 10) {
            title(
              i === 8
                ? "Canary tripped."
                : i === 9
                  ? "After restart."
                  : "Other agent.",
              "" + (i === 10 ? "Still working." : "Research locked."),
            );
            panel(65, 483, 950, 512);
            [
              ["research", "403  BLOCKED", r],
              ["editor", "200  ALLOWED", g],
            ].forEach(([name, verdict, col], j) => {
              let h = 532 + j * 227;
              rect(105, h, 868, 182, j ? "#102b2b" : "#321e30", 17);
              mono(name, 146, h + 69, w, 42);
              mono(j ? "forecast" : "archive → forecast", 146, h + 127, s, 27);
              let progress = ease((t - (j ? 23.6 : 20.1)) * 2.8);
              rect(571, h + 84, 322, 9, edge, 4);
              rect(571, h + 84, 322 * progress, 9, col, 4);
              if (progress === 1) {
                mono(verdict, 590, h + 64, col, 34);
                tick(906, h + 88, col, j === 1);
              }
            });
            center("IDENTITY LOCK    /    PERSISTENT STATE", 1091, 30, s);
          } else if (i === 11) {
            title("Direct access?", "Blocked.");
            panel(65, 485, 950, 526);
            mono("03    /    DOCKER NETWORK TEST", 115, 560, l, 31);
            for (let j = 0; j < 2; j++) {
              let h = 690 + j * 182;
              mono("Agent", 120, h, w, 37);
              mono("Service", 794, h, w, 37);
              rect(265, h - 15, 488, 6, edge);
              rect(
                265,
                h - 15,
                (j ? 488 : 238) * ease((u - j * 0.54) * 1.45),
                6,
                j ? g : r,
              );
              if (!j) {
                rect(486, h - 68, 86, 109, "#432639", 14);
                tick(529, h - 13, r, false);
              } else c.drawImage(mascot, 472, h - 57, 112, 96);
            }
            center("TWO INTERNAL NETWORKS    /    LOCAL DEMO", 1090, 30, s);
          }
          rect(0, 1148, 1080, 202, "#090a12");
          const [, a, b] = subtitles[i];
          center(a, b ? 1224 : 1250, 49, w, 974);
          if (b) center(b, 1283, 49, w);
          rect(0, 1340, (1080 * t) / 33, 10, accent);
          return out.toDataURL("image/jpeg", 0.96).split(",")[1];
        };
      },
      {
        drill,
        narrated: !!process.argv[3],
        screens: ["01-Overview", "02-Server", "03-Identities"].map(
          (x) =>
            "data:image/png;base64," +
            fs
              .readFileSync(
                (process.env.SCREENS || "launch/Screens") + "/" + x + ".png",
              )
              .toString("base64"),
        ),
      },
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
              "[1:a]volume=0.16[bg];[2:a]adelay=70:all=1,volume=1.1[vo];[bg][vo]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.92:level=0[sound]",
              "-map",
              "0:v",
              "-map",
              "[sound]",
              "-metadata",
              "title=DuckGuard Server | elevenlabs.io",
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
