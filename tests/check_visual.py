#!/usr/bin/env python3
"""Browser checks with Playwright for the Figma-based design: layout at desktop, laptop,
tablet and phone widths, text size, fonts, images, console errors, phone menu, principles
slider, accordion, enquiry form, loading screen, motion settings and no-script use.

Screenshots are written to the folder given in SHOTS_DIR (default: .tmp/shots).
"""

import functools
import json
import os
import shutil
import sys
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "site.config.json").read_text())
sys.path.insert(0, str(ROOT))
from build import DIST, FORM_ENDPOINT, PUB  # noqa: E402
BASE = PUB["base_path"]
SHOTS = Path(os.environ.get("SHOTS_DIR", ROOT / ".tmp" / "shots"))

PAGES = ["", "our-offerings/", "team/", "contact/", "disclaimer/", "privacy/", "terms/", "404.html"]
# name, width, height, is a phone, save screenshots
VIEWPORTS = [
    ("desktop-1512", 1512, 900, False, True),
    ("desktop-1280", 1280, 800, False, False),
    ("laptop-1024", 1024, 768, False, False),
    ("tablet-768", 768, 1024, True, False),
    ("mobile-393", 393, 852, True, True),
    ("narrow-320", 320, 720, True, False),
]

LAYOUT_CHECK = """
() => {
  const out = [];
  const vw = document.documentElement.clientWidth;
  if (document.documentElement.scrollWidth > vw) {
    out.push(`page scrolls sideways: ${document.documentElement.scrollWidth} > ${vw}`);
  }
  const ignore = el => el.closest('.visually-hidden, .skip-link, head, script');
  const shown = el => el.checkVisibility ? el.checkVisibility({visibilityProperty: true}) : el.offsetParent !== null;
  const label = el => el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().replace(/\\s+/g, '.') : '');
  for (const el of document.body.querySelectorAll('*')) {
    if (ignore(el) || !shown(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0) continue;
    if (el.closest('.site-nav') && document.documentElement.classList.contains('js') && vw <= 820) continue;
    if (r.right > vw + 0.5 || r.left < -0.5) {
      // Decorative artwork may be cropped by its own section.
      if (el.closest('.about-mark')) continue;
      out.push(`${label(el)} sticks out (${Math.round(r.left)} to ${Math.round(r.right)})`);
    }
  }
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let node, smallest = 999;
  while ((node = walker.nextNode())) {
    const el = node.parentElement;
    if (!node.textContent.trim() || ignore(el) || !shown(el)) continue;
    const size = parseFloat(getComputedStyle(el).fontSize);
    smallest = Math.min(smallest, size);
    // The Figma phone board sets the footer legal lines at 10px and the Offerings lens captions at 11px.
    const floor = el.closest('.footer-legal') ? 10 : el.closest('.lens') ? 11 : 12;
    if (size < floor) out.push(`text below ${floor}px in ${label(el)}: ${size}`);
    const range = document.createRange();
    range.selectNodeContents(node);
    for (const r of range.getClientRects()) {
      if (r.right > vw + 0.5 || r.left < -0.5) out.push(`text runs off screen: "${node.textContent.trim().slice(0, 40)}"`);
      for (let box = el; box && box !== document.body; box = box.parentElement) {
        const style = getComputedStyle(box);
        if (style.overflow === 'visible') continue;
        const b = box.getBoundingClientRect();
        if (r.right > b.right + 1 || r.bottom > b.bottom + 1) out.push(`text clipped inside ${label(box)}`);
      }
    }
  }
  const brokenImages = [...document.images].filter(i => shown(i) && (!i.complete || i.naturalWidth === 0));
  for (const i of brokenImages) out.push('image did not load: ' + i.getAttribute('src'));
  for (const family of ['Source Serif 4', 'Jost']) {
    if (![...document.fonts].some(f => f.family.replace(/["']/g, '') === family && f.status === 'loaded')) {
      out.push('font not loaded: ' + family);
    }
  }
  return {problems: [...new Set(out)], smallest};
}
"""

