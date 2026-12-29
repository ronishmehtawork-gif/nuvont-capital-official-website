#!/usr/bin/env python3
"""Checks for the Contact form when enquiries go to a Google Sheet.

Nothing here talks to Google. It does two things:
  1. Runs docs/google-sheet-enquiries.gs against a pretend Google (node), to prove what lands in the Sheet.
  2. Builds a throw-away copy of the site with a pretend sheet address, opens it in a browser, and
     proves the form sends one enquiry, shows the thank-you message, and fails politely.
Screenshots go to SHOTS_DIR (default .tmp/shots).
"""

import functools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from check_visual import LAYOUT_CHECK  # noqa: E402

SHOTS = Path(os.environ.get("SHOTS_DIR", ROOT / ".tmp" / "shots"))
FAKE = "https://script.google.com/macros/s/AKfycbTESTONLY0123456789_-abcdefghij/exec"
errors = []


def expect(condition, message):
    if not condition:
        errors.append(message)


# ---------------------------------------------------------------- 1. the Google Apps Script
HARNESS = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[1], 'utf8');
const rows = []; let formats = []; let cache = {}; const tab = {name: null};
const sheet = {
  getLastRow: () => 1 + rows.length,
  getRange: (r, c, n, m) => ({
    setNumberFormat(f) { if (r > 1) { formats.push(f); } return this; },
    setValues(v) { if (r > 1) { rows.push(...v); } return this; },
    setFontWeight() { return this; },
  }),
  setFrozenRows() {}, setColumnWidth() {},
};
const env = {
  LockService: {getScriptLock: () => ({waitLock() {}, releaseLock() {}})},
  CacheService: {getScriptCache: () => ({get: k => cache[k] || null, put: (k, v) => { cache[k] = v; }})},
  Utilities: {formatDate: () => '21 Dec 2026 13:40:00'},
  ContentService: {createTextOutput: t => ({text: t})},
  SpreadsheetApp: {getActiveSpreadsheet: () => ({
    getSheetByName: n => tab.name === n ? sheet : null,
    insertSheet: n => { tab.name = n; return sheet; }})},
};
const api = new Function(...Object.keys(env), src + '; return {doPost, doGet};')(...Object.values(env));
const post = p => api.doPost({parameter: p}).text;
const out = {};
out.ok = post({Name: 'Asha', Number: '+91 98200 00000', 'Company or individual investor': 'Individual', Message: 'Hello'});
out.row = rows[0];
out.formula = post({Name: '=HYPERLINK("http://x")', Message: '+SUM(1)', Number: '-1', 'Company or individual investor': '@x'}) + '|' + rows[1].slice(1).join('|');
out.textFormat = formats.includes('@');
const before = rows.length;
out.honeypot = post({Name: 'Bot', Message: 'spam', hp_extra: 'x'}); out.honeypotSaved = rows.length - before;
const b2 = rows.length;
out.noName = post({Name: '  ', Message: 'hi'}); out.noMessage = post({Name: 'A', Message: ''});
out.invalidSaved = rows.length - b2;
post({Name: 'N'.repeat(500), Message: 'M'.repeat(9000), Number: '9'.repeat(200)});
const last = rows[rows.length - 1];
out.limits = [last[1].length, last[2].length, last[4].length];
post({Name: 'Ctl\u0000\u0007x', Message: 'line1\nline2'});
out.control = rows[rows.length - 1][1] + '|' + JSON.stringify(rows[rows.length - 1][4]);
cache = {}; const b3 = rows.length; let busy = 0;
for (let i = 0; i < 40; i++) { if (post({Name: 'F' + i, Message: 'flood'}) === 'busy') busy++; }
out.flood = [rows.length - b3, busy];
out.get = api.doGet().text; out.getSaved = rows.length;
out.rows = rows.length;
console.log(JSON.stringify(out));
"""


def check_script():
    if not shutil.which("node"):
        print("note: node is not installed, so the Google Apps Script test was skipped")
        return
    run = subprocess.run(["node", "-e", HARNESS, str(ROOT / "docs" / "google-sheet-enquiries.gs")],
                         capture_output=True, text=True)
    if run.returncode != 0:
        errors.append("script test could not run: " + run.stderr.strip()[:300])
        return
    r = json.loads(run.stdout)
    expect(r["ok"] == "ok" and r["row"] == ["21 Dec 2026 13:40:00", "Asha", "'+91 98200 00000", "Individual", "Hello"],
           f"script: a normal enquiry should be saved as one row, got {r['row']}")
    expect(r["textFormat"], "script: cells must be set to plain text before values are written")
    expect(r["formula"] == "ok|'=HYPERLINK(\"http://x\")|'-1|'@x|'+SUM(1)",
           f"script: text starting with = + - @ must be saved with a leading apostrophe, got {r['formula']}")
    expect(r["honeypot"] == "ok" and r["honeypotSaved"] == 0, "script: a filled honeypot must save nothing")
    expect(r["noName"] == "invalid" and r["noMessage"] == "invalid" and r["invalidSaved"] == 0,
           "script: name and message are required")
    expect(r["limits"] == [120, 40, 3000], f"script: length limits wrong: {r['limits']}")
    expect(r["control"] == 'Ctlx|"line1\\nline2"', f"script: control characters or line breaks wrong: {r['control']}")
    expect(r["flood"] == [30, 10], f"script: flood guard should accept 30 a minute, got {r['flood']}")
    expect(r["get"].startswith("Nuvont Capital enquiry form is running") and r["getSaved"] == r["rows"],
           "script: opening the address in a browser must show a status line and save nothing")


# ---------------------------------------------------------------- 2. the website form
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def build_copy(work):
    copy = work / "site"
    shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(
        "dist", "dist-godaddy", ".git", ".tmp", "__pycache__", "*.zip", "node_modules"))
    config = json.loads((copy / "site.config.json").read_text(encoding="utf-8"))
    config["contact_form"]["sheet_endpoint"] = FAKE
    (copy / "site.config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    run = subprocess.run([sys.executable, "build.py"], cwd=copy, capture_output=True, text=True)
    if run.returncode != 0:
        errors.append("build with a sheet address failed: " + (run.stdout + run.stderr).strip()[-300:])
        return None
    # The same wording, security and link checks must also pass with the sheet address switched on,
    # for the GitHub Pages build and for the GoDaddy fallback build.
    for build_flags in ([], ["--godaddy", "--live"]):
        if build_flags:
            run = subprocess.run([sys.executable, "build.py", *build_flags], cwd=copy, capture_output=True, text=True)
            if run.returncode != 0:
                errors.append("GoDaddy build with a sheet address failed: " + (run.stdout + run.stderr).strip()[-300:])
                continue
        run = subprocess.run([sys.executable, "tests/check_static.py", *build_flags], cwd=copy, capture_output=True, text=True)
        if run.returncode != 0:
            errors.append(f"static checks {' '.join(build_flags)} with a sheet address: " + (run.stdout + run.stderr).strip()[-400:])
    htaccess = copy / "dist-godaddy" / ".htaccess"
    if htaccess.is_file():
        expect("connect-src https://script.google.com https://script.googleusercontent.com" in htaccess.read_text(encoding="utf-8"),
               "GoDaddy .htaccess must carry the same page policy as the pages")
    subprocess.run([sys.executable, "build.py"], cwd=copy, capture_output=True, text=True)   # back to the Pages build
    return copy


def check_site(copy):
    from playwright.sync_api import sync_playwright
    config = json.loads((copy / "site.config.json").read_text(encoding="utf-8"))
    base = config["publishing"]["base_path"]
    served = Path(tempfile.mkdtemp())
    shutil.copytree(copy / "dist", served / base.strip("/") if base.strip("/") else served, dirs_exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(served)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    site = f"http://127.0.0.1:{server.server_port}{base}"
    origin = f"http://127.0.0.1:{server.server_port}"
    SHOTS.mkdir(parents=True, exist_ok=True)

    html = (copy / "dist" / "contact" / "index.html").read_text(encoding="utf-8")
    # Sending is allowed to Google's script addresses only. When visitor counting is on, the policy may also
    # name the Google Analytics addresses, and nothing else.
    sending = set(re.search(r"connect-src ([^;]*);", html).group(1).split())
    sheet_hosts = {"https://script.google.com", "https://script.googleusercontent.com"}
    counting_hosts = {"https://*.google-analytics.com", "https://*.analytics.google.com",
                      "https://*.googletagmanager.com"}
    expect(sheet_hosts <= sending and sending - sheet_hosts in (set(), counting_hosts),
           "site: the policy must allow only Google's script addresses for sending")
    expect("form-action 'none'" in html and "mailto:" not in html.split("<form")[1].split(">")[0],
           "site: the form must not point anywhere itself")

    with sync_playwright() as p:
        browser = p.chromium.launch()

        for label, viewport, phone in (("desktop", {"width": 1512, "height": 900}, False),
                                       ("phone", {"width": 393, "height": 852}, True)):
            context = browser.new_context(viewport=viewport, reduced_motion="reduce", is_mobile=phone)
            page = context.new_page()
            seen, console = [], []
            page.on("console", lambda m: m.type in ("error", "warning") and console.append(m.text))
            page.on("pageerror", lambda e: console.append(str(e)))
            sent = []
            mode = {"fail": False}

            def route(r, _request, sent=sent, mode=mode):
                if mode["fail"]:
                    r.abort("failed")
                else:
                    sent.append(r.request.post_data or "")
                    r.fulfill(status=200, content_type="text/plain", body="ok")
            page.route("https://script.google.com/**", route)
            page.goto(site + "contact/", wait_until="networkidle")
            page.evaluate("document.fonts.ready")

            form = page.locator("form[data-enquiry]")
            expect(form.get_attribute("data-endpoint") == FAKE and form.get_attribute("action") is None,
                   f"{label}: form should carry the sheet address and no action")
            expect(page.locator("form input, form textarea").count() == 5, f"{label}: four fields and one hidden extra expected")
            size = page.locator("#f-extra").locator("xpath=..").bounding_box() or {"width": 0, "height": 0}
            expect(size["width"] <= 1 and size["height"] <= 1
                   and page.locator("#f-extra").get_attribute("tabindex") == "-1"
                   and page.locator("#f-extra").evaluate("e => e.closest('[aria-hidden=true]') !== null"),
                   f"{label}: the robot field must be invisible, skipped by keyboard and hidden from screen readers")
            submit = page.locator("form button[type=submit]")
            expect(submit.is_enabled(), f"{label}: Submit should be enabled once the page script runs")
            expect(not page.locator("[data-thanks]").is_visible() and not page.locator("[data-error]").is_visible(),
                   f"{label}: thank-you and error must start hidden")
            page.screenshot(path=str(SHOTS / f"contact-form-sheet-{label}.png"), full_page=True)

            submit.click()
            page.wait_for_timeout(300)
            expect(sent == [], f"{label}: an empty form must send nothing")

            page.fill("#f-name", "Test Person")
            page.fill("#f-number", "+91 98200 00000")
            page.fill("#f-type", "Individual investor")
            page.fill("#f-message", "Testing the form. I would like to know more.")
            page.evaluate("document.querySelector('form[data-enquiry] button[type=submit]').click(); "
                          "document.querySelector('form[data-enquiry] button[type=submit]').click()")
            page.wait_for_selector("[data-thanks]:not([hidden])", timeout=4000)
            expect(len(sent) == 1, f"{label}: one click must send exactly one enquiry, sent {len(sent)}")
            body = sent[0] if sent else ""
            for part in ("Name=Test+Person", "Number=%2B91+98200+00000", "Message=Testing+the+form"):
                expect(part in body, f"{label}: enquiry body is missing {part}: {body[:120]}")
            expect(page.locator("[data-thanks]").is_visible() and not form.is_visible(),
                   f"{label}: thank-you must replace the form")
            expect(not page.locator("#form-note").is_visible(), f"{label}: the Submit note should hide after sending")
            text = page.locator("[data-thanks]").inner_text()
            expect("Thank you for submitting your enquiry" in text and "Our team will connect with you shortly" in text,
                   f"{label}: thank-you wording wrong: {text!r}")
            expect(page.evaluate("document.activeElement.hasAttribute('data-thanks')"),
                   f"{label}: focus should move to the thank-you message")
            problems = page.evaluate(LAYOUT_CHECK)["problems"]
            expect(not problems, f"{label}: thank-you layout: {problems}")
            page.screenshot(path=str(SHOTS / f"contact-thanks-{label}.png"), full_page=True)

            # A robot-filled form looks fine to the robot and sends nothing.
            page.goto(site + "contact/", wait_until="networkidle")
            sent.clear()
            page.fill("#f-name", "Robot")
            page.fill("#f-message", "buy now")
            page.evaluate("document.getElementById('f-extra').value = 'http://spam'")
            page.click("form button[type=submit]")
            page.wait_for_selector("[data-thanks]:not([hidden])", timeout=4000)
            expect(sent == [], f"{label}: a robot-filled form must send nothing")

            # When the sending fails the visitor can try again, and nothing is lost.
            page.goto(site + "contact/", wait_until="networkidle")
            sent.clear()
            mode["fail"] = True
            page.fill("#f-name", "Retry Person")
            page.fill("#f-message", "Second try")
            page.click("form button[type=submit]")
            page.wait_for_selector("[data-error]:not([hidden])", timeout=4000)
            expect(form.is_visible() and not page.locator("[data-thanks]").is_visible(),
                   f"{label}: after a failed send the form must stay and no thank-you may show")
            expect(page.input_value("#f-name") == "Retry Person", f"{label}: typed text must be kept after a failed send")
            expect(submit.is_enabled() and submit.text_content().strip() == "Submit", f"{label}: Submit must work again after a failure")
            expect("contact@" in page.locator("[data-error]").inner_text(), f"{label}: error must show the public email")
            problems = page.evaluate(LAYOUT_CHECK)["problems"]
            expect(not problems, f"{label}: error layout: {problems}")
            page.screenshot(path=str(SHOTS / f"contact-error-{label}.png"), full_page=True)
            mode["fail"] = False
            page.click("form button[type=submit]")
            page.wait_for_selector("[data-thanks]:not([hidden])", timeout=4000)
            expect(len(sent) == 1, f"{label}: the retry should send once")

            # The page policy must stop anything else leaving the page.
            blocked = page.evaluate("""() => fetch('https://example.com/x', {mode: 'no-cors'}).then(() => 'allowed', () => 'blocked')""")
            expect(blocked == "blocked", f"{label}: the page policy let a request to another site through")
            context.close()

        context = browser.new_context(viewport={"width": 393, "height": 852}, java_script_enabled=False)
        page = context.new_page()
        page.goto(site + "contact/", wait_until="networkidle")
        expect(page.locator("noscript .form-error").count() == 1 or "Sending an enquiry needs JavaScript" in page.content(),
               "no scripts: the email fallback message is missing")
        expect(page.locator("form button[type=submit]").is_disabled(), "no scripts: Submit should be disabled")
        context.close()
        browser.close()
    server.shutdown()


def main():
    check_script()
    work = Path(tempfile.mkdtemp())
    copy = build_copy(work)
    if copy:
        check_site(copy)
    shutil.rmtree(work, ignore_errors=True)
    if errors:
        print(f"FAILED: {len(errors)} problem(s)")
        for line in errors[:60]:
            print("  -", line)
        sys.exit(1)
    print("PASSED: Google Apps Script rules, one enquiry per click, thank-you message, robot field, "
          "failed-send retry, page policy and no-script fallback")


if __name__ == "__main__":
    main()
