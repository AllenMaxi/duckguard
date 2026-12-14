"""Build the offline prediction game exclusively from bundled public pilot runs."""

from pathlib import Path
import base64
import json

root = Path(__file__).parent
assets = root / "static"
docs = root / "docs"


def build():
    runs = [
        json.loads((docs / f"{name}.jsonl").read_text())
        for name in ("blind", "stations")
    ]
    art = (
        (assets / "art.js")
        .read_text()
        .split("export async function card")[0]
        .replace("export function", "function")
    )
    image = base64.b64encode((assets / "duck.svg").read_bytes()).decode()
    art = art.replace("/duck.svg", "data:image/svg+xml;base64," + image)
    return (
        (assets / "challenge.html")
        .read_text()
        .replace("/*SCENE*/", art)
        .replace("/*STYLE*/", (assets / "style.css").read_text())
        .replace("/*PILOT*/[]", json.dumps(runs).replace("<", r"\u003c"))
    )


if __name__ == "__main__":
    (docs / "index.html").write_text(build())
