import json
import re

from helpers.logger import setup_logger, log_exception

logger = setup_logger(__name__)

PAGE_DATA = re.compile(r'<script\b[^>]*\btype=["\']text/mfe-initial-data["\'][^>]*>(.*?)</script>', re.S)

def transform(response):
    """Extracts JSON data from a Shopee response.

    This function parses the HTML content of the response, locates a specific script tag containing JSON data, and returns the parsed JSON object.

    Args:
        response: The response object containing the HTML content.

    Returns:
        The parsed JSON object extracted from the script tag.

    Raises:
        ValueError: If no script tag with the specified type is found.
    """
    match = PAGE_DATA.search(response.text)
    if match is None:
        raise log_exception(logger.error, ValueError("No script tag found with type 'text/mfe-initial-data'"))
    return json.loads(match[1])
