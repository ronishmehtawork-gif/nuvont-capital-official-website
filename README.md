# Nuvont Capital website

Official public website of Nuvont Capital Management Private Limited, served at
https://nuvontcapital.com from GitHub Pages. A GoDaddy hosting build is kept ready as a fallback
(see `docs/HOSTING.md`). Static HTML, CSS and a little JavaScript.
No server, database or third-party fonts. Visitor counting (Google Analytics 4, plus an optional
Search Console tag) is off unless it is switched on in `site.config.json`; see `docs/ANALYTICS.md`. The design follows the Figma board "Nuvont Capital Management - Review"
(desktop 1512 and phone 393 frames). Fonts: Source Serif 4 (headings) and Jost
(text), both self-hosted. The Contact page enquiry form either opens a pre-filled
email (no sheet address set) or, once `contact_form.sheet_endpoint` is set, saves each
enquiry as a row in the company's Google Sheet and shows a thank-you message. The site
itself stores nothing. Setup: `docs/CONTACT-FORM-SETUP.md`.

## Where things are

| Path | What it holds |
|---|---|
| `site.config.json` | Company details, team, principles, sectors, publishing switches |
| `pages/` | The words on each page |
| `assets/` | Styles, scripts, fonts, brand files, team photos (see `ASSETS.md`) |
| `build.py` | Puts the pages together into `dist/` (`--godaddy` makes `dist-godaddy/` and an upload zip) |
| `deploy/` | GoDaddy hosting settings (`godaddy.htaccess`) and the step-by-step guide |
| `tests/` | Checks that must pass before anything is published |
| `.github/workflows/deploy.yml` | Builds, checks and publishes on every change to `main` |
| `.github/workflows/godaddy-zip.yml` | Run by hand: builds the GoDaddy upload zip as the fallback |
| `.github/rulesets/`, `CODEOWNERS`, `dependabot.yml` | Branch protection (import in Settings), ownership and weekly updates |
| `docs/HOSTING.md` | DNS records, go-live order, and how to pivot back to GoDaddy |
| `docs/GITHUB-SETTINGS.md` | The settings only the account owner can switch on |
| `SECURITY.md` | How the site is protected and how to report a problem |

## Run it on a computer

    python3 build.py
    python3 tests/check_static.py
    pip install -r requirements-test.txt && playwright install chromium
    python3 tests/check_visual.py
    python3 tests/check_contact_sheet.py

For GoDaddy hosting, add `--godaddy` to the build, and set `NUVONT_TARGET=godaddy`
before the two checks so they test that folder. See `deploy/GODADDY-HOSTING.md`.

## The design

Colours, type sizes, spacing and the 8-column grid come from the Figma board
(see the comments at the top of `assets/css/styles.css`). Large headings scale
smoothly between the phone and desktop sizes. At 820 pixels wide and below the
phone layout is used, with the right-hand menu panel. A short loading counter
shows once per visit, and never for visitors who ask for reduced motion.

## The Performance card

The Home page card from the Figma board ("66% CAGR") is a performance claim.
`performance` in `site.config.json` controls it: `enabled` shows or hides it,
and `approved` must be set to `true` after a written compliance review before
an indexable (live) site may show it. The build and the checks both refuse to
publish an indexable site with the card on and not approved.

## Rules for content

No offer or solicitation, no advice, no assured or risk-free wording, no
registration claim or number while registration is in progress. Fund terms and
amounts appear only on the Our Offerings page, and performance figures only in
the Home page card above. The checks block the common slips, but they do not
replace a compliance review of new wording.

## Regulatory details

`regulatory` in `site.config.json` is empty on purpose. Fill it only after the
official certificate has been issued and the wording has been approved in
writing. The footer then shows it on every page, and the matching sentence on
the Disclaimer page is removed.

## Going live on nuvontcapital.com

1. In `site.config.json` set `base_path` to `"/"` and `indexable` to `true`.
2. Verify the domain in the GitHub account settings, then add it under the
   repository's Pages settings.
3. Only then change the web records at the domain registrar. Leave the email
   (MX) and SPF (TXT) records as they are.

Until then the preview carries a "do not index" tag.

All rights reserved. Fonts are used under the SIL Open Font License; see
`assets/fonts/`.
