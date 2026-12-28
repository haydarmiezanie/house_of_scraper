"""House of Scraper, small edition: one YAML file per site, plain HTTP requests, a pause between them.

Usage: python scraper.py --module glints.companies --output json

It sends only what the site's YAML file says and stops at the first refusal. It has no login support
and does not retry, change identity or work around checks that a site makes on its visitors.
"""
import argparse
import importlib
import json
import re
import sys
import time
from pathlib import Path

import requests
import yaml

FOLDER = Path(__file__).resolve().parent
RESULTS = FOLDER / 'result' / 'json'
USER_AGENT = 'HouseOfScraper/1.2'
MIN_DELAY = 3  # seconds between requests; "delay" in a YAML file can make it longer, not shorter
TIMEOUT = 15
REFUSALS = (401, 403, 429)


class ScraperError(Exception):
    """A problem the user can act on. The message says what to do."""


def load_module(name):
    """Returns (site, module, settings of the site, settings of the module) for a name like 'glints.companies'."""
    site, _, module = name.partition('.')
    path = FOLDER / 'platform' / f'{site}.yaml'
    if not re.fullmatch(r'\w+', site) or not path.is_file():
        sites = ', '.join(sorted(file.stem for file in path.parent.glob('*.yaml')))
        raise ScraperError(f"There is no site '{site}'. Sites: {sites}")
    settings = yaml.safe_load(path.read_text(encoding='utf-8'))[site]
    modules = {key: value for key, value in settings.items() if isinstance(value, dict)}
    if module not in modules:
        raise ScraperError(f"There is no module '{name}'. Modules: {', '.join(f'{site}.{key}' for key in modules)}")
    return site, module, settings, modules[module]


def read_json(path):
    if not path.is_file():
        raise ScraperError(f"{path.relative_to(FOLDER)} is missing")
    return json.loads(path.read_text(encoding='utf-8-sig'))


def values_at(data, path):
    """Returns the values at a path such as '["products"][{}]["id"]', where {} is every item of a list."""
    values = [data]
    for part in re.findall(r'\[(.*?)\]', path):
        if part == '{}':
            values = [item for value in values for item in value]
        else:
            key = part.strip('"\'') if part[0] in '"\'' else int(part)
            values = [value[key] for value in values]
    return values


def urls_for(site, config):
    """Returns the module's URL, or one URL per item of an earlier result when it loops."""
    if not config.get('loop_scraper'):
        return [config['url']]
    earlier = read_json(RESULTS / f"{site}_{config['main_list']}.json")
    return [config['url'].format(url_id=value) for value in values_at(earlier, config['cleanup_list'])]


def fetch(session, url, config, payload):
    """Sends one request and returns the response, or raises ScraperError."""
    try:
        response = session.request(config['request_type'].upper(), url, json=payload, timeout=TIMEOUT)
    except requests.RequestException as error:
        raise ScraperError(f"No answer from {url} ({type(error).__name__})") from error
    if response.status_code in REFUSALS:
        raise ScraperError(f"The site refused the request ({response.status_code}): {url}\n"
                           "Do not repeat it. Look for an official API, or ask the site for permission.")
    if not response.ok:
        raise ScraperError(f"The site answered {response.status_code}: {url}")
    return response


def main(args=None):
    """Runs one module. Returns its data, or saves it when --output is given."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--module', required=True, help="site.module, for example glints.companies")
    parser.add_argument('--output', choices=['json'], help="save the result in result/json/")
    args = parser.parse_args(args)

    site, module, settings, config = load_module(args.module)
    payload = read_json(FOLDER / 'payload' / f'{site}_payload.json') if config.get('insert_payload') else None
    transform = requests.Response.json
    if config.get('result_transform'):
        transform = importlib.import_module(f'transform_code.{site}_transform').transform
    delay = max(MIN_DELAY, settings.get('delay') or 0)

    data = []
    with requests.Session() as session:
        session.headers['User-Agent'] = USER_AGENT
        session.headers.update(settings.get('headers') or {})
        for number, url in enumerate(urls_for(site, config)):
            if number:
                time.sleep(delay)
            try:
                data.append(transform(fetch(session, url, config, payload)))
            except (ValueError, KeyError, TypeError) as error:
                raise ScraperError(f"Could not read the data from {url}: {error!r}") from error
    if not config.get('loop_scraper'):
        data = data[0]

    if not args.output:
        return data
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / f'{site}_{module}.json'
    path.write_text(json.dumps(data, indent=4, ensure_ascii=False), encoding='utf-8')
    print(f'Saved {path}')


if __name__ == '__main__':
    try:
        main()
    except ScraperError as problem:
        sys.exit(f'Error: {problem}')
