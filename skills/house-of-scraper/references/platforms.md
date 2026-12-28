# Supported platforms

Checked in December 2026. Sites change often, so run a module before you rely on this table.

| Module | Returns | Needs | Known limits |
|---|---|---|---|
| `tokopedia.product` | Price, stock, sold count, rating, variants | Nothing | One product per URL; 410 means it was removed. Can time out or send empty pages after many requests in a few minutes; wait, then try again |
| `tokopedia.shop` | Shop profile, performance, vouchers | Shop ID in the payload file | |
| `shopee.shop` | Shop profile | Nothing | |
| `shopee.product` | Name and basic details | Nothing | No price, sold count or rating: the site holds them back |
| `blibli.category` | Products in a search or category | Cookies, headers and params files | |
| `blibli.product`, `blibli.shop` | Details per item | A saved `blibli.category` result first | One request per item |
| `glints.searchjob` | Job postings | Search terms in the payload file | |
| `glints.companies` | Companies | Nothing | |
| `idx.stocks`, `idx.broker`, `idx.index` | Trading summaries of the Indonesia Stock Exchange | Nothing | Cloudflare refuses some requests (403), even after the retries; wait a few minutes, then try again |
| `tiktok.post` | Latest videos of one user | `secUid` in the URL | First page |
| `tiktok.explore` | Videos from the Explore page | Nothing | A few videos per request |
| `x.top`, `x.latest`, `x.people`, `x.media`, `x.lists` | Search results | Cookies `auth_token` and `ct0` | First page only |
| `linkedin.*` | Search results; `job` gives details | Cookies and headers | Run `job_list` before `job` |
| `instagram.media`, `.follower`, `.following` | Post details and account lists | Cookies and headers | |
| `facebook.post` | Posts | Cookies and the data file | |
| `netflix.movie` | Title details | Cookies | |

## Change the target

- Most modules: edit `url` in `platform/<site>.yaml`.
- X: change `q=` in the URL. Write `#` as `%23` and a space as `%20`.
- TikTok `post`: `secUid` selects the user. It is in the JSON inside the user's profile page.
- Modules that use POST: edit `payload/<site>_payload.json` or `data/<site>_data.json`.
- Blibli: edit `params/blibli_category_params.json`.

## Modules that depend on another

`blibli.product`, `blibli.shop` and `linkedin.job` read the saved result of `main_list` and send one
request per item in it. Run the list module with `--output json` first and keep the list short.

```bash
python scraper.py --module blibli.category --output json
python scraper.py --module blibli.product --output json
```
