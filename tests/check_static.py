#!/usr/bin/env python3
"""Compliance, security, link and SEO checks. Run after build.py."""

import hashlib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "site.config.json").read_text(encoding="utf-8"))
CO = CONFIG["company"]
sys.path.insert(0, str(ROOT))
from build import (ANALYTICS_ON, CSP, DIST, FORM_ENDPOINT, GA_ID, GODADDY, GSC_CODE, PAGES, PUB,  # noqa: E402
                   REGISTERED)

errors = []
checked = {"pages": 0, "links": 0, "files": 0}


def fail(where, message):
    errors.append(f"{where}: {message}")


# Words that must not appear in any file of the repository. They are stored as
# fingerprints so that the words themselves are never published.
WORDS = {
    "f697aaeaa602b1ff3da09052af6f7e5193d1d9772d1c7cead9ee166256ec5125",
    "0eb15ad185af2b351ef4be172745e9dcdfca32f2b0b4e96ffc45af98e813b74d",
    "e211acac0ec0f4ef0da54e19271634bfe1669ea424404a200f6697679281695f",
    "dd6d876548037ec722252b45795206575e7040eba1ca076cf1732a4a903cadba",
    "dbfe937585b4147cb6f305277685021c22cafe00bdc241fd870c500d3e87cb2b",
    "f9b89ad44ffd52b6b45b9e8f2b4411b359dbd1f3da3f0d4b79c165ef77b5667a",
    "47032622e20b741b293bd1fe1430229d032868cd769075f0a62ac9e985242fd9",
    "870e586efea39af229438e2fa46bbc6d4a40cb1c4d78884de06e7fb54847bbc1",
    "99401a294931bb4fb58bc21f4079b18bdf37a1894e311ec1069be547d861adb9",
}
# Two-word phrases that must not appear (also stored as fingerprints).
PHRASES = {
    "0f7d15bee5c1d18b9d7c7137f7c8a84fb66c163d4a52b8f6b7fb772395361e21",
}
FRAGMENTS = {
    8: "d9c7b8f0df2e535cb793efe5bf2a74b75c6db402e67547db64dba6308a6dbca1",
    5: "015432f11e7b42cb6b23393999de938660b0353264d73294687ef80c8e4c3955",
}

REGISTERED_MARK = chr(174)
# Patterns checked in every repository file.
REPO_PATTERNS = {
    "registered-trademark symbol": re.compile(REGISTERED_MARK + "|&" + "reg;|&" + "#174;", re.I),
}
# The claim of SEBI registration and a registration number are checked in the built pages
# (see check_registration_claims): allowed only once a number from the certificate is set.
CLAIM_PATTERN = re.compile("sebi" + r"[\s\-]{0,3}" + "registered|registered" + r"\s+with\s+sebi", re.I)
NUMBER_PATTERN = re.compile(r"IN/AIF\d", re.I)
# The standard disclaimer says the site does NOT invite anyone to deal. Only this exact
# negating phrase is exempt from the dealing-wording and blocked-word scans.
DISCLAIMER_EXEMPT = "recommendation to buy or sell any securities or financial instruments"
# Patterns checked in the visible text of the published pages.
PAGE_PATTERNS = {
    "dealing or advice wording": r"\b(buy|buys|buying|sell|sells|selling|target price|price target|multibagger|outperform\w*|we advise|you should invest)\b",
    "assured or risk-free return wording": r"\b(assured returns?|risk[- ]free|sure[- ]shot)\b",
    "performance or size figures": r"\b(cagr|aum|irr|alpha)\b|\d+(\.\d+)?\s?%",
    "fund offering terms": r"\b(minimum (capital|investment|contribution)|open[- ]ended|close[- ]ended|ticket size|hurdle rate|management fee|performance fee)\b",
    "money amounts": "(" + chr(0x20B9) + r"|\bINR\b|\bRs\.?\s?\d|\b(lakhs?|crores?)\b)",
}


# The Our Offerings page carries the fund's own terms, which the owner asked to publish.
# The claim of SEBI registration and any registration number stay blocked everywhere.
OFFERINGS_ALLOWED = {"fund offering terms", "money amounts"}


