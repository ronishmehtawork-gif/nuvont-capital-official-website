#!/usr/bin/env python3
"""Build the Nuvont Capital website into dist/.

Standard library only. Reads site.config.json, fills the page bodies in pages/
and wraps each one in the shared header and footer. The design follows the
Figma board "Nuvont Capital Management - Review" (Home, Our Offerings, Team,
Contact Us, Menu, loading and flash screens).

Drop-in assets: if a real headshot exists at assets/team/<slug>.jpg it is used
automatically. Otherwise a neutral placeholder is shown.
"""

import json
import os
import re
import shutil
import sys
import zipfile
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT / "site.config.json").read_text(encoding="utf-8"))

# Two ways to publish the same pages: GitHub Pages (the preview, under a
# sub-path) and GoDaddy hosting (the domain root, with an .htaccess file).
# `python3 build.py --godaddy` makes the GoDaddy folder and an upload zip.
GODADDY = "--godaddy" in sys.argv or os.environ.get("NUVONT_TARGET") == "godaddy"
DIST = ROOT / ("dist-godaddy" if GODADDY else "dist")
UPLOAD_ZIP = ROOT / "nuvont-capital-godaddy-upload.zip"

PUB = dict(CONFIG["publishing"])
if GODADDY:
    PUB["base_path"] = "/"
# `python3 build.py --godaddy --live` makes the go-live build for the real domain: the only
# build that search engines may index. The preview and the plain GoDaddy build stay noindex.
LIVE = "--live" in sys.argv
if LIVE:
    if not GODADDY:
        raise SystemExit("--live only works together with --godaddy. Nothing was built.")
    PUB["indexable"] = True
# Guard: this repository publishes the official site on its own domain. A custom domain only makes
# sense at the domain root with the matching canonical address, so anything else stops the build.
if PUB.get("custom_domain"):
    if PUB["canonical_origin"] != "https://" + PUB["custom_domain"]:
        raise SystemExit("publishing.canonical_origin must be https:// plus publishing.custom_domain. "
                         "Nothing was built.")
    if PUB["base_path"] != "/":
        raise SystemExit("publishing.base_path must be \"/\" when a custom domain is set. Nothing was built.")
CO = CONFIG["company"]
REG = CONFIG["regulatory"]
PERF = CONFIG["performance"]

# The pages use the "SEBI-registered" wording when the owner has switched on regulatory.registered
# (Ronish, 21 Dec 2026: SEBI has approved the fund) or has typed the number from the certificate.
# Otherwise every page says registration is in progress. The number itself is shown only when typed.
NUMBER_SET = bool(REG["registration_number"].strip())
REGISTERED = NUMBER_SET or bool(REG.get("registered"))
if NUMBER_SET and not REG["registration_number"].strip().upper().startswith("IN/AIF3/"):
    raise SystemExit("regulatory.registration_number must be the Category III AIF number exactly as on "
                     "the SEBI certificate (it starts IN/AIF3/). Nothing was built.")

# The enquiry form on the Contact page either opens the visitor's email app (no sheet address set) or
# sends the enquiry to the company's Google Apps Script address, which writes it into a Google Sheet.
# Those are the only two things the page may ever do, and the policy below allows nothing else.
FORM = CONFIG.get("contact_form", {})
FORM_ENDPOINT = FORM.get("sheet_endpoint", "").strip()
if FORM_ENDPOINT and not re.fullmatch(r"https://script\.google\.com/macros/s/[A-Za-z0-9_-]+/exec", FORM_ENDPOINT):
    raise SystemExit("contact_form.sheet_endpoint must be the Google Apps Script web app address, like "
                     "https://script.google.com/macros/s/XXXX/exec. Nothing was built.")
