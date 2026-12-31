import time

from helpers.logger import setup_logger, log_exception

logger = setup_logger(__name__)

# Cloudflare sometimes answers a normal request with a "challenge" 403 that clears on its own.
CHALLENGE_RETRIES = 3
CHALLENGE_DELAY = 5  # seconds; the wait grows with each retry: 5, 10, 15


class IncompletePageError(ValueError):
    """Raised by a transform when the page arrived without its data and is worth requesting again."""


def _is_cloudflare_challenge(response):
    """Returns True for a Cloudflare challenge response (403 with header cf-mitigated: challenge)."""
    return response.status_code == 403 and response.headers.get('cf-mitigated', '').lower() == 'challenge'

def make_request(scraper, request_type, url, params, headers, data, payload, cookies, timeout, transform_fn=None):
    """Makes an HTTP request using the provided scraper.

    This function handles both GET and POST requests and raises an exception if the request fails.  It also allows for custom transformation of the response.
    A Cloudflare challenge (403 with cf-mitigated: challenge) is retried up to CHALLENGE_RETRIES times with a growing delay.
    So is a page whose transform raises IncompletePageError. A redirect to X's page for locked accounts is never retried.

    Args:
        scraper: The scraper object to use for making the request.
        request_type: The type of request ('GET' or 'POST').
        url: The URL to make the request to.
        headers: The headers to include in the request.
        data: The data to send in the request body (for POST requests).
        payload: The JSON payload to send in the request body (for POST requests).
        cookies: The cookies to include in the request.
        timeout: The timeout for the request.
        transform_fn: An optional function to transform the response.

    Returns:
        The JSON response from the server, or the transformed response if transform_fn is provided.

    Raises:
        RuntimeError: If the request fails.
    """
    # Validate request type
    try:
        # Validate request type
        for attempt in range(CHALLENGE_RETRIES + 1):
            if request_type == 'GET':
                response = scraper.get(url, params=params, headers=headers, cookies=cookies, timeout=timeout)
            else:
                response = scraper.post(url, headers=headers, data=data, json=payload, cookies=cookies, timeout=timeout)
            if '/account/access' in getattr(response, 'url', ''):
                raise ValueError("X locked this account. Open x.com in a browser to see why, and do not retry")
            last_attempt = attempt == CHALLENGE_RETRIES
            if _is_cloudflare_challenge(response) and not last_attempt:
                reason = "Cloudflare challenge (403)"
            else:
                response.raise_for_status()
                try:
                    return transform_fn(response) if transform_fn else response.json()
                except IncompletePageError as e:
                    if last_attempt:
                        raise
                    reason = str(e)
            wait = CHALLENGE_DELAY * (attempt + 1)
            logger.warning(f"{reason}, retrying in {wait}s ({attempt + 1}/{CHALLENGE_RETRIES}): {url}")
            time.sleep(wait)
    except Exception as e:
        raise log_exception(logger.critical, RuntimeError(f"Request failed: {e}")) from e