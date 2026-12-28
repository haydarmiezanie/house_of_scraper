# Included sites

Checked in December 2026. Sites change often, so run a module before you rely on this table.

| Module | Returns | Set the target in | Known limits |
|---|---|---|---|
| `glints.searchjob` | 30 job postings | `payload/glints_payload.json` (`limit`, `offset`, search terms) | |
| `glints.companies` | About 30 companies | `url` (`limit`, `offset`) | |
| `blibli.product` | Name, price, stock, seller | `url`: the product ID, which is in the address of the product page | One product per URL |

## What the requests say about themselves

The user agent is `HouseOfScraper/1.2`, so a site can recognise and block the tool. `blibli.yaml` adds
one header, `Referer` with the address of Blibli's home page, because Blibli refuses requests without
it.

## Left out on purpose

Blibli's search and category data, because its `robots.txt` disallows `/backend/search/`. Social
networks and any site that needs a login, because that data is personal or not public. Sites that
answer only when a script presents itself as a browser, because that is a refusal.