def repo_files():
    skip = {".git", "dist", ".tmp", "__pycache__", "node_modules"}
    for path in ROOT.rglob("*"):
        if path.is_file() and not skip.intersection(path.relative_to(ROOT).parts):
            yield path


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def check_blocked_wording():
    text_types = {".py", ".html", ".css", ".js", ".json", ".md", ".txt", ".yml", ".svg", ".xml", ""}
    for path in list(repo_files()) + [p for p in DIST.rglob("*") if p.is_file()]:
        name = str(path.relative_to(ROOT))
        content = ""
        if path.suffix.lower() in text_types:
            content = path.read_text(encoding="utf-8", errors="ignore")
            checked["files"] += 1
        content = content.replace(DISCLAIMER_EXEMPT, "")
        tokens = re.findall(r"[a-z]+", (name + "\n" + content).lower())
        if any(digest(a + " " + b) in PHRASES for a, b in zip(tokens, tokens[1:])):
            fail(name, "contains a blocked phrase")
        for token in tokens:
            if digest(token) in WORDS:
                fail(name, "contains a blocked word")
                break
            if any(digest(token[i:i + size]) == mark
                   for size, mark in FRAGMENTS.items()
                   for i in range(len(token) - size + 1)):
                fail(name, "contains a blocked name")
                break
        for label, pattern in REPO_PATTERNS.items():
            if (label == "registered-trademark symbol" and CO.get("registered_mark")
                    and str(path).startswith(str(DIST))):
                continue
            if pattern.search(content):
                fail(name, f"contains {label}")


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags, self.text, self.headings, self.ids = [], [], [], set()
        self.claim_text = []
        self._skip = 0
        self._script_open = None
        self._claim_depth = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if re.fullmatch(r"h[1-6]", tag):
            self.headings.append(int(tag[1]))
        if tag in ("script", "style"):
            self._skip += 1
            self._script_open = (tag, attrs)
        if self._claim_depth:
            self._claim_depth += 1
        elif attrs.get("data-claim") == "performance":
            self._claim_depth = 1

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skip -= 1
            self._script_open = None
        if self._claim_depth:
            self._claim_depth -= 1

    def handle_data(self, data):
        if self._skip:
            if data.strip():
                self.tags.append(("inline-code", {}))
        elif self._claim_depth:
            self.claim_text.append(data)
        else:
            self.text.append(data)


def parse(path):
    page = Page()
    page.feed(path.read_text(encoding="utf-8"))
    return page


def resolve(page_path, url):
    """Return the file inside dist/ that a local URL points to."""
    path = urlsplit(url).path
    base = PUB["base_path"]
    if path.startswith("/"):
        if not path.startswith(base):
            return None
        target = DIST / path[len(base):]
    elif path == "":
        return page_path
    else:
        target = page_path.parent / path
    target = target.resolve()
    if target.is_dir():
        target = target / "index.html"
    if DIST.resolve() not in target.parents:
        return None
    return target