errors = []


def expect(condition, message):
    if not condition:
        errors.append(message)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve():
    """Serve dist/ under the same sub-path that GitHub Pages will use."""
    root = Path(tempfile.mkdtemp())
    sub = BASE.strip("/")
    shutil.copytree(DIST, root / sub if sub else root, dirs_exist_ok=True)
    handler = functools.partial(Quiet, directory=str(root))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}{BASE}"


def watch(page, origin, where):
    page.on("console", lambda m: m.type in ("error", "warning")
            and errors.append(f"{where}: console {m.type}: {m.text}"))
    page.on("pageerror", lambda e: errors.append(f"{where}: script error: {e}"))
    page.on("requestfailed", lambda r: errors.append(f"{where}: request failed: {r.url}"))
    page.on("request", lambda r: expect(r.url.startswith(origin) or r.url.startswith("data:"),
                                        f"{where}: request to another site: {r.url}"))
    page.on("response", lambda r: expect(r.status < 400, f"{where}: {r.status} for {r.url}"))


def load(page, url):
    page.goto(url, wait_until="networkidle")
    page.evaluate("""async () => {
      for (const img of document.images) img.loading = 'eager';
      await Promise.all([...document.images].map(i => i.decode().catch(() => {})));
      await document.fonts.ready;
    }""")


def visible_slides(page):
    return page.evaluate("[...document.querySelectorAll('.slide')].map((s, i) => s.hidden ? null : i + 1).filter(Boolean)")


def active_dot(page):
    return page.evaluate("[...document.querySelectorAll('.dot')].findIndex(d => d.getAttribute('aria-current') === 'true') + 1")


def check_slider(page, where):
    count = page.locator(".slide").count()
    expect(count == 5, f"{where}: expected 5 principles, found {count}")
    expect(visible_slides(page) == [1], f"{where}: should start on step 1, shows {visible_slides(page)}")
    expect(active_dot(page) == 1, f"{where}: first dot should be active")
    page.locator(".slider-next").click()
    expect(visible_slides(page) == [2] and active_dot(page) == 2, f"{where}: Next did not move to step 2")
    page.locator(".slider-prev").click()
    expect(visible_slides(page) == [1], f"{where}: Previous did not return to step 1")
    # The Figma phone board shows no Previous button on step 1, so the loop is tried with the keyboard there.
    if page.locator(".slider-prev").is_visible():
        page.locator(".slider-prev").click()
    else:
        page.locator("[data-slider]").focus()
        page.keyboard.press("ArrowLeft")
    expect(visible_slides(page) == [5], f"{where}: Previous from step 1 should loop to step 5")
    page.locator(".dot").nth(2).click()
    expect(visible_slides(page) == [3], f"{where}: a dot did not open step 3")
    page.locator("[data-slider]").focus()
    page.keyboard.press("ArrowRight")
    expect(visible_slides(page) == [4], f"{where}: arrow key did not move on")
    page.locator(".dot").nth(0).click()