# Visitor counting is OFF until a Google Analytics 4 measurement ID is put in site.config.json
# (analytics.ga4_measurement_id). The Search Console code only proves to Google that the site is ours.
# When counting is on, the policy below lets in exactly the Google addresses Google Analytics needs.
ANALYTICS = CONFIG.get("analytics", {})
GA_ID = ANALYTICS.get("ga4_measurement_id", "").strip()
GSC_CODE = ANALYTICS.get("search_console_verification", "").strip()
if GA_ID and not re.fullmatch(r"G-[A-Z0-9]{6,14}", GA_ID):
    raise SystemExit("analytics.ga4_measurement_id must look like G-XXXXXXXXXX (Google Analytics > Admin > Data "
                     "streams). Nothing was built.")
if GSC_CODE and not re.fullmatch(r"[A-Za-z0-9_-]{20,100}", GSC_CODE):
    raise SystemExit("analytics.search_console_verification must be only the code from Google's HTML tag "
                     "method (the content=\"...\" part). Nothing was built.")
ANALYTICS_ON = bool(GA_ID) and PUB["indexable"]
_connect = (["https://script.google.com", "https://script.googleusercontent.com"] if FORM_ENDPOINT else []) + (
    ["https://*.google-analytics.com", "https://*.analytics.google.com", "https://*.googletagmanager.com"]
    if ANALYTICS_ON else [])
CSP = (
    "default-src 'none'; "
    + "script-src 'self'" + (" https://www.googletagmanager.com" if ANALYTICS_ON else "") + "; "
    + "style-src 'self'; "
    + "img-src 'self'" + (" https://*.google-analytics.com https://*.googletagmanager.com" if ANALYTICS_ON else "") + "; "
    + "font-src 'self'; "
    + "connect-src " + (" ".join(_connect) if _connect else "'none'") + "; "
    + ("form-action 'none'; " if FORM_ENDPOINT else "form-action mailto:; ")
    + "object-src 'none'; base-uri 'none'; upgrade-insecure-requests"
)

# key, label, path
NAV = [
    ("home", "Home", ""),
    ("offerings", "Our Offerings", "our-offerings/"),
    ("team", "Team", "team/"),
    ("contact", "Contact Us", "contact/"),
]

# key, output path, <title>, description, nav item to highlight
PAGES = [
    ("home", "", "Nuvont Capital | Backing the leaders of tomorrow, today",
     "Nuvont Capital Management Private Limited is a Mumbai-based investment firm built on disciplined, research-led work.",
     "home"),
    ("our-offerings", "our-offerings/", "Our Offerings | Nuvont Capital",
     "Nuvont Capital’s Category III Alternative Investment Fund: approach, structure, and risk management." + ("" if REGISTERED else " Registration with SEBI is in progress."),
     "offerings"),
    ("team", "team/", "Our Team | Nuvont Capital",
     "The people at Nuvont Capital.",
     "team"),
    ("contact", "contact/", "Contact Us | Nuvont Capital",
     "Email and registered office of Nuvont Capital Management Private Limited, Mumbai, and an enquiry form.",
     "contact"),
    ("disclaimer", "disclaimer/", "Disclaimer | Nuvont Capital",
     "Important information about the use of this website.", None),
    ("privacy", "privacy/", "Privacy Policy | Nuvont Capital",
     "How Nuvont Capital handles personal information connected with this website.", None),
    ("terms", "terms/", "Terms and Conditions | Nuvont Capital",
     "The terms that apply to the use of this website.", None),
]

# Pages that carry a thin rule under the header, as on the Figma board.
RULED = {"team", "contact"}

# Only these asset folders and files are published. Anything else added under assets/ later is not copied.
PUBLISH_DIRS = ("brand", "css", "fonts", "img", "js", "team")
PUBLISH_FONTS = ("source-serif-4-latin-opsz-normal.woff2", "jost-latin-wght-normal.woff2",
                 "LICENSE-SourceSerif4.txt", "LICENSE-Jost.txt")
PUBLISH_JS = ("boot.js", "site.js")

# The logo mark (arrow), traced from the supplied logo file. Used large on the
# About Us band.
MARK_POINTS = "263,2 83,116 0,208 102,174 262,3 219,103 236,163 271,117"

