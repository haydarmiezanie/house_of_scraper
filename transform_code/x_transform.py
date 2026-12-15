import json
import re

from helpers.http_helpers import IncompletePageError

# The search results sit in the page as JSON inside a JavaScript string.
SEARCH_DATA = re.compile(r'"\{\\"data\\":\{\\"search_by_raw_query\\"(?:[^"\\]|\\.)*"')
JS_ESCAPE = re.compile(r'\\(?:x([0-9A-Fa-f]{2})|.)')


def _parse_js_string(literal):
    """Parses the JSON held in a JavaScript string, whose \\x3C escapes are not valid JSON."""
    return json.loads(json.loads(JS_ESCAPE.sub(lambda m: f'\\u00{m[1]}' if m[1] else m[0], literal)))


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
    match = SEARCH_DATA.search(response.text)
    if not match:
        raise IncompletePageError("X page has no search data")
    timeline = _parse_js_string(match[0])['data']['search_by_raw_query']['search_timeline']['timeline']
    return next((i['entries'] for i in timeline['instructions'] if 'entries' in i), [])
