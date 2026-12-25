"""Renders site/index.html (with the current site/prices.json) to a grayscale
PNG sized for a Kindle Paperwhite (11th gen, 1236x1648), for devices that
can't run the live page themselves. Requires: pip install playwright,
then `playwright install chromium`. Also uses ImageMagick's `convert`."""
import http.server
import os
import subprocess
import sys
import threading

from playwright.sync_api import sync_playwright

SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site")
PORT = 8765
W, H = 1236, 1648  # Kindle Paperwhite (11th gen) panel resolution


def serve():
    os.chdir(SITE)
    http.server.HTTPServer(("127.0.0.1", PORT),
                            http.server.SimpleHTTPRequestHandler).serve_forever()


threading.Thread(target=serve, daemon=True).start()

raw = os.path.join(SITE, "dashboard-raw.png")
out = os.path.join(SITE, "dashboard.png")

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": W, "height": H})
    page.goto(f"http://127.0.0.1:{PORT}/index.html")
    page.wait_for_timeout(1500)  # let prices.json load and the SVG draw
    page.screenshot(path=raw)
    browser.close()

# Kindle's eips/FBInk is happiest with plain 8-bit grayscale, no alpha.
subprocess.run(["convert", raw, "-colorspace", "Gray", "-depth", "8",
                 "-type", "Grayscale", out], check=True)
os.remove(raw)
print("wrote", out)
