import json
import re

from helpers.http_helpers import IncompletePageError

# The search results sit in the page as a JavaScript object, or as JSON inside a JavaScript string.
SEARCH_OBJECT = re.compile(r'\{"data":\{"search_by_raw_query"')
SEARCH_DATA = re.compile(r'"\{\\"data\\":\{\\"search_by_raw_query\\"(?:[^"\\]|\\.)*"')
JS_ESCAPE = re.compile(r'\\(?:x([0-9A-Fa-f]{2})|.)')


def _to_json(script):
    """Replaces the \\x3C escapes of JavaScript, which are not valid JSON."""
    return JS_ESCAPE.sub(lambda m: f'\\u00{m[1]}' if m[1] else m[0], script)


def _search_data(page):
    """Returns the search data held in the page, or None."""
    if match := SEARCH_OBJECT.search(page):
        return json.JSONDecoder().raw_decode(_to_json(page[match.start():]))[0]
    if match := SEARCH_DATA.search(page):
        return json.loads(json.loads(_to_json(match[0])))
    return None


def transform(response):
    """Extracts the search results from an X search page.

    Args:
        response: The response for https://x.com/search?q=...&f=...

    Returns:
        The list of result entries (posts, people or lists, plus paging cursors); empty when nothing matches.

    Raises:
        ValueError: If X sent the request to its login page.
        IncompletePageError: If the page came without search data.
    """
    if '/onboarding/' in response.url or '/login' in response.url:
        raise ValueError("X did not accept the login. Update auth_token and ct0 in cookies/x_cookies.json")
    data = _search_data(response.text)
    if data is None:
        raise IncompletePageError("X page has no search data")
    timeline = data['data']['search_by_raw_query']['search_timeline']['timeline']
    return next((i['entries'] for i in timeline['instructions'] if 'entries' in i), [])
