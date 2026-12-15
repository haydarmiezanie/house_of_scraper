from helpers.logger import setup_logger, log_exception

logger = setup_logger(__name__)


def transform(response):
    """Extracts the 'itemList' from a TikTok API response.

    TikTok answers rejected requests with HTTP 200 and either an empty body or a
    JSON body that only holds a status code, so both cases are reported here.

    Args:
        response: The HTTP response object from the TikTok API.

    Returns:
        list: The list of items from the response.

    Raises:
        ValueError: If the body is empty or has no 'itemList'.
    """
    if not response.text.strip():
        raise log_exception(logger.error, ValueError("TikTok returned an empty response"))
    body = response.json()
    if 'itemList' not in body:
        code = body.get('statusCode', body.get('status_code'))
        raise log_exception(logger.error, ValueError(f"TikTok returned no itemList (status code {code})"))
    return body['itemList']
