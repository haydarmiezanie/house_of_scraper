from helpers.http_helpers import IncompletePageError

CACHE_MARKER = 'window.__cache='


def _resolve(value, cache):
    """Rebuilds a nested object from Tokopedia's Apollo cache, where entries point to each other by id."""
    if isinstance(value, list):
        return [_resolve(item, cache) for item in value]
    if not isinstance(value, dict):
        return value
    if value.get('type') == 'id' and 'id' in value:
        return _resolve(cache.get(value['id']), cache)
    if value.get('type') == 'json' and 'json' in value:
        return value['json']
    return {key: _resolve(item, cache) for key, item in value.items() if key != '__typename'}


def transform(response):
    """Extracts the product from a Tokopedia product page.

    The page embeds its data as JSON in window.__cache. Tokopedia sometimes sends
    the page without it, so that case is reported as an IncompletePageError and retried.

    Args:
        response: The response object containing the HTML content.

    Returns:
        dict: "basicInfo" (shop, sold count, rating, ...) and "components" (price, stock, variants, ...).

    Raises:
        IncompletePageError: If the page has no product data.
    """
    import json

    _, marker, rest = response.text.partition(CACHE_MARKER)
    cache = json.JSONDecoder().raw_decode(rest)[0] if marker else {}
    root = cache.get('ROOT_QUERY', {})
    product = next((_resolve(root[key], cache) for key in root if key.startswith('pdpMainInfo(')), None)
    if not product:
        raise IncompletePageError("Tokopedia page has no product data")
    return {'basicInfo': product['data']['basicInfo'], 'components': product['components']}
