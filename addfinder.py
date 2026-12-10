
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path
from datetime import datetime, timezone

import requests
from sources.twedehands import search as search_2dehands, SearchError

ROOT = Path(__file__).parent
CONFIG = json.loads((ROOT / "searches.json").read_text(encoding="utf-8"))
SETTINGS = json.loads((ROOT / "settings.json").read_text(encoding="utf-8"))
SEEN_PATH = ROOT / "seen.json"
RESULTS_PATH = ROOT / "results.json"


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def first(obj, *keys):
    if not isinstance(obj, dict):
        return None
    for key in keys:
        value = obj.get(key)
        if value not in (None, ""):
            return value
    return None


def listing_url(item):
    url = first(item, "vipUrl", "itemUrl", "url", "link")
    if not url:
        return None
    if url.startswith("/"):
        return "https://www.2dehands.be" + url
    if url.startswith("http"):
        return url
    return None


def price_details(item):
    info = first(item, "priceInfo")
    if not isinstance(info, dict):
        info = {}

    price_type = str(
        first(item, "priceType", "price_type")
        or first(info, "priceType", "price_type")
        or ""
    ).upper()

    cents = first(item, "priceCents", "price_cents")
    if cents is None:
        cents = first(info, "priceCents", "price_cents")

    raw = first(item, "price")
    if raw is None:
        raw = first(info, "amount", "value", "displayPrice", "price")

    amount = None

    try:
        if cents is not None:
            amount = float(cents) / 100

        elif isinstance(raw, dict):
            nested_cents = first(raw, "priceCents", "price_cents")
            nested_amount = first(
                raw, "amount", "value", "displayPrice"
            )

            if nested_cents is not None:
                amount = float(nested_cents) / 100
            elif nested_amount is not None:
                amount = float(nested_amount)

        elif isinstance(raw, (int, float)):
            amount = float(raw)

        elif isinstance(raw, str):
            match = re.search(
                r"[\d.,]+",
                raw.replace(".", "").replace(",", ".")
            )
            if match:
                amount = float(match.group())

    except (TypeError, ValueError):
        amount = None

    def euro(value):
        rendered = (
            f"{value:,.2f}"
            .replace(",", "X")
            .replace(".", ",")
            .replace("X", ".")
        )

        if rendered.endswith(",00"):
            rendered = rendered[:-3]

        return f"€ {rendered}"

    if price_type in ("FAST_BID", "BID"):
        label = "Bieden"

    elif price_type == "MIN_BID":
        label = (
            f"Bieden vanaf {euro(amount)}"
            if amount is not None
            else "Bieden"
        )

    elif price_type == "SEE_DESCRIPTION":
        label = "Zie omschrijving"

    elif price_type in ("ON_REQUEST", "ASKING"):
        label = "Prijs overeen te komen"

    elif price_type == "FREE":
        label = "Gratis"

    elif price_type in ("EXCHANGE", "TRADE"):
        label = "Ruilen"

    elif amount is not None:
        label = euro(amount)

    else:
        label = "Prijs niet vermeld"

    return amount, label


def price_value(item):
    return price_details(item)[0]


def coordinates(item):
    """Return coordinates only when explicitly present in the listing payload."""
    def walk(value):
        if isinstance(value, dict):
            lat = first(value, "latitude", "lat")
            lon = first(value, "longitude", "lon", "lng")

            if lat is not None and lon is not None:
                try:
                    return float(lat), float(lon)
                except (TypeError, ValueError):
                    pass

            for child in value.values():
                found = walk(child)
                if found:
                    return found

        elif isinstance(value, list):
            for child in value:
                found = walk(child)
                if found:
                    return found

        return None

    return walk(item)


def haversine(a, b):
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    h = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return 6371 * 2 * math.asin(math.sqrt(h))


def profile_matches(profile, item):
    title = str(first(item, "title", "name", "subject") or "")
    description = str(
        first(item, "description", "subtitle") or ""
    )

    text = (title + " " + description).casefold()

    if not any(
        term.casefold() in text
        for term in profile.get("terms", [])
    ):
        return False

    if any(
        term.casefold() in text
        for term in profile.get("exclude", [])
    ):
        return False

    url = listing_url(item)
    prefix = profile.get("category_prefix")

    if prefix and (not url or not url.startswith(prefix)):
        return False

    price = price_value(item)

    if profile.get("min_price") is not None:
        if price is None or price < profile["min_price"]:
            return False

    if profile.get("max_price") is not None:
        if price is None or price > profile["max_price"]:
            return False

    if profile.get("radius_km") is not None:
        coords = coordinates(item)
        center = profile.get("center_coordinates")

        if not coords or not center:
            return False

        if haversine(coords, tuple(center)) > float(
            profile["radius_km"]
        ):
            return False

    return True


