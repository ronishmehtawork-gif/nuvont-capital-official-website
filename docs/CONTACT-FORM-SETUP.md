# Contact form: enquiries into a Google Sheet

When this is switched on, a visitor who presses **Submit** on the Contact page sees
"Thank you for submitting your enquiry. Our team will connect with you shortly." and the
enquiry appears as a new row in a Google Sheet that you own. No email app opens any more.

Until the address in step 4 is added, the site keeps working exactly as before (Submit opens a
pre-filled email). Nothing on the live site breaks while you do this.

## One-time setup (about 10 minutes, in the company's Google account)

1. **Create the Sheet.** Go to https://sheets.new and name it `Nuvont Capital enquiries`.
   Leave it empty. It is created private, so only you can open it.
2. **Add the script.** In the Sheet choose Extensions, then Apps Script. Delete the few lines
   already there, paste the whole of `docs/google-sheet-enquiries.gs`, and press the save icon.
3. **Publish it as a web app.**
   - Deploy, then New deployment. Click the gear next to "Select type" and choose Web app.
   - Description: `Website enquiries`.
   - Execute as: **Me**.
   - Who has access: **Anyone**.
   - Press Deploy. Google asks you to authorise it: choose your account. If it says the app
     is not verified, press Advanced, then "Go to ... (unsafe)", then Allow. That warning is
     normal for a script you wrote yourself. It only asks to edit this one Sheet.
   - Copy the **Web app URL**. It starts with `https://script.google.com/macros/s/` and
     ends with `/exec`.
4. **Give the address to the website.** Send the URL to Claude, or open `site.config.json`
   in GitHub, find `"contact_form"` and paste it between the quotes after `"sheet_endpoint"`.
   Save (commit). The site rebuilds and goes live in about two minutes. The build refuses
   any address that is not a Google Apps Script `/exec` address.
5. **Test it.** Open https://nuvontcapital.com/contact/, fill the form with
   `Test enquiry, please ignore`, press Submit and check you see the thank-you message.
   Then open the Sheet: a tab called `Enquiries` appears with your test as a new row.
   Test once more with a message that starts with `=1+1`. It must show as the words
   `=1+1 ...` (a small apostrophe in front is fine), never as the number 2 or `#ERROR!`.
   Delete the test rows when you are done.

## What "Anyone" means

"Who has access: Anyone" only means anyone may **send** an enquiry to that address, which is
what a public form needs. Nobody can read the Sheet through it. Opening the address in a
browser only shows the words "Nuvont Capital enquiry form is running."

## What the script and the website do to protect the Sheet

- Name and message are required. Every box has a length limit.
- Anything starting with `=`, `+`, `-` or `@` is saved with a leading apostrophe, so it cannot run as a
  formula (Google Sheets would otherwise run it, and a formula could read other rows of the Sheet).
- A hidden box that only robots fill in: if it has text, nothing is saved.
- At most 30 enquiries a minute are accepted. This stops one robot filling the Sheet, but it also
  means a determined flood could make real visitors wait a minute. If you ever see junk rows, tell Claude.
- The website page may talk to Google's script address and nothing else (the page's security policy enforces it).
- The form note tells visitors not to send PAN, Aadhaar, bank details or passwords.

## Looking after the data

- The Sheet holds personal data (names, phone numbers, messages). Keep it in the company's
  Google account, share it only with named team members, and turn on 2-step verification.
- The Privacy Policy page now says enquiries are recorded in a Google Sheet the Company controls.
  Please have your compliance adviser read that paragraph, and decide a retention period
  (how long you keep old enquiries). Nothing about retention is published until you decide it.
- To remove a person's enquiry, delete their row.

## Good to know

- The visitor's browser cannot read Google's reply, so the thank-you message appears once Google
  has accepted the request. If someone deletes the web app deployment or the script is broken,
  visitors would still see the thank-you message while nothing is saved. That is why step 5 matters:
  test again after any change to the script, and glance at the Sheet now and then.
- If sending fails (for example no internet), the visitor sees an apology, keeps what they typed,
  can press Submit again, and is shown contact@nuvontcapital.com as a fallback.
- **Changing the script later:** Deploy, Manage deployments, the pencil icon, Version: New version,
  Deploy. The address stays the same, so the website needs no change. Do not create a brand new
  deployment, as that gives a new address.

## Turning it off

Set `"sheet_endpoint"` back to `""` (nothing between the quotes). The form goes back to opening a
pre-filled email, and the Privacy Policy wording changes with it. You can also pause the Sheet
by Deploy, Manage deployments, Archive.

## Checks that run on every change

`tests/check_contact_sheet.py` runs the script against a pretend Google and the form against a
pretend address (one enquiry per click, thank-you message, retry after a failure, robot box, no
other address reachable). It never talks to Google.
