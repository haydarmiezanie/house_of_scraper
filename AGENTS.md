# House of Scraper - where things are and how to work here

A Python scraper driven by config files: one YAML file per site, plus scripts that collect test data about brands.
This repository is public.

## Where to go

| Task | Start here |
|---|---|
| Run a site | `python scraper.py --module x.top --output json`; the modules are listed in `platform/<site>.yaml` |
| Add or repair a site | `platform/<site>.yaml` and `transform_code/<site>_transform.py`, with [the site guide](skills/house-of-scraper/references/configuration.md) and [the repair table](skills/house-of-scraper/SKILL.md) |
| Fill in cookies, headers, payload or form data | the guides in `how to/` |
| Collect data for a request | the three steps below |
| Change the agent skill | `skills/house-of-scraper/` (it has its own smaller scraper in `toolkit/`), then `python build_skill.py` |
| Test | `python -m pytest test_unit.py` runs offline; it is long, so search it instead of reading it whole |

`scraper.py` finds the other files by folder and name, such as `cookies/<site>_cookies.json`. Do not move or rename them.

## A data request

1. **Plan.** Write the brands, search words and totals in `searches/<name>.yaml`, like `searches/tahap2.yaml`.
   Give the parts under `x:` new names: a name that was used before continues its old CSV file.
   Check: the person who asked agrees with the words and totals.
2. **Collect.** Run the script. The X scripts save after every page, so the same command continues a stopped run.
   - X posts: `python x_posts.py "<workbook>.xlsx" --plan searches/<name>.yaml`
   - X replies to brand accounts: `python x_comments.py --total 1000 HokBen KFCINDONESIA`
   - YouTube titles: `python youtube_titles.py "<workbook>.xlsx" --plan searches/<name>.yaml` (about 100 free searches a day)

   The workbooks in `result/` are overwritten by the next run, so copy the ones to keep.
   Check: the totals per brand that the script prints.
3. **Check and deliver.** Read a sample of every brand: is it about the brand, is the text whole, are the links unique,
   does it hold phone numbers or email addresses? Say what is missing and why.
   Check: the person who asked opens the file.

## Rules

- **Credentials:** real values in `cookies/`, `headers/`, `params/`, `payload/` and `data/` stay on this computer. Before a
  commit, put back the placeholder (`FIND THIS ITEM IN COOKIES`, `... IN HEADERS`) and never print the real values.
- **Commits:** add files by name, never `git add .` or `git commit -a`, and look through `git diff --cached` for
  credentials and personal data first.
- **Personal data:** new files in `result/` are ignored by git. Keep it that way.
- **Stop** at a CAPTCHA, a locked account or a refusal, and tell the user. Do not work around it or switch accounts.
