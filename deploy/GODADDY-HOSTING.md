# Putting the Nuvont Capital site on GoDaddy hosting

Written for Ronish, in plain English. Last built: 8 Dec 2026.

**What you get:** the whole website as one folder (zipped), already set up for the domain root, with a settings file (`.htaccess`) that adds the same security rules the preview has. Once it sits on GoDaddy, every piece of wording is a normal file you can open and change in your browser, with no GitHub, no coding and no waiting for a build.

**Two things only you can do:** buy the hosting plan, and sign in to GoDaddy. I cannot pay or type passwords. I can stay with you in the browser window while you do it.

---

## Step 1: Buy the right plan

You need **Linux web hosting with cPanel** (not Windows hosting, not the website builder, not WordPress hosting). The site is tiny (about 1.5 MB, plain files, no database), so storage and speed are not the issue. The padlock (SSL) is.

**Pick Deluxe.** Starter does not list SSL, so it is out. Economy works, but its SSL is free for the first year only and then renews at the then-current price, and it allows one website. Deluxe lists free, unlimited SSL for all your websites and allows ten websites, for a small step up each month. On the checkout page, skip the extras you do not need (free email, security trials, a second domain). You already have a domain and company email, and the email add-on can start renewing on its own.

Before you pay, check the plan page says all of these:
- cPanel
- File Manager (and Terminal or SSH access, which you asked for)
- A free SSL certificate (the padlock). This one matters: the site's security rule upgrades every link to https, so without SSL the page looks broken.

If the plan page does not mention SSL clearly, ask GoDaddy chat before buying.

## Step 2: Upload the site (do this before touching the domain)

1. In GoDaddy, open **My Products** and next to the hosting plan choose **Manage**, then **cPanel Admin**.
2. Open **File Manager**. Click **Settings** (top right) and tick **Show Hidden Files (dotfiles)**.
3. Open the folder **public_html**. If GoDaddy left a placeholder page there (often `index.html`, `default.html` or a "coming soon" page), delete it.
4. Click **Upload** and choose `nuvont-capital-godaddy-upload.zip`.
5. Back in public_html, right-click the zip, choose **Extract**, and extract into public_html itself.
6. Check that `index.html`, `404.html`, `.htaccess` and the folders `assets`, `team`, `contact` and so on sit **directly inside public_html**, not inside another folder. If everything landed in a sub-folder, select it all and move it up one level.
7. Delete the zip file from public_html.

## Step 3: Connect the domain (this is the go-live step)

**Wait until you are happy with the site.** The moment nuvontcapital.com points to the new hosting, anyone with the link can open the site. It stays hidden from Google (the pages say "noindex"), but it is not private.

When you are ready:
1. In GoDaddy, attach `nuvontcapital.com` to the hosting plan as its main domain. If GoDaddy's set-up wizard offers to connect it automatically, that is fine.
2. Look at the DNS records afterwards. **Only these two may change:** the `A` record for `@` (the bare domain) and the `www` record.
3. **Never edit, delete or "reset" these:** MX, SPF/TXT, DKIM, DMARC, SRV, `email`, `_domainconnect`, the Google verification record, or the nameservers. They run your company email. If GoDaddy offers "reset DNS to default", say no.
4. Before you change anything, take a screenshot of the full DNS list. If anything looks different afterwards, send me the screenshot.

## Step 4: Switch on the padlock, then the redirects

1. In cPanel open **SSL/TLS Status** and run **AutoSSL** for nuvontcapital.com and www.nuvontcapital.com (or use the SSL that came with your plan). It can take a few minutes to an hour.
2. Open `https://nuvontcapital.com`. When the padlock shows and the page looks right, open `.htaccess` in File Manager (right-click, **Edit**).
3. Find the line "STEP 2". Delete the `#` at the start of the next four lines (`RewriteEngine On` to `RewriteRule ...`). Save.
4. Test `http://nuvontcapital.com` and `https://www.nuvontcapital.com`. Both should jump to `https://nuvontcapital.com`.

If anything breaks, put the `#` back and save. The site returns to how it was.

---

## Making changes later (the easy part)

Where each piece of wording lives, inside public_html:

| Page | File |
|---|---|
| Home | `index.html` |
| Our Offerings | `our-offerings/index.html` |
| Team (names, roles, bios) | `team/index.html` |
| Contact | `contact/index.html` |
| Disclaimer | `disclaimer/index.html` |
| Privacy | `privacy/index.html` |
| Terms | `terms/index.html` |
| Page-not-found | `404.html` |
| Colours and layout | `assets/css/styles.css` |

**Small edits (one sentence, a name, a role):** File Manager, right-click the file, **Edit**, press Ctrl+F to find the words, change them, **Save Changes**. Reload the page with Ctrl+Shift+R to see it.

**Bigger or repeated edits (Terminal):** if cPanel shows a **Terminal** icon, use it. If it does not, GoDaddy's own route is SSH: on your GoDaddy product page choose **Manage** next to the hosting plan, open the **Settings** tab, and next to **SSH access** choose **Manage** and switch it on. It shows your login details (your cPanel password doubles as the SSH password). Then open the **Terminal** app on your Mac and connect with those details. File Manager does the same job for single edits, so you are never stuck.

```
cd ~/public_html
cp -r ~/public_html ~/backup-before-edit          # always back up first
grep -rn "words you want to change" --include=*.html .      # find where they are
sed -i 's/old words/new words/g' team/index.html   # change them in one file
```

Three things to know when editing:
- An apostrophe is stored as `&#x27;` and an ampersand as `&amp;`. So Manthan's bio contains `Bachelor&#x27;s`. When you search, use a piece of the sentence that has no apostrophe or ampersand in it.
- If your words contain a `/`, use `|` instead: `sed -i 's|old/words|new/words|g' file`.
- Change words only. Do not paste in code, inline styles or scripts: the site's security rule blocks them, and the page would look broken.

**Quick wording check after any edit** (should print nothing):

```
cd ~/public_html
grep -rniE "sebi[ -]registered|guarante|target price|buy now|sell now" --include=*.html .
```

**Team photos need me.** The site decides at build time whether a card shows a photo or initials. Uploading a headshot to the server will not swap the initials card by itself. Send me the photos (800 x 1000, one per person) and I will give you a new zip.

**Changes that repeat on every page** (the menu, the footer) live in each page file, so the same edit is made in all eight. The Terminal recipe above does that in one go, or ask me.

## The honest catch

The checks I run on GitHub (blocked wording, broken links, phone and tablet screens) do not run on the server. If you edit there, nobody is double-checking compliance wording. Two safe habits:

1. **Wording that touches regulation, returns, performance or the fund** (SEBI status, the 66% CAGR card, anything about what Nuvont offers): send it to me first, and I will run the checks and give you a fresh zip.
2. **After any edit you make on the server,** tell me what you changed. Otherwise the GitHub copy goes out of date, and the next zip I give you would wipe your edit. Before uploading any new zip, download your current `public_html` as a backup (File Manager, select all, **Compress**, download).

## At go-live

The upload zip you have now says "noindex" (hidden from Google), matching the preview. When you say the site is finished, I generate a new zip with Google indexing switched on, and you upload it the same way as Step 2. I will not switch it on until you say so.

## What this does not change

- Email keeps working as long as the MX, SPF and DKIM records stay untouched (Step 3).
- The preview at ronishmehtawork-gif.github.io/nuvont-capital-web/ stays up as a staging copy until you tell me to stop it.
- Nothing on the site shows a SEBI registration number, AUM or performance figure that has not been approved.