def check_page(path):
    name = "dist/" + str(path.relative_to(DIST))
    raw = path.read_text(encoding="utf-8")
    page = parse(path)
    checked["pages"] += 1
    tags = page.tags
    metas = [a for t, a in tags if t == "meta"]

    if not raw.startswith("<!DOCTYPE html>"):
        fail(name, "missing doctype")
    if not any(t == "html" and a.get("lang") for t, a in tags):
        fail(name, "missing page language")
    policy = [a.get("content") for a in metas if a.get("http-equiv") == "Content-Security-Policy"]
    if policy != [CSP]:
        fail(name, "Content Security Policy missing or changed")
    if any(t == "inline-code" for t, _ in tags) or any(t == "style" for t, _ in tags):
        fail(name, "inline script or style")
    for tag, attrs in tags:
        if "style" in attrs or any(k.startswith("on") for k in attrs):
            fail(name, f"inline style or event handler on <{tag}>")
        if tag == "script" and not attrs.get("src"):
            fail(name, "script without a source file")
        if tag in ("iframe", "object", "embed"):
            fail(name, f"unexpected <{tag}> element")
        if tag in ("form", "input", "textarea") and path.parent.name != "contact":
            fail(name, f"unexpected <{tag}> element")
        if tag == "form":
            if FORM_ENDPOINT:
                if not (attrs.get("data-endpoint") == FORM_ENDPOINT and "action" not in attrs
                        and attrs.get("method") == "post"):
                    fail(name, "the enquiry form must send only to the configured Google Apps Script address")
            elif not (attrs.get("action", "").startswith("mailto:" + CO["email"]) and attrs.get("method") == "post"):
                fail(name, "the enquiry form must only open an email to the official address")
        if tag == "input" and attrs.get("type") not in ("text", "tel", "email"):
            fail(name, "unexpected input type")
        if tag == "img" and "alt" not in attrs:
            fail(name, "image without alt text")

    for tag, attrs in tags:
        for key in ("href", "src"):
            url = attrs.get(key)
            if url is None:
                continue
            checked["links"] += 1
            scheme = urlsplit(url).scheme
            is_meta_link = tag == "link" and attrs.get("rel") == "canonical"
            if scheme in ("mailto", "tel"):
                continue
            if scheme or url.startswith("//"):
                if scheme != "https":
                    fail(name, f"link is not https: {url}")
                if is_meta_link:
                    continue
                if tag != "a":
                    fail(name, f"loads an outside resource: {url}")
                elif not {"noopener", "noreferrer"} <= set(attrs.get("rel", "").split()):
                    fail(name, f"outside link without noopener noreferrer: {url}")
                continue
            if url.startswith("#"):
                if url[1:] not in page.ids:
                    fail(name, f"broken anchor: {url}")
                continue
            target = resolve(path, url)
            if target is None or not target.is_file():
                fail(name, f"broken link: {url}")

    if page.headings.count(1) != 1:
        fail(name, "page needs exactly one main heading")
    previous = 0
    for level in page.headings:
        if level > previous + 1:
            fail(name, f"heading level jumps from {previous} to {level}")
        previous = level

    if path.name != "404.html":
        relative = str(path.parent.relative_to(DIST))
        expected = PUB["canonical_origin"] + "/" + ("" if relative == "." else relative + "/")
        canonical = [a.get("href") for t, a in tags if t == "link" and a.get("rel") == "canonical"]
        if canonical != [expected]:
            fail(name, f"canonical should be {expected}")
        for prop in ("og:title", "og:description", "og:image", "og:url"):
            if not any(a.get("property") == prop and a.get("content") for a in metas):
                fail(name, f"missing {prop}")
        if not any(a.get("name") == "description" and a.get("content") for a in metas):
            fail(name, "missing description")
        robots = [a.get("content") for a in metas if a.get("name") == "robots"]
        wanted = "index, follow" if PUB["indexable"] else "noindex, nofollow"
        if robots != [wanted]:
            fail(name, f"robots tag should be '{wanted}'")

    visible = " ".join(page.text) + " " + " ".join(
        a.get(k, "") for _, a in tags for k in ("alt", "aria-label", "content") if k in a
        and not a.get("http-equiv") and a.get("name") != "viewport")
    scanned = visible.replace(DISCLAIMER_EXEMPT, "")
    for label, pattern in PAGE_PATTERNS.items():
        if path.parent.name == "our-offerings" and label in OFFERINGS_ALLOWED:
            continue
        found = re.search(pattern, scanned, re.I)
        if found:
            fail(name, f"{label}: '{found.group(0)}'")

    # Registration claims: only when the owner has marked the fund registered (regulatory.registered)
    # or typed the certificate number; a typed number must then appear in the footer.
    if not REGISTERED:
        if CLAIM_PATTERN.search(visible):
            fail(name, "claims SEBI registration but regulatory.registered is off and no number is set")
        if NUMBER_PATTERN.search(raw):
            fail(name, "shows a registration number but none is set in site.config.json")
    else:
        number = CONFIG["regulatory"]["registration_number"].strip()
        if number and number not in visible:
            fail(name, "registered wording is on but the registration number is missing from the footer")
        if not number and NUMBER_PATTERN.search(raw):
            fail(name, "shows a registration number but none is set in site.config.json")
        if re.search(r"registration of the fund with sebi is in progress", visible, re.I):
            fail(name, "still says registration is in progress although the fund is marked registered")

    claims = " ".join(page.claim_text).strip()
    if claims:
        if path != DIST / "index.html":
            fail(name, "performance figures may only appear on the Home page card")
        if PUB["indexable"] and not CONFIG["performance"].get("approved"):
            fail(name, "performance card is live without compliance approval")
        if not CONFIG["performance"].get("enabled"):
            fail(name, "performance card is shown although it is switched off")

    emails = set(re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]*\w", raw))
    if emails - {CO["email"]}:
        fail(name, "shows an email address other than the official one")
    phones = {re.sub(r"\D", "", p) for p in re.findall(r"\+91[\d\s-]{8,14}\d", raw)}
    if phones - {re.sub(r"\D", "", CO["phone_link"])}:
        fail(name, "shows a telephone number other than the approved one")


