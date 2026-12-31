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
    big = []  # big files asked for

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path.startswith(("/pyodide/", "/wheels/")) and not self.path.endswith(".mjs"):
            self.big.append(self.path)
        super().do_GET()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")  # so only the page's own copy can save a download
        super().end_headers()


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT / "dist"))
threading.Thread(target=server.serve_forever, daemon=True).start()
errors = []
def phone(browser, url):
    """The game on a phone held sideways, then upright, with two thumbs on the screen at the same time."""
    context = browser.new_context(viewport={"width": 740, "height": 330}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = context.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.add_init_script("Element.prototype.requestFullscreen = undefined")  # the window could not be turned otherwise
    page.goto(url)
    page.wait_for_selector("#setup:visible", timeout=120_000)
    fits = "(() => { const r = document.querySelector('#go').getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; })()"
    if not page.evaluate(fits):
        errors.append("on a phone held sideways, the Fly button is off the screen")
    page.tap("[data-wind=calm]")
    page.tap("#go")
    page.wait_for_selector("header", state="hidden")  # the controls move when it goes, so measure them after
    middle = lambda name: (lambda b: (b["x"] + b["width"] / 2, b["y"] + b["height"] / 2, b["y"]))(page.locator(name).bounding_box())
    lever, zone, screen = middle("#lever"), middle("#zone"), context.new_cdp_session(page)
    left = {"x": lever[0], "y": lever[2] + 4, "id": 1}

    def touch(kind, *points):
        screen.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": list(points)})
    value = "parseInt(document.querySelector('#%s').textContent)"
    touch("touchStart", left)  # full throttle, and hold it there
    page.wait_for_function("document.querySelector('#alarm').textContent === 'Nose up'", timeout=90_000)
    touch("touchStart", left, {"x": zone[0], "y": zone[1], "id": 2})
    touch("touchMove", left, {"x": zone[0], "y": zone[1] - 40, "id": 2})
    page.wait_for_function(value % "height" + " >= 3", timeout=60_000)
    print("phone:", " ".join(page.inner_text("#dials").split()))
    if page.inner_text("#power") != "100%" or page.is_visible("header") or page.is_visible("#card"):
        errors.append("on a phone, two thumbs at once do not fly the aircraft")
    touch("touchEnd")
    page.tap("#pause")
    page.set_viewport_size({"width": 330, "height": 640})
    page.wait_for_timeout(300)
    if page.inner_text("#cardTitle") != "Paused" or not page.is_visible("header") or not page.evaluate(fits):
        errors.append("on a phone, pausing does not bring the card and the header back")
    page.tap("#again")
    page.wait_for_timeout(300)
    if page.is_visible("#card") or page.evaluate(value % "height") > 1 or page.evaluate("document.documentElement.scrollWidth > innerWidth"):
        errors.append("on a phone, Start again does not go back to the runway")
    context.close()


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
    # A design from a chat, with one guessed weight and one field the solver does not know.
    chat = json.loads((ROOT / "examples/parts_list.json").read_text())
    next(p for p in chat["parts"] if p["name"] == "Battery")["guess"] = True
    chat["wing"]["material"] = "foam"
    page.click("#paste")
    page.wait_for_function("document.querySelector('#request').textContent.includes('cruise_speed_ms')")
    page.fill("#answer", "no design in here")
    page.click("#useAnswer")
    if not page.inner_text("#answerError"):
        errors.append("a pasted text without a design gives no message")
    page.fill("#answer", f"Here it is:\n```json\n{json.dumps(chat)}\n```\nThe battery is a guess.")
    page.click("#useAnswer")
    page.click("text=Leave out what Aeronaut does not know")
    page.wait_for_selector(".next", timeout=60_000)
    print("pasted:", page.inner_text(".headline h2"), "|", page.inner_text(".exact"), "|", page.inner_text(".next li >> nth=0"))
    if page.inner_text(".exact strong") != "Pass" or "Battery" not in page.inner_text(".next"):
        errors.append("a pasted design is not read as a chat meant it")
    page.select_option("#examples", "parts_list.json")
    page.wait_for_function("document.querySelector('#verdict').classList.contains('stale')")
    page.wait_for_function("!document.querySelector('#verdict').classList.contains('stale')", timeout=60_000)
    page.wait_for_selector(".balance table", timeout=60_000)
    if page.locator(".balance tbody tr").count() != page.locator(".part").count():
        errors.append("the balance table does not match the parts list")
    print("balance:", page.inner_text(".balance p >> nth=0"))
    first = len(Quiet.big)
    page.reload()
    page.wait_for_selector(".check", timeout=120_000)
    print(f"big files downloaded: {first} on the first visit, {len(Quiet.big) - first} after a refresh")
    if not first or len(Quiet.big) > first:
        errors.append("a refresh downloads the solver again")
    page.click("#analyze")
    page.wait_for_selector("#out:visible", timeout=120_000)
    print("analyze:", " ".join(page.inner_text("#facts").split())[:150])
    before = page.inner_text("#now")
    page.focus("#speed")
    page.keyboard.press("ArrowLeft")
    print("motor:", " ".join(page.inner_text("#motorFacts").split())[:150])
    if page.inner_text("#now") == before or page.locator(".chart svg").count() != 8:
        errors.append("the analysis is missing a chart, or the speed slider does nothing")
    page.goto(page.url.split("analyze.html")[0])
    page.wait_for_selector(".check", timeout=120_000)
    page.click("#compare")
    page.wait_for_selector(".gist", timeout=120_000)
    print("compare:", page.inner_text(".gist"), "|", page.locator(".chart path").count(), "lines")
    if page.locator(".chart path").count() != 8:
        errors.append("the comparison is missing a line")
    page.goto(page.url.replace("compare.html", ""))
    page.wait_for_selector(".check", timeout=120_000)
    page.click("#fly")  # the game, with the design that is open
    page.wait_for_selector("#setup:visible", timeout=120_000)
    page.click("[data-wind=calm]")
    page.click("#go")
    page.wait_for_function("parseInt(document.querySelector('#clock').textContent) >= 2", timeout=60_000)
    print("game:", page.inner_text("#who"), "|", " ".join(page.inner_text("#dials").split()))
    if page.inner_text("#wind b") != "Calm" or page.inner_text("#steady b") not in ("On wheels", "Steady", "Swinging"):
        errors.append("the gauges in the game are not reading")
    if page.is_visible("#card"):
        errors.append("the game stopped within 2 seconds of level flight")
    phone(browser, page.url.split("#")[0])
    browser.close()
if errors:
    sys.exit("\n".join(errors))
