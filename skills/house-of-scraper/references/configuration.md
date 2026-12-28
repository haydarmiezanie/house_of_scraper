# Add a site

## 1. Describe it in `platform/<site>.yaml`

The top key must match the file name.

```yaml
example:
  library: cloudscraper        # or requests
  library_settings:            # optional, cloudscraper only
    browser:
      browser: 'chrome'
      platform: 'windows'
      desktop: True
  product:
    url: 'https://www.example.com/item/1'
    request_type: 'get'        # or post
    result_transform: True     # optional
```

Set the browser in `library_settings`. Without it `cloudscraper` picks a random one, and a mobile
browser can get a different page on every run.

Settings for a module, all optional except `url` and `request_type`:

| Setting | Effect |
|---|---|
| `insert_cookies: True` | Sends `cookies/<site>_cookies.json` |
| `insert_headers: True` | Sends `headers/<site>_headers.json` |
| `insert_params: True` | Adds `params/<site>_<module>_params.json` to the URL of a GET request |
| `insert_payload: True` | Sends `payload/<site>_payload.json` as JSON in a POST request |
| `insert_data: True` | Sends `data/<site>_data.json` as form data in a POST request |
| `manual_headers: {...}` | Replaces the headers file for this module |
| `result_transform: True` | Passes the response to `transform_code/<site>_transform.py`; a name picks another file |
| `loop_scraper: True` | Sends one request per item of an earlier result (see below) |

Cookies, headers, payload and data are one file per site, shared by its modules. Put
`FIND THIS ITEM IN COOKIES` (or `HEADERS`, `PARAMS`, `DATA`) as the exact value of anything the user
must fill in. The scraper then stops with a clear message instead of sending it.

## 2. Add a transform when the response is not plain JSON

Without a transform the scraper returns `response.json()`. A transform is one function:

```python
import json
import re

from helpers.http_helpers import IncompletePageError

PAGE_DATA = re.compile(r'<script id="page-data" type="application/json">(.*?)</script>', re.S)


def transform(response):
    """Returns the product held in the page."""
    match = PAGE_DATA.search(response.text)
    if not match:
        raise IncompletePageError("Example page has no product data")
    return json.loads(match[1])["product"]
```

- Raise `IncompletePageError` when the page came without its data but may have it next time. The
  scraper asks again up to 3 times, after 5, 10 and 15 seconds.
- Raise `ValueError` when asking again cannot help, such as a rejected login. Say what to fix.
- Do not return `None` for a failure. It gets saved as if it were a result.

`tokopedia_transform.py` (data in a JavaScript variable) and `x_transform.py` (JSON inside a
JavaScript string) are good examples to copy.

## 3. Loop over an earlier result

```yaml
  detail:
    url: 'https://www.example.com/api/item/{url_id}'
    request_type: 'get'
    loop_scraper: True
    main_list: 'category'                      # reads result/json/example_category.json
    cleanup_list: '["products"][{}]["id"]'     # {} stands for every item in the list
```

`subcleanup_list` works the same way and fills `{additional_url}`. With `additional_cleanup: True`,
`cleanup_code/<site>_cleanup.py` can tidy each value through a `cleanup(value)` function.

The loop has no pause between requests, so keep the list short or add one before a long run.

## 4. Test it

Add offline tests to `test_unit.py` with a small, made-up page: the normal case, a page without data,
and a rejected login if there is one. Then run the module on two or three real items.

```bash
python -m pytest test_unit.py -q
python scraper.py --module example.product --output json
```