def notify(profile, listing):
    # Telegram may intentionally be disabled for a profile.
    if not profile.get("telegram", True):
        print(
            f"Telegram disabled for profile: {profile['name']}"
        )
        return

    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not token or not chat_id:
        raise RuntimeError(
            "Telegram secrets ontbreken in GitHub Actions."
        )

    title = listing["title"][:180]
    price_label = (
        listing.get("price_label") or "Prijs niet vermeld"
    )

    message = (
        f"🔎 AddFinder · {profile['name']}\n"
        f"{price_label}\n"
        f"{title}\n"
        f"{listing['url']}"
    )

    response = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={
            "chat_id": chat_id,
            "text": message,
            "disable_web_page_preview": False
        },
        timeout=20
    )

    if response.status_code != 200:
        try:
            detail = response.json().get("description", "")
        except Exception:
            detail = response.text[:500]

        raise RuntimeError(
            f"Telegram sendMessage HTTP "
            f"{response.status_code}: {detail}"
        )

    payload = response.json()

    if not payload.get("ok"):
        raise RuntimeError(
            "Telegram API rejected the notification"
        )


def main():
    seen = load_json(SEEN_PATH, {"ids": []})
    seen_ids = set(seen.get("ids", []))

    all_results = load_json(
        RESULTS_PATH,
        {"updated_at": None, "items": []}
    )

    collected = []
    errors = []

    for profile in CONFIG.get("searches", []):
        if not profile.get("enabled"):
            continue

        for term in dict.fromkeys(profile.get("terms", [])):
            try:
                items = search_2dehands(
                    term,
                    timeout=SETTINGS.get(
                        "request_timeout_seconds", 25
                    ),
                    user_agent=SETTINGS.get(
                        "user_agent", "AddFinder/1.0"
                    )
                )

            except SearchError as exc:
                errors.append(str(exc))
                continue

            for item in items:
                url = listing_url(item)

                if not url or not profile_matches(profile, item):
                    continue

                raw_id = (
                    first(item, "itemId", "id", "objectId")
                    or url
                )

                listing_id = hashlib.sha256(
                    str(raw_id).encode()
                ).hexdigest()[:24]

                unique_id = f"{profile['id']}:{listing_id}"

                title = str(
                    first(item, "title", "name", "subject")
                    or "Advertentie"
                )

                amount, price_label = price_details(item)

                entry = {
                    "id": unique_id,
                    "profile_id": profile["id"],
                    "profile_name": profile["name"],
                    "title": title,
                    "url": url,
                    "price": amount,
                    "price_label": price_label,
                    "found_at": datetime.now(
                        timezone.utc
                    ).isoformat()
                }

                collected.append(entry)

                if unique_id not in seen_ids:
                    try:
                        notify(profile, entry)

                        # Only mark as seen after successful notification.
                        seen_ids.add(unique_id)

                    except Exception as exc:
                        errors.append(
                            f"Notification failed for {url}: {exc}"
                        )

    # Do not update state if a search or notification failed.
    if errors:
        print("\n".join(errors), file=sys.stderr)

        print(
            f"AddFinder stopped without updating state "
            f"({len(errors)} error(s)).",
            file=sys.stderr
        )

        return 1

    merged = {
        x["id"]: x
        for x in all_results.get("items", [])
    }

    for item in collected:
        merged[item["id"]] = item

    limit = int(SETTINGS.get("results_limit", 300))

    sorted_items = sorted(
        merged.values(),
        key=lambda x: x.get("found_at", ""),
        reverse=True
    )[:limit]

    RESULTS_PATH.write_text(
        json.dumps(
            {
                "updated_at": datetime.now(
                    timezone.utc
                ).isoformat(),
                "items": sorted_items
            },
            ensure_ascii=False,
            indent=2
        ) + "\n",
        encoding="utf-8"
    )

    SEEN_PATH.write_text(
        json.dumps(
            {"ids": sorted(seen_ids)},
            indent=2
        ) + "\n",
        encoding="utf-8"
    )

    print(
        f"AddFinder completed: "
        f"{len(collected)} matching profile/listing pairs."
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
