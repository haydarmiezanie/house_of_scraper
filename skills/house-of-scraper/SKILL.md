---
name: house-of-scraper
description: Collect public data from websites with a small, config-driven Python scraper, find the JSON hidden inside a web page, and add or repair scrapers. Use this skill whenever the user wants to scrape or extract data from a website, mentions House of Scraper, asks for product, job or company data from Blibli or Glints, or says a scraper returns 403, 404, a timeout, empty results or missing fields, even if they do not say "scraper".
license: MIT
metadata:
  version: "1.2.0"
---

# House of Scraper

A small Python scraper where each site is one YAML file in `platform/`, so most work is configuration
and only the clean-up of a response needs code. The full source is in this skill's `toolkit/` folder.
It sends plain HTTP requests with a pause between them. It has no login support, does not retry a
refused request, and does not work around the checks a site makes on its visitors.

## Before you start

1. If the user already has a copy of the toolkit (`scraper.py` next to a `platform/` folder), use it.
   Otherwise copy `toolkit/` from this skill to `house_of_scraper/` in the user's project. If you
   received the skill's files as text, write each file under `toolkit/` to the same path there. Work
   in that copy, so that settings and results do not end up inside the skill.
2. Check for Python 3.11 or newer.
3. Tell the user that the toolkit needs `requests` and `PyYAML` from PyPI, listed with exact versions
   in `requirements.txt`. Once they agree, install them in a virtual environment inside the folder:

```bash
cd house_of_scraper
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt          # macOS, Linux
.venv\Scripts\python -m pip install -r requirements.txt      # Windows
```

Run the commands below with that Python. `scripts/find_page_data.py` works on its own, without the
toolkit or any package.

## Choose the task

- **Get data from a site it already supports**: read [references/platforms.md](references/platforms.md)
  for the modules and their limits. Then follow "Run a module".
- **Add a site**: follow "Find where the data is", then
  [references/configuration.md](references/configuration.md).
- **Repair a module, or the user's own scraper**: follow "Repair a scraper".

## Run a module

1. Set the target in `platform/<site>.yaml`. The addresses in the toolkit are examples.
2. Run it:

```bash
python scraper.py --module glints.companies --output json
```

The result goes to `result/json/<site>_<module>.json`. Without `--output` the command saves nothing.
From Python, `scraper.main(["--module", "glints.companies"])` returns the data.

3. Open the result and check that the fields the user asked for hold real values. A 200 response
   with empty or missing fields is a common failure, so a run without errors is not proof.

## Find where the data is

Try these in order. Earlier options break less often.

1. **An official API or export.** Check for one first.
2. **JSON inside the page.** Many sites ship the data in the HTML. Save the page, then search it for
   a value you can see on screen:

   ```bash
   python <skill folder>/scripts/find_page_data.py page.html
   python <skill folder>/scripts/find_page_data.py page.html --key price
   ```

3. **The JSON endpoint the page calls.** Find it in the browser's DevTools, Network tab. Start with
   the bare URL and add parameters back only when the response needs them. A short request is easier
   to maintain, and copied headers often carry the user's personal IDs.

Read the site's `robots.txt` and terms before the first request, and check the path you want to
request, not only the page. If either forbids it, tell the user and do not build the module.

## Repair a scraper

Find the cause before you change anything. Run it once, note the exact error, then:

| What you see | Likely cause | What to do |
|---|---|---|
| 401, or a redirect to a login page | The data is not public | See "Where to stop" |
| 403, or a CAPTCHA page | The site refuses scripts | See "Where to stop" |
| 429 | Too many requests | Stop for today, then use a longer `delay` and fewer items |
| 404 on an API that used to work | The endpoint or its query changed | Look for the data in the page itself |
| 410, or 404 on a page | The item was removed | Try another item before touching the code |
| Timeout, but the site opens in a browser | Too many requests, or the site ignores scripts | Wait and try once more; if it stays silent, see "Where to stop" |
| 200 with an empty body or missing fields | The page changed, or the field needs a login | Search the page HTML for the value |

Test with two or three different items, since a single one may be deleted or unusual. After a change
to `scraper.py`, run one other module as well.

## Where to stop

Collect what the site shows to every visitor, at a gentle pace. The toolkit waits at least 3 seconds
between requests; keep that pause and the lists short.

When a site answers only after a login, a CAPTCHA, a browser check, or with a token that its own
script makes for each request, stop and tell the user. Do not copy, generate or work around these:
the site is refusing automated access, and such workarounds also break within days. Offer what
remains: the official API, a partner programme, asking the site for permission, or the fields that
are available without it.

Do not collect data about private individuals, such as profiles, follower lists or contact details.

## Report back

Tell the user which fields you got, with a few real values, which are missing and why, and where the
file is. If you changed the shape of a result, say so, because their other code may read it.