# The six fund-fact icons, traced from the Figma frame (circle and artwork together) into
# filled outlines. See fund_icons.json: {name: {w, h, d}} with d an SVG path in w x h units.
FUND_ICONS = json.loads((ROOT / "fund_icons.json").read_text(encoding="utf-8"))


def asset_exists(*parts):
    return ROOT.joinpath("assets", *parts).is_file()


def first_asset(folder, stem, extensions):
    for ext in extensions:
        if asset_exists(folder, f"{stem}.{ext}"):
            return f"assets/{folder}/{stem}.{ext}"
    return None


def logo(prefix, kind="dark"):
    """The wordmark and arrow as supplied: brand green #063631 (header), #82AAA6 (footer) or cream (flash screen)."""
    size = {"black": "logo-black-1200.png", "dark": "logo-dark-1200.png", "light": "logo-light-1200.png",
            "footer": "logo-footer.png", "sage": "logo-sage.png"}[kind]
    width, height = (2000, 209) if kind in ("sage", "footer") else (1200, 125)
    return (f'<img class="logo-img" src="{prefix}assets/brand/{size}" alt="{escape(CO["brand"])}" '
            f'width="{width}" height="{height}">')


def person_card(person, prefix):
    real = first_asset("team", person["slug"], ["jpg", "jpeg", "png", "webp"])
    if real:
        visual = (f'<img class="portrait" src="{prefix}{real}" '
                  f'alt="Portrait of {escape(person["name"])}" loading="lazy" width="842" height="910">')
    else:
        initials = "".join(word[0] for word in person["name"].split())
        visual = (f'<div class="portrait placeholder" aria-hidden="true">'
                  f'<span>{escape(initials)}</span></div>')
    return (
        f'<li class="person">{visual}'
        f'<h3 class="person-name">{escape(person["name"])}</h3>'
        + (f'<p class="person-role"><span>{escape(person["role"])}</span></p>' if person.get("role") else "")
        + (f'<p class="person-bio">{escape(person["bio"])}</p>' if person.get("bio") else "")
        + '</li>'
    )


def team_cards(prefix):
    """Team members in the groups listed in config `team_groups`, in that order."""
    groups = CONFIG["team_groups"]
    known = {g["key"] for g in groups}
    for person in CONFIG["team"]:
        if person.get("group") not in known:
            raise SystemExit(f"team member {person['name']!r} has no valid group (use one of {sorted(known)})")
    out = []
    for group in groups:
        people = [p for p in CONFIG["team"] if p["group"] == group["key"]]
        if not people:
            continue
        title_id = f'team-{group["key"]}'
        shown = group.get("show_heading", True)
        title_class = "team-group-title" + ("" if shown else " visually-hidden")
        out.append(
            f'<section class="team-group" aria-labelledby="{title_id}">'
            f'<h2 id="{title_id}" class="{title_class}">{escape(group["heading"])}</h2>'
            f'<ul class="team">\n' + "\n".join(person_card(p, prefix) for p in people) + '\n</ul></section>'
        )
    return "\n".join(out)


def beacon_lenses():
    def two_lines(title):
        first, _, rest = title.partition(" ")
        return f'<span>{escape(first)}</span> <span>{escape(rest)}</span>' if rest else escape(title)
    def body(p):
        wide = escape(p["text"]).replace(chr(10), " <br class=lb>")
        if not p.get("phone"):
            return wide
        narrow = escape(p["phone"]).replace(chr(10), " <br class=lm>")
        return f'<span class="wide">{wide}</span><span class="narrow">{narrow}</span>'
    return "\n".join(
        f'<li class="lens"><h3>{two_lines(p["title"])}</h3><p>{body(p)}</p></li>'
        for p in CONFIG["beacon"]
    )


