"""Find the JSON data embedded in a saved HTML page.

Many sites render a page from JSON that is already in the HTML, so the data can be read
without calling their private API. This lists every JSON block and where a key sits in it.

Usage:
    python find_page_data.py page.html                 # list the JSON blocks
    python find_page_data.py page.html --key price     # show the path to every matching key

Reads one local file, writes nothing and makes no network requests. Standard library only.
"""
import argparse
import json
import re
import sys

SCRIPT = re.compile(r'<script\b([^>]*)>(.*?)</script>', re.S | re.I)
JS_STRING = re.compile(r'"(?:[^"\\]|\\.)*"', re.S)
JS_ESCAPE = re.compile(r'\\(?:x([0-9A-Fa-f]{2})|.)', re.S)
JSON_START = re.compile(r'[{\[]')
ASSIGNED_TO = re.compile(r'([\w$.\[\]"\']+)\s*[=:(]\s*$')


def _parse_js_string(literal):
    """Returns the JSON held in a JavaScript string literal, or None."""
    try:
        text = json.loads(JS_ESCAPE.sub(lambda m: f'\\u00{m[1]}' if m[1] else m[0], literal))
        return json.loads(text) if text.lstrip()[:1] in ('{', '[') else None
    except ValueError:
        return None


def find_json(html, min_chars=200):
    """Returns (where, data) for each JSON block of at least min_chars in the page's scripts."""
    decoder = json.JSONDecoder()
    found = []
    for number, (attributes, code) in enumerate(SCRIPT.findall(html), 1):
        position = 0
        while position < len(code):
            string = JS_STRING.search(code, position)
            start = JSON_START.search(code, position)
            if not start and not string:
                break
            if string and (not start or string.start() < start.start()):
                begin, end = string.span()
                data = _parse_js_string(string[0]) if end - begin >= min_chars else None
                kind = 'JSON in a string'
            else:
                begin, kind = start.start(), 'JSON'
                try:
                    data, end = decoder.raw_decode(code, begin)
                except ValueError:
                    data, end = None, begin + 1
            if data and end - begin >= min_chars:
                name = ASSIGNED_TO.search(code[max(0, begin - 80):begin])
                label = name[1] if name else ' '.join(attributes.split()) or 'no name'
                found.append((f'script {number}, {kind}, {label}, {end - begin} chars', data))
            position = end
    return found


def find_key(data, key, path=''):
    """Yields (path, value) for every key that contains the given text, ignoring case."""
    if isinstance(data, dict):
        for name, value in data.items():
            here = f'{path}["{name}"]'
            if key.lower() in name.lower():
                yield here, value
            yield from find_key(value, key, here)
    elif isinstance(data, list):
        for index, value in enumerate(data):
            yield from find_key(value, key, f'{path}[{index}]')


def _preview(value, length=80):
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) <= length else text[:length] + '...'


def main():
    parser = argparse.ArgumentParser(description='Find the JSON data embedded in a saved HTML page.')
    parser.add_argument('page', help='saved HTML file')
    parser.add_argument('--key', help='show the path to every key containing this text')
    parser.add_argument('--min-chars', type=int, default=200, help='ignore smaller blocks (default: 200)')
    parser.add_argument('--limit', type=int, default=20, help='matches shown per block (default: 20)')
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')

    with open(args.page, encoding='utf-8', errors='replace') as file:
        blocks = find_json(file.read(), args.min_chars)
    if not blocks:
        sys.exit('No JSON found. The page probably loads its data after opening; look at its network requests.')
    for number, (where, data) in enumerate(blocks, 1):
        if not args.key:
            top = list(data)[:12] if isinstance(data, dict) else f'list of {len(data)}'
            print(f'[{number}] {where}\n    {_preview(top, 200)}')
            continue
        matches = list(find_key(data, args.key))
        if matches:
            print(f'[{number}] {where}: {len(matches)} matches')
            for path, value in matches[:args.limit]:
                print(f'    {_preview(value)}\n        at {path}')


if __name__ == '__main__':
    main()
