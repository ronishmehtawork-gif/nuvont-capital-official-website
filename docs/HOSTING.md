# Hosting: GitHub Pages now, GoDaddy ready as the fallback

The website can be served from two places. Both are built from this one repository and both pass the
same checks. Only one of them should be pointed at by the domain at a time.

| | GitHub Pages (main) | GoDaddy cPanel (fallback) |
|---|---|---|
| How it publishes | Automatically when a change reaches `main` and the checks are green | Manual: download the zip, upload to `public_html` |
| Build command | `python build.py` | `python build.py --godaddy --live` |
| Zip | none | `nuvont-capital-godaddy-upload.zip` (built by the "Build GoDaddy fallback zip" workflow) |
| Security headers | Page-level `<meta>` Content-Security-Policy only (GitHub does not allow custom headers) | Full set from `.htaccess` (CSP, HSTS, frame, referrer, permissions) |
| Cost | Free (public repository) | GoDaddy Linux cPanel hosting plan |

## DNS records for GitHub Pages (set at GoDaddy > Domains > nuvontcapital.com > DNS)

| Type | Name | Value |
|---|---|---|
| A | @ | 185.199.108.153 |
| A | @ | 185.199.109.153 |
| A | @ | 185.199.110.153 |
| A | @ | 185.199.111.153 |
| AAAA (optional) | @ | 2606:50c0:8000::153, 2606:50c0:8001::153, 2606:50c0:8002::153, 2606:50c0:8003::153 (one record each) |
| CNAME | www | ronishmehtawork-gif.github.io |
| TXT (extra protection) | `_github-pages-challenge-ronishmehtawork-gif` | the code GitHub shows under Settings > Pages > Add a domain |

Change only the A record for `@` and the `www` record. Delete GoDaddy's parked A record for `@` and its
default `www` record first, so nothing conflicts. Do not use wildcard (`*`) records.

### Never touch these (they run the company email)

MX records (`smtp.secureserver.net` priority 0, `mailstore1.secureserver.net` priority 10), the SPF TXT
record (`v=spf1 include:secureserver.net -all`), DMARC, DKIM, SRV, `email`, `_domainconnect`, the Google
verification record and the two `domaincontrol.com` nameservers. Changing any of them can stop
`contact@nuvontcapital.com` from sending or receiving mail.

## Order of go-live on GitHub Pages

1. Complete the click list in `docs/GITHUB-SETTINGS.md` (Pages source = GitHub Actions comes first).
2. Push to `main`; wait for the "Check and publish" run to turn green. The site appears at
   `https://ronishmehtawork-gif.github.io/` until the domain is connected.
3. In Settings > Pages enter `nuvontcapital.com` as the custom domain and add the verification TXT record.
4. Change the A and `www` records at GoDaddy as above.
5. When GitHub shows the DNS check as passed, tick "Enforce HTTPS" (the certificate can take up to an hour).
6. Open https://nuvontcapital.com and https://www.nuvontcapital.com; both should show the site, with `www` redirecting to the main address.
7. Send a test email to and from contact@nuvontcapital.com to confirm email still works.

## Pivot back to GoDaddy (rollback in about 30 minutes)

1. Actions tab > "Build GoDaddy fallback zip" > Run workflow. Download `nuvont-capital-godaddy-upload` from the finished run and unzip it once to get the upload zip. (A copy of the current zip was also sent in the chat.)
2. Buy or open GoDaddy Linux cPanel hosting, add `nuvontcapital.com`, upload the zip into `public_html` and extract it. Follow `deploy/GODADDY-HOSTING.md`.
3. Switch on AutoSSL in cPanel, then uncomment the redirect lines near the top of `.htaccess`.
4. At GoDaddy DNS replace the four GitHub A records with the IP address cPanel shows, and change the `www` record to the cPanel address as that guide describes. Leave the email records alone.
5. Remove the custom domain in GitHub Settings > Pages so GitHub stops claiming it, then confirm the site and the email.

## Change something on the live site

Edit text in `pages/` or `site.config.json`, open a pull request, wait for green checks, merge. Never edit
`publishing` unless you mean to change the domain or the search-engine switch.
