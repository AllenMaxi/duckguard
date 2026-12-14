// Capture the real UI with a disposable operator profile, then frame it for Product Hunt.
const { chromium } = require("playwright");
const { spawn, execFileSync } = require("node:child_process");
const { once } = require("node:events");
const fs = require("node:fs"),
  path = require("node:path"),
  os = require("node:os"),
  assert = require("node:assert");
const out = path.resolve(process.argv[2] || "launch"),
  folder = path.join(out, "Product-Hunt"),
  raw = path.join(out, "Screens");
for (const dir of [folder, raw]) fs.mkdirSync(dir, { recursive: true });
const data = fs.mkdtempSync(path.join(os.tmpdir(), "duckguard-capture-"));
const python = process.env.PYTHON || "python3";
const slides = [
  [
    "Overview",
    "Security for",
    "AI agents.",
    "Set boundaries for HTTP and MCP calls on your own infrastructure.",
    "#ffda61",
  ],
  [
    "Server",
    "What got",
    "through?",
    "Ten scripted requests. Three receipts at the test server. Inspect each decision.",
    "#77eac9",
  ],
  [
    "Identities",
    "Pause one",
    "agent.",
    "In this drill, research is locked while the editor keeps working. Each identity has its own policy.",
    "#c3a9ff",
  ],
  [
    "Firewall",
    "Approve a",
    "single call.",
    "Match exact arguments, ask for a decision or freeze access when a canary trips.",
    "#ffda61",
  ],
  [
    "Decoys",
    "Watch the",
    "decoys.",
    "Test a private sensor and follow each event locally. A hit is a signal to investigate.",
    "#77eac9",
  ],
  [
    "Lab",
    "Would AI",
    "take the bait?",
    "Compare agent behavior with and without a decoy. Replay the pilot or run a local experiment.",
    "#c3a9ff",
  ],
];
async function main() {
  let browser, server;
  try {
    execFileSync(python, ["-B", "firewall.py", "init", "--data", data]);
    server = spawn(
      python,
      ["-B", "duckguard.py", "--port", "0", "--sensor", "0", "--data", data],
      { stdio: ["ignore", "pipe", "inherit"] },
    );
    const url = (await once(server.stdout, "data"))[0]
      .toString()
      .trim()
      .split(" ")
      .pop();
    browser = await chromium.launch({
      executablePath: process.env.CHROMIUM || undefined,
    });
    const p = await browser.newPage({
      viewport: { width: 1160, height: 922 },
      reducedMotion: "reduce",
    });
    p.setDefaultTimeout(7500);
    p.on("pageerror", (e) => {
      console.error(e);
      process.exitCode = 1;
    });
    const slide = await browser.newPage({
      viewport: { width: 1270, height: 760 },
    });
    const duck =
      "data:image/svg+xml;base64," +
      fs.readFileSync("static/duck.svg").toString("base64");
    await slide.setContent(
      '<style>body{display:grid;margin:0;place-items:center;background:#201e36}img{width:192px;image-rendering:pixelated}</style><img src="' +
        duck +
        '">',
    );
    await slide.setViewportSize({ width: 240, height: 240 });
    await slide.screenshot({ path: path.join(folder, "Logo.png") });
    await slide.setViewportSize({ width: 1270, height: 760 });
    await p.goto(url);
    await p.waitForSelector("canvas");
    assert(!p.url().includes("session="));
    const click = (t) => p.getByText(t, { exact: true }).first().click();
    const nav = (t) => p.locator("nav").getByText(t, { exact: true }).click();
    for (let i = 0; i < slides.length; i++) {
      const [section, a, b, sub, color] = slides[i];
      if (i === 2) {
        await click("Local state");
        await p.getByText(/No local gateway/).waitFor();
        await click("View setup");
        await p.getByText(/Try the isolated/).waitFor();
        await click("Recorded drill");
        await click("Previous");
        await p.getByText("Other agent active").waitFor();
        execFileSync(python, [
          "-B",
          "-c",
          `import asyncio,secrets,sys,server
from pathlib import Path
root=Path(sys.argv[1])/"server"
server.initialize(root,Path("deploy/policy.json"))
app=server.Gateway(root,"https://weather.invalid",secrets.token_hex(32),preview=True)
r=server.issue(root,"research")
e=server.issue(root,"editor")
asyncio.run(app.dispatch(r,"archive",{}))
asyncio.run(app.dispatch(e,"forecast",{"station":"south"}))`,
          data,
        ]);
        await click("Local state");
        await p.getByText("Caged", { exact: true }).waitFor();
      } else await nav(section);
      if (i === 1) {
        await p.getByText("After restart").waitFor();
        await click("Next request");
        await p.getByText("Key revoked").waitFor();
        await click("Previous");
      }
      if (i === 3) await click("Replay drill");
      if (i === 4) {
        await click("New decoy");
        await p.fill("input", "Harbor archive");
        await click("Create link");
        await click("Test");
        await p.locator("#toast").waitFor({ state: "visible" });
        await p.locator("#toast").waitFor({ state: "hidden" });
      }
      await p.waitForTimeout(380);
      await p.setViewportSize({ width: 1160, height: i === 1 ? 1010 : 922 });
      assert(
        await p.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      );
      const file = "0" + (i + 1) + "-" + section + ".png";
      const screen = await p.screenshot({ path: path.join(raw, file) });
      if (i === 3) await p.keyboard.press("Escape");
      await slide.setContent(`<style>
 *{box-sizing:border-box}body{margin:0;background:#100f1c;font-family:Arial,sans-serif;color:#f8f8ff;isolation:isolate}
 body:before,body:after{content:"";position:absolute;inset:0;z-index:-1;background:radial-gradient(ellipse at 75% 56%,${color}34,transparent 71%)}
 body:after{background:radial-gradient(#8685b13d 1px,transparent 1px);background-size:21px 21px;mask-image:linear-gradient(to right,transparent 10%,black)}
 header{position:absolute;left:40px;top:50px;display:flex;align-items:center;font-size:30px;font-weight:800;letter-spacing:-1.6px;gap:12px}
 header img{width:58px;image-rendering:pixelated}
 article{position:absolute;left:42px;width:340px;top:221px}
 label,footer{font:bold 14px monospace;letter-spacing:1.55px;color:${color};text-transform:uppercase}
 h1{font-size:53px;line-height:1.03;letter-spacing:-2.7px;margin:21px 0 25px}
 span{color:${color}}p{font-size:22px;line-height:1.42;letter-spacing:-.4px;color:#c8c8db;width:305px}
 footer{position:absolute;left:42px;bottom:54px;color:#cccce2;font-size:13px}
 aside{position:absolute;right:32px;top:50%;transform:translateY(-50%);width:${i === 1 ? 808 : 848}px;border:1px solid #595975;border-radius:16px;box-shadow:0 32px 60px #06061666;overflow:hidden}
 aside img{display:block;width:100%}
 </style><header><img src="${duck}">DuckGuard</header><article><label>0${i + 1} &nbsp; / &nbsp; ${section}</label><h1>${a}<br><span>${b}</span></h1><p>${sub}</p></article><aside><img src="data:image/png;base64,${screen.toString("base64")}"></aside><footer>Self-hosted &nbsp; · &nbsp; Apache 2.0</footer>`);
      await slide.screenshot({ path: path.join(folder, file) });
    }
    await nav("Server");

    await click("Local state");
    await p.getByText("research", { exact: true }).first().waitFor();
    await p.setViewportSize({ width: 375, height: 812 });
    await click("Recorded drill");
    await click("Next request");
    assert(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    console.log(
      "Six gallery images, logo and clean dashboard screens saved. Server UI passed.",
    );
  } finally {
    await browser?.close();
    if (server && server.exitCode === null) {
      server.kill();
      await once(server, "exit");
    }
    fs.rmSync(data, { recursive: true, force: true });
  }
}
main().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