def main():
    if SHOTS.exists():
        shutil.rmtree(SHOTS)
    SHOTS.mkdir(parents=True)
    server, site = serve()
    origin = site[: site.index(BASE)] if BASE != "/" else site
    smallest_seen = 999
    runs = 0

    with sync_playwright() as p:
        browser = p.chromium.launch()

        for name, width, height, phone, keep in VIEWPORTS:
            context = browser.new_context(viewport={"width": width, "height": height},
                                          is_mobile=phone, has_touch=phone,
                                          reduced_motion="reduce")
            for path in PAGES:
                page = context.new_page()
                where = f"{name} /{path}"
                watch(page, origin, where)
                load(page, site + path)
                result = page.evaluate(LAYOUT_CHECK)
                errors.extend(f"{where}: {x}" for x in result["problems"])
                smallest_seen = min(smallest_seen, result["smallest"])
                runs += 1
                if keep:
                    slug = path.strip("/").replace(".html", "") or "home"
                    page.screenshot(path=str(SHOTS / f"{name}__{slug}.png"), full_page=True)
                page.close()
            context.close()

        # Home page content and the Performance card sit where the board puts them.
        context = browser.new_context(viewport={"width": 1512, "height": 900}, reduced_motion="reduce")
        page = context.new_page()
        watch(page, origin, "desktop home")
        load(page, site)
        expect(page.locator("h1").inner_text().strip() == "Backing the leaders of tomorrow, today.",
               "home: main headline changed")
        expect(page.locator(".lens").count() == 6, "home: six Beacon lenses expected")
        if CONFIG["performance"]["enabled"]:
            card = page.locator(".perf").bounding_box()
            hero = page.locator(".hero-img").bounding_box()
            expect(card is not None and hero is not None and card["x"] + card["width"] <= hero["x"] + hero["width"],
                   "home: Performance card should sit inside the hero image width")
            expect(card["y"] > hero["y"] and card["y"] < hero["y"] + hero["height"],
                   "home: Performance card should start on the hero image")
        else:
            expect(page.locator(".perf").count() == 0, "home: Performance card should be removed")
        check_slider(page, "desktop slider")
        expect(page.locator(".site-header").evaluate("e => getComputedStyle(e).borderBottomWidth") == "0px",
               "home: header should have no rule")
        context.close()

        # Header rule only on Team and Contact, as on the board.
        context = browser.new_context(viewport={"width": 1512, "height": 900}, reduced_motion="reduce")
        for path in ("team/", "contact/"):
            page = context.new_page()
            load(page, site + path)
            expect(page.locator(".site-header").evaluate("e => getComputedStyle(e).borderBottomWidth") == "1px",
                   f"/{path}: header rule missing")
            page.close()
        context.close()

        # Accordion on Our Offerings.
        context = browser.new_context(viewport={"width": 1512, "height": 900}, reduced_motion="reduce")
        page = context.new_page()
        watch(page, origin, "accordion")
        load(page, site + "our-offerings/")
        panels = page.locator("details.accordion")
        expect(panels.count() == 3, "offerings: three accordion panels expected")
        expect(panels.nth(0).get_attribute("open") is not None, "offerings: first panel should start open")
        expect(panels.nth(1).get_attribute("open") is None, "offerings: second panel should start closed")
        panels.nth(1).locator("summary").click()
        expect(panels.nth(1).get_attribute("open") is not None, "offerings: second panel did not open")
        panels.nth(1).locator("summary").click()
        expect(panels.nth(1).get_attribute("open") is None, "offerings: second panel did not close")
        expect(page.locator(".fact").count() == 6, "offerings: six fund facts expected")
        expect(page.locator(".type-list li").count() == 3, "offerings: three investment types expected")
        context.close()

        # Phone: menu, keyboard, slider and form.
        context = browser.new_context(viewport={"width": 393, "height": 852}, is_mobile=True, has_touch=True,
                                      reduced_motion="reduce")
        page = context.new_page()
        watch(page, origin, "phone interaction")
        load(page, site)
        button = page.locator(".menu-button")
        nav = page.locator("#site-nav")
        expect(button.is_visible() and not nav.is_visible(), "menu: should start closed")
        page.keyboard.press("Tab")
        expect(page.evaluate("document.activeElement.className") == "skip-link",
               "keyboard: first Tab should reach the skip link")
        button.click()
        page.wait_for_timeout(500)
        expect(nav.is_visible() and button.get_attribute("aria-expanded") == "true", "menu: did not open")
        expect(page.locator(".nav-link").count() >= 3, "menu: links missing")
        expect(page.locator(".menu-close").is_visible(), "menu: Close button missing")
        page.screenshot(path=str(SHOTS / "mobile-393__menu-open.png"))
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)
        expect(not nav.is_visible() and button.get_attribute("aria-expanded") == "false",
               "menu: Escape did not close it")
        button.click()
        page.wait_for_timeout(400)
        page.locator(".menu-close").click()
        page.wait_for_timeout(500)
        expect(not nav.is_visible(), "menu: Close button did not close it")
        page.locator("[data-slider]").scroll_into_view_if_needed()
        check_slider(page, "phone slider")
        context.close()

        # Enquiry form.
        context = browser.new_context(viewport={"width": 1512, "height": 900}, reduced_motion="reduce")
        page = context.new_page()
        watch(page, origin, "contact form")
        load(page, site + "contact/")
        form = page.locator("form[data-enquiry]")
        if FORM_ENDPOINT:
            expect(form.get_attribute("data-endpoint") == FORM_ENDPOINT and form.get_attribute("action") is None,
                   "form: should carry the configured sheet address and no action")
            expect(page.locator("form input, form textarea").count() == 5, "form: four fields and one hidden extra expected")
        else:
            expect(form.get_attribute("action") == "mailto:" + CONFIG["company"]["email"],
                   "form: action should be the official address only")
            expect(page.locator("form input, form textarea").count() == 4, "form: four fields expected")
        for field in page.locator("form input, form textarea").all():
            expect(field.get_attribute("name") and field.get_attribute("id"), "form: every field needs a name and an id")
            expect(page.locator(f"label[for='{field.get_attribute('id')}']").count() == 1,
                   "form: every field needs a label")
        expect(page.evaluate("document.querySelector('form[data-enquiry]').checkValidity()") is False,
               "form: empty form should not be valid")
        context.close()

        # Loading screen: shows once per visit, never under reduced motion.
        context = browser.new_context(viewport={"width": 1512, "height": 900}, reduced_motion="no-preference")
        page = context.new_page()
        page.goto(site, wait_until="domcontentloaded")
        expect("intro-on" in page.evaluate("document.documentElement.className"),
               "loader: should be switched on for the first visit")
        expect(page.locator("#intro").is_visible(), "loader: should be visible on the first visit")
        for _ in range(90):
            if "intro-on" not in page.evaluate("document.documentElement.className"):
                break
            page.wait_for_timeout(100)
        expect(not page.locator("#intro").is_visible(), "loader: should be gone when finished")
        page.goto(site + "team/", wait_until="networkidle")
        expect("intro-on" not in page.evaluate("document.documentElement.className"),
               "loader: should not show again in the same visit")
        context.close()
        context = browser.new_context(viewport={"width": 1512, "height": 900}, reduced_motion="reduce")
        page = context.new_page()
        load(page, site)
        expect("intro-on" not in page.evaluate("document.documentElement.className"),
               "loader: must be skipped when the visitor asks for reduced motion")
        context.close()

        # Without scripts everything must still be readable and reachable.
        context = browser.new_context(viewport={"width": 393, "height": 852},
                                      java_script_enabled=False, is_mobile=True)
        page = context.new_page()
        page.goto(site, wait_until="networkidle")
        expect(page.locator("#site-nav a").first.is_visible(), "no scripts: navigation hidden")
        expect(not page.locator(".menu-button").is_visible(), "no scripts: Menu button should be hidden")
        expect(page.locator(".slide").nth(4).is_visible(), "no scripts: principles hidden")
        expect(page.locator(".lens").nth(5).is_visible(), "no scripts: Beacon lenses hidden")
        expect(page.locator("h1").is_visible(), "no scripts: headline hidden")
        expect(not page.locator("#intro").is_visible(), "no scripts: loader should not block the page")
        context.close()
        browser.close()

    server.shutdown()
    if errors:
        print(f"FAILED: {len(errors)} problem(s)")
        for line in errors[:80]:
            print("  -", line)
        sys.exit(1)
    print(f"PASSED: {runs} page and screen-size runs, no sideways scroll or clipping, "
          f"smallest text {smallest_seen:g}px; menu, keyboard, slider, accordion, form, "
          "loader, motion and no-script checks")


if __name__ == "__main__":
    main()