def check_scripts_and_styles():
    banned = ["innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(",
              "new Function", "XMLHttpRequest", "sendBeacon", "localStorage",
              "document.cookie", "WebSocket", "EventSource", "importScripts"]
    for path in DIST.rglob("*.js"):
        text = path.read_text(encoding="utf-8")
        for word in banned:
            if word in text:
                fail(path.name, f"uses {word}")
        # The one allowed network call is the enquiry form: one fetch, in site.js only, to the address the
        # form itself carries, with no way to read the answer (no-cors) and no cookies or sign-in sent.
        calls = text.count("fetch(")
        if calls and not (path.name == "site.js" and calls == 1 and 'getAttribute("data-endpoint")' in text
                          and 'mode: "no-cors"' in text and "credentials" not in text):
            fail(path.name, "network calls other than the enquiry form are not allowed")
    for path in DIST.rglob("*.css"):
        text = path.read_text(encoding="utf-8")
        if "@import" in text:
            fail(path.name, "uses @import")
        for url in re.findall(r"url\(\s*[\"']?([^\"')]+)", text):
            checked["links"] += 1
            if urlsplit(url).scheme or url.startswith("//") or not (path.parent / url).resolve().is_file():
                fail(path.name, f"bad stylesheet url: {url}")
        # The Figma phone board sets three things below 12px: the footer legal lines (10px), the
        # Offerings lens captions (11px) and the contact form placeholders (11px). Only those rules are allowed.
        checked_text = re.sub(r"[^{}]*(?:\.footer-legal|\.lens|::placeholder)[^{}]*\{[^}]*\}", "", text)
        sizes = [float(x) for x in re.findall(r"font-size:\s*(\d+(?:\.\d+)?)px", checked_text)]
        if sizes and min(sizes) < 12:
            fail(path.name, "has a font size below 12px")
    for path in DIST.rglob("*.svg"):
        text = path.read_text(encoding="utf-8")
        if re.search(r"<script|\son\w+=|<foreignObject|href=[\"']https?:", text, re.I):
            fail(path.name, "image file contains active content")


def check_required_content():
    home = " ".join(parse(DIST / "index.html").text)
    home = re.sub(r"\s+", " ", home)
    required = [CO["legal_name"], CO["cin"], "1204U, Remi Commercio", "400053", CO["email"],
                CO["phone_display"], CO["grievance_name"], CO["grievance_title"]]
    for item in required:
        if re.sub(r"\s+", " ", item) not in home:
            fail("dist/index.html", f"statutory footer is missing '{item}'")
    team = re.sub(r"\s+", " ", " ".join(parse(DIST / "team" / "index.html").text))
    if len(CONFIG["team"]) != 11:
        fail("site.config.json", "team should have 11 people")
    group_keys = {g["key"] for g in CONFIG["team_groups"]}
    for person in CONFIG["team"]:
        if person.get("group") not in group_keys:
            fail("site.config.json", f"{person['name']} has no valid team group")
    for group in CONFIG["team_groups"]:
        if group.get("show_heading", True) and group["heading"] not in team:
            fail("dist/team/index.html", f"missing team group heading {group['heading']}")
    for person in CONFIG["team"]:
        if person["name"] not in team or (person.get("role") and person["role"] not in team):
            fail("dist/team/index.html", f"missing {person['name']}")
    if len(CONFIG["principles"]) != 5:
        fail("site.config.json", "there should be 5 principles")

    sitemap = (DIST / "sitemap.xml").read_text(encoding="utf-8")
    for page in PAGES:
        if f"<loc>{PUB['canonical_origin']}/{page[1]}</loc>" not in sitemap:
            fail("sitemap.xml", f"missing /{page[1]}")
    robots = (DIST / "robots.txt").read_text(encoding="utf-8")
    if f"Sitemap: {PUB['canonical_origin']}/sitemap.xml" not in robots:
        fail("robots.txt", "missing sitemap line")
    check_production()
    check_repository_guardrails()
    check_privacy_matches_form()


