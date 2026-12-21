# Security

This repository publishes the official website of Nuvont Capital Management Private Limited on
nuvontcapital.com. It holds no customer data, no passwords and no keys. The site is static: no
server, no database, no cookies set by the company and no outside scripts, fonts or trackers.

## Report a problem

Email contact@nuvontcapital.com with the subject "Website security". Please do not open a public
issue for anything that could be misused. We will reply within two working days.

## How the site is protected

| Layer | What it does |
|---|---|
| Branch rules (`.github/rulesets/main-protection.json`) | `main` cannot be deleted or force-pushed; changes arrive by pull request and must pass the "check" run first |
| Checks on every change (`tests/`) | Block unapproved wording (SEBI-registration claims, performance figures, advice words), wrong domain, noindex mistakes, broken links, loosened workflows, and secret-looking text |
| Pinned actions | Every GitHub Action is fixed to one exact commit, so a hijacked tag cannot slip in; Dependabot proposes updates weekly |
| Read-only workflows | Workflows run with read-only access; only the publishing step can write to Pages |
| Content-Security-Policy | Each page only loads its own files; no outside scripts, fonts or frames. The only outside address the page may contact is the company's Google Apps Script address, and only when the Contact form is switched to the Google Sheet |
| Domain verification | The domain is verified to this GitHub account so nobody else can publish to it |
| HTTPS only | GitHub Pages "Enforce HTTPS" is switched on once the domain is connected |

The rest of the settings that only the account owner can switch on are listed in `docs/GITHUB-SETTINGS.md`.

## What must never be added to this repository

Passwords, API keys, tokens, bank or card details, personal phone numbers or email addresses, any
SEBI registration number that is not on the certificate, and any performance or AUM figure that has
not been approved in writing.
