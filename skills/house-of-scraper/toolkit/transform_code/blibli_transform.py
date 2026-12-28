def transform(response):
    """Returns the product from Blibli's answer."""
    return response.json()['data']
