# Visitor counting: Google Analytics and Search Console

The site counts nothing until two values are filled in `site.config.json`, under `analytics`:

- `ga4_measurement_id`: looks like `G-XXXXXXXXXX`. Turns on Google Analytics 4.
- `search_console_verification`: only the code from Google's "HTML tag" method. Proves to Google that the site is ours.

Leave a value empty and that part stays off. With both empty (the default) the site sets no cookies and loads nothing from Google.

## What switching it on changes

The build does all of this by itself; nobody edits HTML.

- Adds `assets/js/analytics.js` and loads it on every page. It only counts visits to nuvontcapital.com and www.nuvontcapital.com. Previews, local copies and tests are never counted.
- Opens the site's security policy to exactly the Google addresses Google Analytics needs, and nothing else.
- Rewrites the "What this website collects" part of the Privacy Policy to say Google Analytics is used, that it sets cookies, and how to opt out. The build refuses to publish if the Privacy page and the setting disagree.
- Advertising features are switched off in the tag (no Google signals, no ad personalisation).
- Adds the Search Console tag to the home page only.

After switching on, change `publishing.privacy_last_updated` to the date of the change, and ask the compliance adviser to read the new Privacy paragraphs. Google Analytics sets cookies and the site has no cookie banner.

## Google Analytics 4, in order

1. Go to analytics.google.com and sign in with the company's Google account.
2. Admin (gear, bottom left) > Create > Account. Name: Nuvont Capital. Untick every "Account data sharing" box.
3. Create the property: name "Nuvont Capital website", time zone India, currency Indian Rupee.
4. Choose Web as the platform. Website URL `https://nuvontcapital.com`, stream name "Nuvont website". Keep Enhanced measurement on.
5. Copy the Measurement ID (G-...) shown for the stream.
6. Admin > Data collection and modification > Data retention: set event data retention to 14 months.
7. To watch visitors right now: Reports > Realtime. The Google Analytics phone app shows the same.

## Search Console, in order

1. Go to search.google.com/search-console > Add property > URL prefix > `https://nuvontcapital.com/`.
2. Choose the "HTML tag" method. Copy only the code inside `content="..."`.
3. Put it in `search_console_verification`, publish, then press Verify in Search Console.
4. Sitemaps > add `sitemap.xml`.

A "Domain" property (verified with a TXT record at GoDaddy) also works and covers www and every address, but the HTML tag method needs no DNS change.

## Turning it off

Empty `ga4_measurement_id`, rebuild and publish. The loader file disappears, the policy goes back to the strict one, and the Privacy page goes back to "no analytics tools". Remember to change the Privacy date again.

## Reading the numbers from Claude

Connect Google Analytics and Google Search Console in the Supermetrics connector (Claude settings > Connectors). Claude can then answer questions such as "how many visits this week" or "which pages are read most". Search Console data trails real time by a day or two, and Google Analytics Realtime covers only the last 30 minutes.