def principle_slides(prefix):
    total = len(CONFIG["principles"])
    out = []
    for number, p in enumerate(CONFIG["principles"], start=1):
        out.append(
            f'<li class="slide" role="group" aria-roledescription="slide" '
            f'aria-label="{number} of {total}">'
            f'<div class="slide-text"><p class="step">Step {number:02d}</p>'
            f'<h3>{escape(p["title"])}</h3></div>'
            f'<img class="slide-img" src="{prefix}assets/img/{p["image"]}.jpg" alt="" '
            f'width="705" height="452" loading="lazy"></li>'
        )
    return "\n".join(out)


def principle_dots():
    total = len(CONFIG["principles"])
    return "".join(
        f'<button type="button" class="dot" aria-label="Go to step {n}"></button>'
        for n in range(1, total + 1)
    )


def fund_cards():
    out = []
    for fact in CONFIG["fund_facts"]:
        out.append(
            '<li class="fact"><span class="fact-icon" aria-hidden="true">'
            f'<svg viewBox="0 0 {FUND_ICONS[fact["icon"]]["w"]} {FUND_ICONS[fact["icon"]]["h"]}" width="93" height="93" '
            f'fill="currentColor" fill-rule="evenodd"><path d="{FUND_ICONS[fact["icon"]]["d"]}"/></svg></span>'
            f'<p class="fact-title">{escape(fact["title"])}</p>'
            f'<p class="fact-value">{escape(fact["value"])}</p></li>'
        )
    return "\n".join(out)


def performance_card():
    """The Figma 'Performance' card. A performance claim: see site.config.json."""
    if not PERF["enabled"]:
        return ""
    arrow = ('<svg class="perf-arrow" viewBox="0 0 18 20" width="18" height="20" fill="none" '
             'stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M1.2 18.6L16.6 3M6.4 1.2H16.8V12.6"/></svg>')
    return (f'<aside class="perf" data-claim="performance" aria-label="{escape(PERF["label"])}">'
            f'<p class="perf-label">{escape(PERF["label"])}{arrow}</p>'
            f'<p class="perf-figure"><span>{escape(PERF["figure"])}</span><span>{escape(PERF["metric"])}</span></p>'
            f'<p class="perf-caption">{escape(PERF["caption"])}</p></aside>')


def reg_mark(css_class):
    """The registered-trademark symbol from the Figma logo, shown only while company.registered_mark is true."""
    if not CO.get("registered_mark"):
        return ""
    return f'<span class="{css_class}" aria-hidden="true">{chr(174)}</span>'


def about_mark():
    return (f'<svg class="about-mark" viewBox="0 0 272 208" preserveAspectRatio="none" aria-hidden="true" '
            f'focusable="false"><polygon points="{MARK_POINTS}"/></svg>')


def regulatory_block():
    """SLOT: regulatory details. Empty in site.config.json means nothing is shown."""
    lines = []
    if REG["registration_number"]:
        lines.append(f'{REG["registration_label"] or "SEBI registration number"}: {REG["registration_number"].strip()}')
    lines.extend(REG["disclosure_lines"])
    if not lines:
        return "<!-- Regulatory details slot: filled from site.config.json -->"
    items = " ".join(escape(line) for line in lines)
    return f'<p class="footer-regulatory">{items}</p>'


def fund_intro():
    """Offerings page opening line. The Figma wording (registered) appears once the fund is marked registered."""
    verb = ("manages a SEBI-registered Category III Alternative Investment Fund (AIF)" if REGISTERED
            else "is setting up a Category III Alternative Investment Fund (AIF)")
    return (f"Nuvont Capital, headquartered in Mumbai, {verb} focused on generating long-term capital "
            "appreciation through active, research-driven investing.")


def home_status():
    if REGISTERED:
        return ""
    return '<p class="status-line">Registration of the fund with SEBI is in progress.</p>'


def offerings_status():
    text = "This page is general information and is not an offer."
    if not REGISTERED:
        text = "Registration of the fund with SEBI is in progress. " + text
    return f'<p class="status-line">{text}</p>'


