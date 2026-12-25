"""Pre-renders site/index.html as grayscale PNGs for a jailbroken Kindle
Paperwhite 11 (1236x1648), one image per hour from now until prices run out.

site/frames.tar.gz   <hours since 1970>.png for each hour; the Kindle picks by clock
site/dashboard.png   the current hour, for looking at in a browser

Needs: pip install playwright pillow; playwright install chromium"""
import datetime as dt
import functools
import http.server
import io
import json
import os
import shutil
import tarfile
import threading
import time

from PIL import Image
from playwright.sync_api import sync_playwright

SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site")
W, H = 1236, 1648

handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=SITE)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()

slots = json.load(open(os.path.join(SITE, "prices.json")))["slots"]
hours = sorted({int(dt.datetime.fromisoformat(s[0]).timestamp()) // 3600 for s in slots})
now = int(time.time()) // 3600
hours = [h for h in hours if h >= now]
if not hours:
    raise SystemExit("prices.json has no current prices")

with sync_playwright() as p, tarfile.open(os.path.join(SITE, "frames.tar.gz"), "w:gz") as tar:
    browser = p.chromium.launch(executable_path=os.environ.get("CHROME"))
    page = browser.new_page(viewport={"width": W, "height": H})
    page.clock.set_fixed_time(dt.datetime.fromtimestamp(hours[0] * 3600 + 60, dt.timezone.utc))
    page.goto(f"http://127.0.0.1:{srv.server_port}/index.html?hourly")
    page.wait_for_function("data !== null")
    for h in hours:
        page.clock.set_fixed_time(dt.datetime.fromtimestamp(h * 3600 + 60, dt.timezone.utc))
        page.evaluate("draw()")
        buf = io.BytesIO()
        Image.open(io.BytesIO(page.screenshot())).convert("L").save(buf, "PNG")
        info = tarfile.TarInfo(f"{h}.png")
        info.size, info.mtime = buf.tell(), int(time.time())
        buf.seek(0)
        tar.addfile(info, buf)
        if h == hours[0]:
            with open(os.path.join(SITE, "dashboard.png"), "wb") as f:
                f.write(buf.getvalue())
    browser.close()
print(f"wrote {len(hours)} images")
