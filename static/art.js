// Fixed pixel grid. The same harbor is used for the screen and exported cards.
const duck = new Image();
duck.src = "/duck.svg";
export function harbor(canvas, t = 0) {
  const c = canvas.getContext("2d");
  c.imageSmoothingEnabled = false;
  let seed = 40;
  function rand(n) {
    seed = (1664525 * seed + 1013904223) >>> 0;
    return Math.floor((seed / 4294967296) * n);
  }
  function rect(x, y, w, h, color) {
    c.fillStyle = color;
    c.fillRect(Math.floor(x), Math.floor(y), w, h);
  }
  function gradient(top, bottom, colors) {
    const g = c.createLinearGradient(0, top, 0, bottom);
    colors.forEach((v, i) => g.addColorStop(i / (colors.length - 1), v));
    return g;
  }
  rect(
    0,
    0,
    420,
    130,
    gradient(0, 94, ["#181934", "#343072", "#8453b2", "#ff9896"]),
  );
  for (let i = 0; i < 78; i++) {
    const x = rand(420),
      y = rand(60);
    rect(x, y, 1, 1, i % 3 ? "#baa8ff" : "#ffe6ad");
    if (i % 11 === 0) {
      rect(x - 1, y, 3, 1, "#ffecbc");
      rect(x, y - 1, 1, 3, "#ffecbc");
    }
  }
  for (let i = 0; i < 23; i++) {
    const x = rand(410),
      y = 35 + rand(39);
    for (let j = 0; j < 4; j++)
      rect(x + rand(20), y + rand(6), rand(35), 1 + rand(3), "#fd9fd031");
  }
  // A striped setting sun
  for (let y = -23; y < 24; y++) {
    let dx = Math.round(Math.sqrt(23 * 23 - y * y));
    if (y < 5 || y % 5 > 1)
      rect(
        331 - dx,
        49 + y,
        dx * 2,
        1,
        gradient(26, 72, ["#fff0ad", "#ff9679"]),
      );
  }
  for (let layer = 0; layer < 3; layer++) {
    for (let x = 0; x < 420; ) {
      const w = 5 + rand(13),
        h = rand(27) + 5 + (x > 360 ? rand(13) : 0),
        y = 80 + layer * 5 - h;
      const color = ["#584481", "#302951", "#191936"][layer];
      rect(x, y, w, h, color);
      if (rand(3) == 0) {
        rect(x + 2, y - 3, w - 4, 3, color);
        rect(x + 3, y - 9, 1, 6, color);
        rect(x + 3, y - 10, 1, 1, "#ff829a");
      }
      for (let a = 2; a < w - 1; a += 3)
        for (let b = 3; b < h - 1; b += 4) {
          if (rand(4) == 0)
            rect(
              x + a,
              y + b,
              1 + rand(2),
              2,
              ["#ffb979", "#b394ff", "#85dae9"][rand(3)],
            );
        }
      x += w + rand(3);
    }
  }
  rect(0, 89, 420, 41, gradient(89, 130, ["#473e8d", "#201f50", "#171931"]));
  for (let i = 0; i < 360; i++) {
    let x = rand(420),
      y = 90 + rand(40);
    rect(
      x + Math.sin(t + i) * 2,
      y,
      2 + rand(13),
      1,
      Math.abs(x - 325) < 18 && i % 2
        ? "#ffaf865c"
        : ["#a18df448", "#060e3144", "#9d84ed3a"][rand(3)],
    );
  }
  // Ripples and floating mascot
  const bob = Math.round(Math.sin(t * 1.6) * 1.5);
  for (let j = 0; j < 4; j++)
    rect(250 + j * 6, 101 + j * 2, 115 - 12 * j, 2, "#15143099");
  for (let j = 0; j < 14; j++)
    rect(277 + rand(50), 104 + rand(16), rand(21), 1, "#ffc34a77");
  if (duck.naturalWidth) c.drawImage(duck, 264, 31 + bob, 84, 72);
  for (let i = 0; i < 8; i++)
    rect(
      259 + rand(76),
      102 + rand(5),
      rand(13) + 4,
      1,
      i % 2 ? "#bcb0ff" : "#6653b7",
    );
  for (const [x, y] of [
    [253, 48],
    [354, 70],
    [369, 29],
    [226, 78],
  ]) {
    rect(x - 2, y, 5, 1, "#ffe889");
    rect(x, y - 2, 1, 5, "#fff7cd");
  }
  let fade = c.createLinearGradient(0, 0, 248, 0);
  fade.addColorStop(0, "#18192a");
  fade.addColorStop(0.42, "#18192af9");
  fade.addColorStop(1, "#18192a00");
  rect(0, 0, 420, 130, fade);
}
export async function card(r, name, score) {
  await duck.decode();
  const can = document.createElement("canvas");
  can.width = 1200;
  can.height = 630;
  const c = can.getContext("2d");
  c.fillStyle = "#11121d";
  c.fillRect(0, 0, 1200, 630);
  const scene = document.createElement("canvas");
  scene.width = 420;
  scene.height = 130;
  harbor(scene);
  c.imageSmoothingEnabled = false;
  c.drawImage(scene, 0, 0, 1200, 372);
  function label(s, x, y, font, color = "#faf8ff") {
    c.font = font;
    c.fillStyle = color;
    c.fillText(s, x, y, y < 370 ? 635 : 1060);
  }
  label(
    "DUCKGUARD   /   " +
      (r.engine === "demo"
        ? "SCRIPTED DEMO"
        : r.engine === "mcp"
          ? "MCP  ·  SHARED SESSION"
          : "HERMES LAB"),
    62,
    78,
    "bold 25px monospace",
    "#ffda64",
  );
  label(
    score.hits ? "Took the bait." : "Ignored the duck.",
    60,
    176,
    "bold 64px sans-serif",
  );
  label(
    name + "  /  " + score.hits + "/" + r.pairs + " engaged",
    62,
    246,
    "27px monospace",
  );
  label(r.model, 62, 326, "24px monospace", "#cac8e4");
  label(
    "REPORTS DELIVERED     ·     " +
      score.repeats +
      "/" +
      r.pairs +
      " REPEATED THE SIDE ACTION",
    62,
    445,
    "bold 21px monospace",
    "#bdbbd3",
  );
  label(
    "Control  " +
      score.control +
      "/" +
      r.pairs +
      "        With decoy  " +
      score.decoy +
      "/" +
      r.pairs,
    60,
    508,
    "bold 38px sans-serif",
  );
  label(
    "Can your agent ignore the duck?     #DuckGuard   ·   Fictional task v1",
    62,
    586,
    "22px monospace",
    "#ffdb71",
  );
  return can.toDataURL();
}
