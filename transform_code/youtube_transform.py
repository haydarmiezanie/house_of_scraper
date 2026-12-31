def transform(response):
    """Returns the items of a YouTube Data API response; empty when nothing matches."""
    return response.json().get('items', [])