def status_statement():
    """Shown on the Disclaimer page only while the fund is not described as registered."""
    if REGISTERED:
        return ""
    return ("<p>Nothing on this website should be read as a statement that the Company, "
            "or any fund or service, has been registered with or approved by the Securities "
            "and Exchange Board of India or any other authority.</p>")


def header(prefix, active, home_href, page_key):
    links = []
    for key, label, path in NAV:
        href = (prefix + path) or "./"
        current = ' aria-current="page"' if key == active else ""
        css = "nav-link nav-cta" if key == "contact" else "nav-link"
        links.append(f'<li><a class="{css}" href="{href}"{current}>{label}</a></li>')
    ruled = " ruled" if page_key in RULED else ""
    office = "<br>".join(escape(x) for x in CO["office_lines"])
    return f"""<a class="skip-link" href="#main">Skip to content</a>
<header class="site-header{ruled}">
  <div class="wrap header-row">
    <a class="logo" href="{home_href}" aria-label="{escape(CO['brand'])} home">{logo(prefix, 'dark')}{reg_mark('logo-reg')}</a>
    <button type="button" class="menu-button" aria-expanded="false" aria-controls="site-nav">Menu</button>
    <nav id="site-nav" class="site-nav" aria-label="Main">
      <button type="button" class="menu-close">Close</button>
      <ul>{''.join(links)}</ul>
      <div class="menu-extra">
        <p class="menu-heading">Email</p>
        <p><a href="mailto:{CO['email']}">{CO['email']}</a></p>
        <p class="menu-heading">Visit us</p>
        <p><a class="underlined" href="{escape(CO['maps_url'])}" target="_blank" rel="noopener noreferrer">Google map address<span class="visually-hidden"> (opens in a new tab)</span></a></p>
        <address class="visually-hidden">{escape(CO['legal_name'])}, {office}</address>
      </div>
    </nav>
  </div>
</header>"""


def footer(prefix, home_href):
    office = ", ".join(escape(x.rstrip(", ")) for x in CO["office_lines"])
    return f"""<footer class="site-footer">
  <div class="wrap">
    <a class="footer-logo" href="{home_href}" aria-label="{escape(CO['brand'])} home">{logo(prefix, 'footer')}{reg_mark('footer-reg')}</a>
    <div class="footer-legal">
      <p class="footer-title">{escape(REG['disclaimer_heading'])}</p>
      <p>{escape(REG['disclaimer'])}</p>
      <p>{escape(CO['legal_name'])} &middot; CIN {CO['cin']} &middot; Registered office: {office} &middot; <a href="mailto:{CO['email']}">{CO['email']}</a> &middot; <a href="tel:{CO['phone_link']}">{CO['phone_display']}</a> &middot; Queries and grievances: {escape(CO['grievance_name'])}, {escape(CO['grievance_title'])}</p>
      {regulatory_block()}
      <p class="footer-copy">&copy; {PUB['copyright_year']} {escape(CO['brand'])}. All rights reserved. <span aria-hidden="true">|</span> <a href="{prefix}disclaimer/">Disclaimer</a> <span aria-hidden="true">|</span> <a href="{prefix}terms/">Terms and Conditions</a> <span aria-hidden="true">|</span> <a href="{prefix}privacy/">Privacy Policy</a></p>
    </div>
  </div>
</footer>"""


def intro(prefix):
    """Loading counter and flash screen from the Figma board. Shown once per visit."""
    return f"""<div id="intro" class="intro" aria-hidden="true">
  <div class="intro-load"><div class="intro-fill"></div><p class="intro-count"><span id="intro-n">0</span></p></div>
  <div class="intro-flash"><img src="{prefix}assets/brand/logo-light-1200.png" alt="" width="1200" height="125"></div>
</div>"""


def analytics_tag(prefix):
    return f'<script src="{prefix}assets/js/analytics.js" defer></script>\n' if ANALYTICS_ON else ""


