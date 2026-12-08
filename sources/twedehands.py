import requests

BASE_URL = "https://www.2dehands.be/lrp/api/search"

class SearchError(RuntimeError):
    pass

def search(term, timeout=25, user_agent="AddFinder/1.0"):
    params = [
        ("attributesByKey[]", "Language:nl-BE"),
        ("attributesByKey[]", "Language:fr-BE"),
        ("limit", "100"),
        ("offset", "0"),
        ("sortBy", "SORT_INDEX"),
        ("sortOrder", "DECREASING"),
        ("viewOptions", "list-view"),
        ("searchInTitleAndDescription", "true"),
        ("query", term),
    ]
    try:
        response = requests.get(
            BASE_URL, params=params, timeout=timeout,
            headers={"User-Agent": user_agent, "Accept": "application/json"}
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise SearchError(f"2dehands request failed for {term!r}: {exc}") from exc

    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict):
        items = None
        for key in ("listings", "items", "results", "ads", "data"):
            value = payload.get(key)
            if isinstance(value, list):
                items = value
                break
            if isinstance(value, dict):
                for nested in ("listings", "items", "results"):
                    if isinstance(value.get(nested), list):
                        items = value[nested]
                        break
            if items is not None:
                break
        if items is None:
            raise SearchError(f"Unrecognized 2dehands response structure for {term!r}")
    else:
        raise SearchError(f"Unexpected 2dehands response type for {term!r}")

    return items
