"""Open the built page in Chrome and check it gives the same labels as the command line.

Usage: python scripts/build_site.py && python scripts/smoke.py   (needs Playwright)
"""
import functools
import http.server
import json
import pathlib
import subprocess
import sys
import threading

from playwright.sync_api import Error, sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT / "dist"))
threading.Thread(target=server.serve_forever, daemon=True).start()
errors = []
with sync_playwright() as p:
    try:
        browser = p.chromium.launch(channel="chrome", args=["--disable-gpu"])  # the Chrome already installed
    except Error:
        browser = p.chromium.launch(args=["--disable-gpu"])  # or Playwright's own
    page = browser.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"http://127.0.0.1:{server.server_port}/")
    page.wait_for_selector(".check", timeout=120_000)
    for path in sorted((ROOT / "examples").glob("*.json")):
        page.set_input_files("#file", path)
        page.wait_for_function("document.querySelector('#verdict').classList.contains('stale')")
        page.wait_for_function("!document.querySelector('#verdict').classList.contains('stale')", timeout=60_000)
        shown = page.inner_text(".headline h2").replace("’", "'")
        out = subprocess.run([sys.executable, "-m", "aeronot", "check", path, "--json"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout
        wanted = json.loads(out)["words"]
        print(f"{path.name}: page {shown}, command line {wanted}")
        if shown != wanted:
            errors.append(f"{path.name} differs")
    page.click("#fly")  # the game, with the design that is open
    page.wait_for_selector("#setup:visible", timeout=120_000)
    page.click("[data-wind=calm]")
    page.click("#go")
    page.wait_for_function("parseInt(document.querySelector('#clock').textContent) >= 2", timeout=60_000)
    print("game:", page.inner_text("#who"), "|", " ".join(page.inner_text("#dials").split()))
    if page.is_visible("#card"):
        errors.append("the game stopped within 2 seconds of level flight")
    browser.close()
if errors:
    sys.exit("\n".join(errors))
