# /// script
# requires-python = ">=3.12"
# dependencies = ["playwright", "pillow"]
# ///
"""Bot xabarlari uchun sarlavha rasmlari: uv run scripts/banners.py

Gaplar tgcloud/lib/day.js dan olinadi, shuning uchun ilova, bot va rasm bitta gapni aytadi.
"""
import base64
import glob
import io
import json
import os
import subprocess
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "app/public/banner"
LIST = """
import { headlineOf } from './tgcloud/lib/day.js';
import { MOST, bannerOf } from './tgcloud/lib/banner.js';
const day = '2026-01-10', make = (n, due) => Array.from({ length: n }, () => ({ due }));
const out = [];
const add = (tasks) => out.push({ name: bannerOf(tasks, day), lines: headlineOf(tasks, day), late: tasks.some((t) => t.due && t.due < day) });
for (let now = 1; now <= MOST; now++) for (let late = 0; late <= now; late++) add([...make(late, '2026-01-01'), ...make(now - late, day)]);
for (let later = 0; later <= MOST; later++) add(make(later, null));
out.push({ name: 'start', lines: ['Ertalab 08:30 da', 'ishlaringiz tayyor.'], late: false });
out.push({ name: 'begona', lines: ['Bu shaxsiy bot.', 'Faqat egasi uchun.'], late: false });
console.log(JSON.stringify(out));
"""
PAGE = """<!doctype html><meta charset=utf-8><style>
@font-face { font-family: Onest; src: url(data:font/woff2;base64,%s); font-weight: 100 900 }
* { margin: 0; box-sizing: border-box }
body { width: 1200px; height: 600px; overflow: hidden; background: #131811; font-family: Onest }
.field { position: absolute; inset: 0; background: var(--field); clip-path: polygon(0 0, 100%% 0, 100%% 74%%, 0 92%%) }
.sun { position: absolute; right: 30px; top: 250px; width: 520px; height: 520px; border-radius: 50%%; background: var(--sun) }
h1 { position: absolute; left: 60px; top: 56px; color: #131811; font-size: 124px; line-height: 1; font-weight: 800; letter-spacing: -0.045em; white-space: pre }
[data-mood=calm] { --field: #c6f648; --sun: #aee22b } [data-mood=late] { --field: #fd8358; --sun: #f56f40 }
</style><body><div class=field><div class=sun></div></div><h1></h1>"""


def main() -> None:
    items = json.loads(subprocess.run(["node", "--input-type=module", "-e", LIST], cwd=ROOT, check=True, capture_output=True, text=True).stdout)
    font = base64.b64encode((ROOT / "app/src/fonts/onest-latin-wght-normal.woff2").read_bytes()).decode()
    chrome = sorted(glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-linux*/chrome")))
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.png"):
        old.unlink()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome[-1] if chrome else None)
        page = browser.new_page(viewport={"width": 1200, "height": 600})
        page.set_content(PAGE % font)
        page.evaluate("document.fonts.load('800 124px Onest')")
        for item in items:
            wide = page.evaluate("""({ lines, late }) => {
                document.body.dataset.mood = late ? 'late' : 'calm'
                const h1 = document.querySelector('h1')
                h1.textContent = lines.join('\\n')
                return h1.getBoundingClientRect().right
            }""", item)
            assert wide <= 1150, f"{item['name']} sig'madi: {wide}"
            image = Image.open(io.BytesIO(page.screenshot())).convert("RGB").quantize(48)
            image.save(OUT / f"{item['name']}.png", optimize=True)
        browser.close()
    print(len(items), "ta rasm,", sum(f.stat().st_size for f in OUT.glob("*.png")) // 1024, "KB")


if __name__ == "__main__":
    main()
