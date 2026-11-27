# render.py - runs extract.py, then fills viewer.html and writes one self-contained HTML page.
#
# Use:  python -I render.py [--config codemap.config.json] [--out <file.html>]
# The page needs no web access: ELK.js, the font (Inter) and the agent logos are embedded from vendor/.

import argparse
import base64
import json
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # python -I leaves the script folder off the path
from codemap_files import load_config  # noqa: E402


# ----------------------------------------------------------------------------------------------------------------------
HERE = pathlib.Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="codemap.config.json")
    ap.add_argument("--out", default=None, help="the HTML file to write (default: \"out\" from the config)")
    a = ap.parse_args()
    cfg = load_config(a.config)
    out = pathlib.Path(a.out).resolve() if a.out else cfg["out"]
    js  = out.with_suffix(".json")

    r = subprocess.run([sys.executable, "-I", str(HERE / "extract.py"), "--config", str(pathlib.Path(a.config).resolve()),
                        "--out", str(js)])
    if r.returncode:
        return r.returncode

    vendor = HERE / "vendor"
    data   = json.loads(js.read_text(encoding="utf-8"))
    page   = (HERE / "viewer.html").read_text(encoding="utf-8")
    slots  = {
        "/*SLOT_TITLE*/":  (data.get("title") or "Code Map").replace("<", "&lt;"),
        "/*SLOT_INTER*/":  base64.b64encode((vendor / "Inter.woff2").read_bytes()).decode(),
        "/*SLOT_ELK*/":    (vendor / "elk.bundled.js").read_text(encoding="utf-8"),
        # "</" inside a <script> block would end it early, so the JSON escapes it
        "/*SLOT_DATA*/":   json.dumps(data, ensure_ascii=False).replace("</", "<\\/"),
        "/*SLOT_AGY*/":    base64.b64encode((vendor / "agy.png").read_bytes()).decode(),
        "/*SLOT_CLAUDE*/": (vendor / "claude.svg").read_text(encoding="utf-8").strip().replace("'", "\\'"),
    }
    for k, v in slots.items():
        if k not in page:
            print(f"render: slot {k} is missing in viewer.html")
            return 1
        page = page.replace(k, v, 1)
    out.write_text(page, encoding="utf-8")
    print(f"render: {out} ({out.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