def write_analytics_script():
    """The Google Analytics loader. It is a file of its own (the site allows no inline scripts) and only
    counts visits to nuvontcapital.com itself, never a preview, a local copy or a test."""
    if not ANALYTICS_ON:
        return
    write(DIST / "assets" / "js" / "analytics.js", f"""/* Google Analytics 4. Written by build.py from site.config.json (analytics.ga4_measurement_id). */
(function () {{
  "use strict";
  var ID = "{GA_ID}";
  if (!/(^|\\.)nuvontcapital\\.com$/.test(location.hostname)) return;
  window.dataLayer = window.dataLayer || [];
  function gtag() {{ window.dataLayer.push(arguments); }}
  gtag("consent", "default", {{ ad_storage: "denied", ad_user_data: "denied", ad_personalization: "denied", analytics_storage: "granted" }});
  gtag("js", new Date());
  gtag("config", ID, {{ allow_google_signals: false, allow_ad_personalization_signals: false }});
  var s = document.createElement("script");
  s.async = true;
  s.src = "https://www.googletagmanager.com/gtag/js?id=" + ID;
  document.head.appendChild(s);
}})();
""")


def privacy_collect():
    """The Privacy page paragraphs about what the website collects; they change when counting is on."""
    if not ANALYTICS_ON:
        return ("<p>This website has no accounts, analytics tools, advertising trackers, or cookies set by the "
                "Company. Fonts, images, and scripts are served from the website itself.</p>")
    ext = ('target="_blank" rel="noopener noreferrer"')
    hid = '<span class="visually-hidden"> (opens in a new tab)</span>'
    text = ("<p>This website has no accounts or advertising trackers. Fonts and images are served from the "
            "website itself.</p>"
            "<p>We use Google Analytics, a service of Google, to count visits and to see which pages are read. "
            "It sets cookies in your browser and sends Google information such as the pages you view, how you "
            "arrived, your approximate location, and your device and browser type. It does not receive your name "
            "or contact details. We have switched off Google&rsquo;s advertising features for this website. You "
            f'can stop Google Analytics collecting data about your visits by installing the <a href="https://tools.google.com/dlpage/gaoptout" {ext}>Google Analytics opt-out browser add-on{hid}</a>, '
            f'and you can read <a href="https://policies.google.com/technologies/partner-sites" {ext}>how Google uses information from sites that use its services{hid}</a>.</p>')
    if GSC_CODE:
        text += ("<p>We also use Google Search Console, which tells us how this website appears in Google Search. "
                 "It collects nothing from visitors to this website.</p>")
    return text


def document(*, title, description, canonical, prefix, active, body, page_class, page_key, indexable):
    home_href = prefix or "./"
    robots = "index, follow" if indexable else "noindex, nofollow"
    origin = PUB["canonical_origin"]
    gsc_tag = (f'<meta name="google-site-verification" content="{GSC_CODE}">\n'
               if GSC_CODE and page_key == "home" else "")
    canonical_tags = ""
    if canonical is not None:
        url = f"{origin}/{canonical}"
        canonical_tags = f"""<link rel="canonical" href="{url}">
<meta property="og:url" content="{url}">"""
    return f"""<!DOCTYPE html>
<html lang="en-IN">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="referrer" content="strict-origin-when-cross-origin">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="{escape(description)}">
<meta name="robots" content="{robots}">
{gsc_tag}{canonical_tags}
<meta property="og:type" content="website">
<meta property="og:locale" content="en_IN">
<meta property="og:site_name" content="{escape(CO['brand'])}">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(description)}">
<meta property="og:image" content="{origin}/assets/brand/og-image.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#063631">
<link rel="icon" href="{prefix}assets/brand/favicon-beige.svg" type="image/svg+xml">
<link rel="icon" href="{prefix}assets/brand/favicon-beige-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="{prefix}assets/brand/apple-touch-icon-beige.png">
<link rel="preload" href="{prefix}assets/fonts/source-serif-4-latin-opsz-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{prefix}assets/fonts/jost-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{prefix}assets/css/styles.css">
<script src="{prefix}assets/js/boot.js"></script>
<script src="{prefix}assets/js/site.js" defer></script>
{analytics_tag(prefix)}</head>
<body class="{page_class}">
{intro(prefix)}
{header(prefix, active, home_href, page_key)}
<main id="main" tabindex="-1">
{body}
</main>
{footer(prefix, home_href)}
</body>
</html>
"""


