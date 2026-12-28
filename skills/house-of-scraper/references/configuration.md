# Add a site

## 1. Describe it in `platform/<site>.yaml`

The top key must match the file name.

```yaml
example:
  delay: 5                     # optional, seconds between requests; the minimum is 3
  headers:                     # optional, sent with every request to this site
    Accept-Language: 'id'
  product:
    url: 'https://www.example.com/item/1'
    request_type: 'get'        # or post
    result_transform: True     # optional
```

Settings for a module, all optional except `url` and `request_type`:

| Setting | Effect |
|---|---|
| `insert_payload: True` | Sends `payload/<site>_payload.json` as JSON, for a POST request |
| `result_transform: True` | Passes the response to `transform_code/<site>_transform.py` |
| `loop_scraper: True` | Sends one request per item of an earlier result (see below) |

The payload and the transform are one file per site, shared by the modules that use them. Leave the
user agent as it is: it tells the site who is asking.

## 2. Add a transform when the response is not plain JSON

Without a transform the scraper returns `response.json()`. A transform is one function:

```python
import json
import re

PAGE_DATA = re.compile(r'<script id="page-data" type="application/json">(.*?)</script>', re.S)


def transform(response):
    """Returns the product held in the page."""
    match = PAGE_DATA.search(response.text)
    if not match:
        raise ValueError("Example page has no product data")
    return json.loads(match[1])["product"]
```

- Raise `ValueError` when the data is not there, and say what to do. The scraper shows the message and
  stops; it does not ask again on its own.
- Do not return `None` for a failure. It gets saved as if it were a result.

## 3. Loop over an earlier result

```yaml
  detail:
    url: 'https://www.example.com/api/item/{url_id}'
    request_type: 'get'
    loop_scraper: True
    main_list: 'category'                      # reads result/json/example_category.json
    cleanup_list: '["products"][{}]["id"]'     # {} stands for every item in the list
```

Save the list first with `--output json`. The scraper then waits between the items: 3 seconds, or
`delay` when that is longer. A failed item stops the run, so a refusal is not repeated. Start with
two or three items.

## 4. Test it

Call `transform` with a small, made-up page first: the normal case, and a
page without data. Then run the module on two or three real items.

```bash
python scraper.py --module example.product --output json
```