def check_repository_guardrails():
    """Safety rules for the repository itself: nothing here may be loosened by accident."""
    import json as _json
    flows = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
    if not flows:
        fail(".github/workflows", "no workflows found")
    for flow in flows:
        text = flow.read_text(encoding="utf-8")
        name = flow.relative_to(ROOT).as_posix()
        for match in re.finditer(r"^\s*-?\s*uses:\s*(\S+)", text, re.M):
            ref = match.group(1)
            if not re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", ref):
                fail(name, f"action '{ref}' is not pinned to a full commit")
        if not re.search(r"^permissions:\s*\n\s+contents:\s*read\s*$", text, re.M):
            fail(name, "top-level permissions must be exactly 'contents: read'")
        if "pull_request_target" in text:
            fail(name, "pull_request_target is not allowed (it runs with write access on outside code)")
        if re.search(r"\bsecrets\.|\bGITHUB_TOKEN\b", text):
            fail(name, "this repository needs no secrets; none may be used")
        if re.search(r"^\s+(contents|actions|packages|pull-requests|issues|checks):\s*write", text, re.M):
            fail(name, "no write permission other than Pages deployment is allowed")
    for needed in (".github/dependabot.yml", ".github/CODEOWNERS", ".github/pull_request_template.md",
                   ".github/rulesets/main-protection.json", "SECURITY.md", "docs/HOSTING.md",
                   "docs/GITHUB-SETTINGS.md", "docs/CONTACT-FORM-SETUP.md", "docs/google-sheet-enquiries.gs",
                   "deploy/godaddy.htaccess", "deploy/GODADDY-HOSTING.md"):
        if not (ROOT / needed).is_file():
            fail(needed, "required safety or fallback file is missing")
    rules = ROOT / ".github" / "rulesets" / "main-protection.json"
    if rules.is_file():
        data = _json.loads(rules.read_text(encoding="utf-8"))
        kinds = {r["type"] for r in data.get("rules", [])}
        for kind in ("deletion", "non_fast_forward", "pull_request", "required_status_checks"):
            if kind not in kinds:
                fail(".github/rulesets/main-protection.json", f"rule '{kind}' is missing")
        if data.get("bypass_actors"):
            fail(".github/rulesets/main-protection.json", "no one may bypass the rules")
    # Secret-looking text anywhere in the repository files
    secret = re.compile(r"(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|sk-[A-Za-z0-9]{32,})")
    for path in ROOT.rglob("*"):
        if (not path.is_file() or ".git" in path.parts or path.suffix in {".png", ".jpg", ".jpeg", ".webp", ".woff2", ".woff", ".ico", ".zip", ".gif"}
                or any(p in path.parts for p in ("dist", "dist-godaddy", "__pycache__"))):
            continue
        try:
            if secret.search(path.read_text(encoding="utf-8")):
                fail(path.relative_to(ROOT).as_posix(), "looks like it contains a secret key or token")
        except UnicodeDecodeError:
            pass


def check_privacy_matches_form():
    """What the Privacy Policy says about the enquiry form must be true of the form that is built."""
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", (DIST / "privacy" / "index.html").read_text(encoding="utf-8")))
    says_sends_nothing = "sends nothing to the website and stores nothing" in text
    says_google = "recorded in a Google Sheet that the Company controls" in text
    if FORM_ENDPOINT and (says_sends_nothing or not says_google):
        fail("privacy/index.html", "the form sends enquiries to a Google Sheet, so the Privacy Policy must say so")
    if not FORM_ENDPOINT and (says_google or not says_sends_nothing):
        fail("privacy/index.html", "the form sends nothing, so the Privacy Policy must not say it is recorded")
    note = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", (DIST / "contact" / "index.html").read_text(encoding="utf-8")))
    if FORM_ENDPOINT and "Submit opens a pre-filled email" in note:
        fail("contact/index.html", "the note under the form still talks about opening an email")
    if FORM_ENDPOINT and "Thank you for submitting your enquiry" not in note:
        fail("contact/index.html", "the thank-you message is missing")