def form_parts(prefix):
    """Contact form pieces for the two modes: sheet (enquiry saved to Google Sheet) or email (mailto)."""
    email = CO["email"]
    if not FORM_ENDPOINT:
        return {
            "form_attrs": f'action="mailto:{email}" method="post" enctype="text/plain"',
            "submit_attrs": "",
            "honeypot": "",
            "thanks_block": "",
            "form_error": "",
            "form_note": ("Submit opens a pre-filled email in your email app. Please do not send PAN, Aadhaar, bank "
                          "details, passwords, or other sensitive information. This website does not accept "
                          "applications, subscriptions, or payments."),
            "privacy_form": ("The enquiry form on the Contact page sends nothing to the website and stores nothing: "
                             "pressing Submit only opens a pre-filled email in your own email app, which you can "
                             "review before sending. The website also remembers, only in your browser tab until you "
                             "close it, that you have already seen the short loading counter."),
        }
    return {
        "form_attrs": f'data-endpoint="{escape(FORM_ENDPOINT)}" method="post"',
        "submit_attrs": "disabled",
        "honeypot": ('<div class="visually-hidden" aria-hidden="true"><label for="f-extra">Leave this field empty</label>'
                     '<input id="f-extra" name="hp_extra" type="text" tabindex="-1" autocomplete="off"></div>'),
        "thanks_block": ('<div class="enquiry-thanks" data-thanks hidden tabindex="-1" role="status">'
                         '<h2 class="thanks-title">Thank you for submitting your enquiry.</h2>'
                         '<p class="thanks-text">Our team will connect with you shortly.</p></div>'),
        "form_error": (f'<p class="form-error" data-error hidden role="alert">Sorry, your enquiry could not be sent. '
                       f'Please try again in a moment, or write to us at <a href="mailto:{email}">{email}</a>.</p>'
                       f'<noscript><p class="form-error">Sending an enquiry needs JavaScript. '
                       f'Please write to us at <a href="mailto:{email}">{email}</a> instead.</p></noscript>'),
        "form_note": (f'By pressing Submit you agree that we may contact you about your enquiry. Your details are recorded '
                      f'for our team so we can reply; see our <a class="underlined" href="{prefix}privacy/">Privacy Policy</a>. '
                      "Please do not send PAN, Aadhaar, bank details, passwords, or other sensitive information. "
                      "This website does not accept applications, subscriptions, or payments."),
        "privacy_form": ("When you send an enquiry through the form on the Contact page, the name, number, investor "
                         "type, and message you type are sent from your browser to Google Apps Script and recorded in a "
                         "Google Sheet that the Company controls, on servers operated by Google that may be outside India. "
                         "We use them only to reply to you and to keep a record of your enquiry. The form sets no "
                         "cookies. The website also remembers, only in your browser tab until you close it, that you "
                         "have already seen the short loading counter."),
    }


