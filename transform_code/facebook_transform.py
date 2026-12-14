def transform(response):
    """Transforms a multi-line JSON response into a list of dictionaries.

    This function parses each non-empty line of the response text as a separate JSON object and returns them as a list.
    Facebook answers GraphQL failures (rate limits, expired tokens, bad doc_id) with HTTP 200 and an "errors" list,
    so a chunk that has errors but no data is raised as an error instead of being returned as a result.

    Args:
        response: The response object containing the multi-line JSON data.

    Returns:
        A list of dictionaries, where each dictionary represents a JSON object from a line in the response.

    Raises:
        ValueError: If a chunk contains GraphQL errors and no data.
    """
    import json

    chunks = [json.loads(line) for line in response.text.splitlines() if line.strip()]

    for chunk in chunks:
        if isinstance(chunk, dict) and chunk.get("errors") and not chunk.get("data"):
            messages = "; ".join(
                f"{err.get('message', 'unknown error')} (code {err.get('code', '?')})"
                for err in chunk["errors"]
            )
            raise ValueError(f"Facebook GraphQL error: {messages}")

    return chunks