def check_production():
    """The official site: right domain, indexable, nothing that points at the preview host."""
    domain = PUB.get("custom_domain", "")
    stray = [p for p in ROOT.rglob("CNAME")
             if ".git" not in p.parts and not any(d in p.parents for d in (ROOT / "dist", ROOT / "dist-godaddy"))]
    if stray:
        fail("repository", "a CNAME file is committed; build.py creates it from publishing.custom_domain")
    cname = DIST / "CNAME"
    if domain and not GODADDY:
        if not cname.is_file() or cname.read_text(encoding="utf-8").strip() != domain:
            fail("dist/CNAME", f"must contain exactly {domain}")
    elif cname.exists():
        fail("dist/CNAME", "this build must not carry a CNAME file")
    if not domain:
        return
    if PUB["canonical_origin"] != "https://" + domain:
        fail("site.config.json", "canonical_origin does not match custom_domain")
    if not PUB["indexable"]:
        fail("site.config.json", "the official site must be indexable")
    if PUB["base_path"] != "/":
        fail("site.config.json", "base_path must be / on the official site")
    for path in list(DIST.rglob("*.html")) + [DIST / "sitemap.xml", DIST / "robots.txt"]:
        text = path.read_text(encoding="utf-8")
        if "github.io" in text or "nuvont-capital-web" in text:
            fail(str(path.relative_to(ROOT)), "points at the preview host instead of the official domain")


def check_visitor_counting():
    """Counting visits must match what the Privacy page tells visitors, and must be off or on everywhere."""
    privacy = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", (DIST / "privacy" / "index.html").read_text(encoding="utf-8")))
    loader = DIST / "assets" / "js" / "analytics.js"
    tagged = [p.relative_to(DIST).as_posix() for p in DIST.rglob("*.html") if "analytics.js" in p.read_text(encoding="utf-8")]
    verified = [p.relative_to(DIST).as_posix() for p in DIST.rglob("*.html")
                if 'name="google-site-verification"' in p.read_text(encoding="utf-8")]
    pages = {p.relative_to(DIST).as_posix() for p in DIST.rglob("*.html")}
    if ANALYTICS_ON:
        if "Google Analytics" not in privacy or "no accounts, analytics tools" in privacy:
            fail("privacy", "visitor counting is on but the Privacy page does not say so")
        if not loader.exists() or GA_ID not in loader.read_text(encoding="utf-8"):
            fail("analytics.js", "missing or does not carry the measurement ID")
        if set(tagged) != pages:
            fail("site", f"every page must load analytics.js: missing on {sorted(pages - set(tagged))}")
    else:
        if loader.exists() or tagged:
            fail("site", "visitor counting is off but analytics.js is still present or loaded")
        if "no accounts, analytics tools" not in privacy:
            fail("privacy", "visitor counting is off but the Privacy page does not say there are no analytics tools")
    if GSC_CODE:
        if verified != ["index.html"]:
            fail("site", f"the Search Console tag must be on the home page only, found on {verified}")
    elif verified:
        fail("site", "a Search Console tag is present but no code is set")


def main():
    if not DIST.is_dir():
        sys.exit("Run build.py first.")
    check_blocked_wording()
    for path in sorted(DIST.rglob("*.html")):
        check_page(path)
    check_scripts_and_styles()
    check_required_content()
    check_visitor_counting()
    if errors:
        print(f"FAILED: {len(errors)} problem(s)")
        for line in errors:
            print("  -", line)
        sys.exit(1)
    print(f"PASSED: {checked['pages']} pages, {checked['links']} links, "
          f"{checked['files']} files scanned for blocked wording")


if __name__ == "__main__":
    main()