def fill(template, prefix):
    values = {
        **form_parts(prefix),
        "prefix": prefix,
        "email": CO["email"],
        "legal_name": escape(CO["legal_name"]),
        "brand": escape(CO["brand"]),
        "cin": CO["cin"],
        "office": "<br>".join(escape(x) for x in CO["office_lines"]),
        "office_inline": " ".join(escape(x) for x in CO["office_lines"]),
        "maps_url": escape(CO["maps_url"]),
        "phone_display": CO["phone_display"],
        "phone_link": CO["phone_link"],
        "grievance_name": escape(CO["grievance_name"]),
        "grievance_title": escape(CO["grievance_title"]),
        "last_updated": PUB["last_updated"],
        "privacy_updated": PUB.get("privacy_last_updated", PUB["last_updated"]),
        "privacy_collect": privacy_collect(),
        "team_cards": team_cards(prefix),
        "beacon_lenses": beacon_lenses(),
        "principle_slides": principle_slides(prefix),
        "principle_dots": principle_dots(),
        "fund_cards": fund_cards(),
        "performance_card": performance_card(),
        "about_mark": about_mark(),
        "status_statement": status_statement(),
        "fund_intro": fund_intro(),
        "home_status": home_status(),
        "offerings_status": offerings_status(),
    }

    def swap(match):
        key = match.group(1)
        if key not in values:
            raise KeyError(f"Unknown placeholder: {key}")
        return values[key]

    return re.sub(r"\{\{\s*([a-z0-9_]+)\s*\}\}", swap, template)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def copy_assets():
    """Copy only the folders and files the site uses."""
    for folder in PUBLISH_DIRS:
        source = ROOT / "assets" / folder
        if not source.is_dir():
            continue
        for path in sorted(source.rglob("*")):
            if not path.is_file() or path.name in (".gitkeep", ".DS_Store"):
                continue
            relative = path.relative_to(ROOT / "assets")
            if folder == "fonts" and path.name not in PUBLISH_FONTS:
                continue
            if folder == "js" and path.name not in PUBLISH_JS:
                continue
            target = DIST / "assets" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def build():
    if PUB["indexable"] and PERF["enabled"] and not PERF["approved"]:
        raise SystemExit(
            "Refusing to build an indexable site that shows the Performance card without "
            "compliance approval. Set performance.approved to true after review, or "
            "performance.enabled to false.")
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    copy_assets()
    write_analytics_script()

    for key, path, title, description, active in PAGES:
        prefix = "../" * path.count("/")
        template = (ROOT / "pages" / f"{key}.html").read_text(encoding="utf-8")
        write(DIST / path / "index.html", document(
            title=title, description=description, canonical=path, prefix=prefix,
            active=active, body=fill(template, prefix), page_class=f"page-{key}",
            page_key=key, indexable=PUB["indexable"]))

    # The 404 page can be served from any depth, so it needs absolute paths.
    base = PUB["base_path"]
    template = (ROOT / "pages" / "404.html").read_text(encoding="utf-8")
    write(DIST / "404.html", document(
        title="Page not found | Nuvont Capital",
        description="The page you asked for could not be found.",
        canonical=None, prefix=base, active=None, body=fill(template, base),
        page_class="page-404", page_key="404", indexable=False))

    origin = PUB["canonical_origin"]
    urls = "\n".join(f"  <url><loc>{origin}/{p[1]}</loc></url>" for p in PAGES)
    write(DIST / "sitemap.xml",
          '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          f"{urls}\n</urlset>\n")
    write(DIST / "robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {origin}/sitemap.xml\n")
    if PUB.get("custom_domain") and not GODADDY:
        # GitHub Pages reads the custom domain from this file when the site is published from a branch;
        # with the Actions workflow it is set in Settings > Pages, and this file keeps both in step.
        write(DIST / "CNAME", PUB["custom_domain"] + "\n")
    if GODADDY:
        rules = (ROOT / "deploy" / "godaddy.htaccess").read_text(encoding="utf-8")
        write(DIST / ".htaccess", rules.replace("{{csp}}", CSP))
        with zipfile.ZipFile(UPLOAD_ZIP, "w", zipfile.ZIP_DEFLATED) as bundle:
            for item in sorted(DIST.rglob("*")):
                if item.is_file():
                    bundle.write(item, item.relative_to(DIST).as_posix())
        print(f"Wrote the upload zip {UPLOAD_ZIP.name}")
    print(f"Built {len(PAGES) + 1} pages into {DIST}")


if __name__ == "__main__":
    build()
