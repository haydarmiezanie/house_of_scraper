---
name: house-of-scraper
description: Collect data from websites with House of Scraper, a config-driven Python scraper, and add or repair scrapers for new sites. Use this skill whenever the user wants to scrape or extract data from a website, mentions House of Scraper, asks for product, shop, job, stock or post data from Tokopedia, Shopee, Blibli, Glints, IDX, TikTok, X, LinkedIn, Instagram, Facebook or Netflix, or says a scraper returns 403, 404, a timeout, empty results or missing fields, even if they do not say "scraper".
license: MIT
metadata:
  version: "1.1.0"
---

# House of Scraper

House of Scraper is an open source (MIT) Python toolkit. Each site is a YAML file in `platform/`,
so most work is configuration, and only the clean-up of a response needs code. Its full source is in
this skill's `toolkit/` folder. Nothing else has to be downloaded except the Python packages below.

## Before you start

1. If the user already has the toolkit (`scraper.py` next to a `platform/` folder), use that copy.
   Otherwise copy `toolkit/` from this skill to `house_of_scraper/` in the user's project. If you
   received the skill's files as text, write each file under `toolkit/` to the same path there. Work
   in that copy: the user's settings and cookies must not end up inside the skill.
2. Check for Python 3.11 or newer.
3. Tell the user that the toolkit needs a few packages from PyPI, listed with exact versions in
   `requirements.txt`. Once they agree, install them in a virtual environment inside the folder, so
   the rest of their system stays as it is:

```bash
cd house_of_scraper
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt          # macOS, Linux
.venv\Scripts\python -m pip install -r requirements.txt      # Windows
```

Run every command below from this folder with that Python, because the paths in the code are relative
to it. `cloudscraper`, one of the packages, sends requests with ordinary browser headers and handles
Cloudflare's basic JavaScript check. The toolkit does not solve CAPTCHAs.

`scripts/find_page_data.py` works on its own, without the toolkit or any package.

## Choose the task

- **Get data from a site it already supports**: read [references/platforms.md](references/platforms.md)
  for the modules, what each one needs and its known limits. Then follow "Run a module".
- **Add a site**: follow "Find where the data is", then
  [references/configuration.md](references/configuration.md).
- **Repair a module**: follow "Repair a module".

## Run a module

1. Set the target in `platform/<site>.yaml`. The URLs in the toolkit are examples.
2. If the module needs cookies or headers, ask the user to fill in the file themselves (see
   "Credentials").
3. Run it:

```bash
python scraper.py --module tokopedia.product --output json
```

The result goes to `result/json/<site>_<module>.json`. Without `--output` the command prints and
saves nothing. From Python, `scraper.main(["--module", "tokopedia.product"])` returns the data.

4. Open the result and check that the fields the user asked for hold real values. A 200 response
   with empty or missing fields is a common failure, so a run without errors is not proof.

## Find where the data is

Try these in order. Earlier options break less often and need fewer secrets.

1. **An official API or export.** Check for one first.
2. **JSON inside the page.** Many sites ship the data in the HTML, even when their API refuses
   scripts. Save the page, then search it for a value you can see on screen:

   ```bash
   python <skill folder>/scripts/find_page_data.py page.html
   python <skill folder>/scripts/find_page_data.py page.html --key price
   ```

3. **The JSON endpoint the page calls.** Find it in the browser's DevTools, Network tab. Start with
   the bare URL and add parameters and headers back only when the response needs them. A short
   request is easier to maintain, and copied headers often carry the user's personal IDs.

If the data only appears after a login or an anti-bot check, read "Where to stop".

## Repair a module

Find the cause before you change anything. Run the module, note the exact error, then:

| What you see | Likely cause | What to do |
|---|---|---|
| `... not configured correctly` | A placeholder is still in the file | Ask the user to fill it in |
| 401, or a redirect to a login page | The session expired | Ask the user to refresh the cookies |
| 403 with header `cf-mitigated: challenge` | A Cloudflare check that often passes on its own | The scraper already retries 3 times; slow down |
| Other 403 | Login needed, or the site refuses scripts | Compare with the page in a browser; see "Where to stop" |
| 404 on an API that used to work | The endpoint or its query ID changed | Look for the data in the page itself |
| 410, or 404 on a page | The item was removed | Try another item before touching the code |
| Timeout, but the site opens in a browser | Too many requests, one header, or the endpoint itself | Wait and try once more, then remove headers one at a time |
| 200 with an empty body or missing fields | The site is holding data back, or sent a mobile or incomplete page | Check the page HTML; set `library_settings` to a desktop browser; retry incomplete pages |

Test with two or three different items, since a single one may be deleted or unusual. After a fix,
run one other module as well when you changed shared code in `helpers/` or `scraper.py`.

## Credentials

Session cookies give full access to an account, so treat them as passwords.

- Ask the user to put values in `cookies/<site>_cookies.json` or `headers/<site>_headers.json`
  themselves, not in the chat. The guides in `how to/` show where to find them.
- Do not print these files. To check them, report only whether each value is still a placeholder.
- If the folder is in a git repository, keep `cookies/` and `headers/` out of commits, or check that
  the staged versions hold only placeholders such as `FIND THIS ITEM IN COOKIES`.
- Results can hold other people's names, phone numbers and emails. Mask them before sharing.
- Automated access can get an account restricted. Say so before the first run that uses a login.

## Where to stop

Collect what the site shows to the user, at a gentle pace: small pages, and a pause of a few seconds
between requests. Check the site's terms and `robots.txt`, and tell the user when they forbid it.

When a site answers only with a token its own anti-bot script makes for each request, a CAPTCHA, or
a fake browser fingerprint, stop and tell the user. Do not copy, generate or work around these. The
site is refusing automated access, and such workarounds also break within days. Offer what remains:
the official API, a partner or affiliate programme, or the fields that are available without it.

Do not help build profiles of private individuals or collect contact details in bulk.

## Report back

Tell the user which fields you got, with a few real values, which are missing and why, and where the
file is. If you changed the shape of a result, say so, because their other code may read it.
