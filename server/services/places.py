import json
from functools import lru_cache
from pathlib import Path

import httpx

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "indian_places.json"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"


@lru_cache(maxsize=1)
def load_places() -> list[dict]:
    with DATA_FILE.open("r", encoding="utf-8") as file:
        return json.load(file)


def search_places(query: str, limit: int = 12) -> list[dict]:
    cleaned = query.strip().lower()
    if len(cleaned) >= 3:
        remote = _search_nominatim(cleaned, limit)
        if remote:
            return remote

    places = load_places()
    if not cleaned:
        return places[:limit]

    matches = []
    for place in places:
        haystack = f"{place['name']} {place['state']} {place['hindi']}".lower()
        if cleaned in haystack:
            matches.append(place)
            if len(matches) == limit:
                break
    return matches


def _search_nominatim(query: str, limit: int) -> list[dict]:
    params = {
        "q": query,
        "format": "jsonv2",
        "addressdetails": 1,
        "limit": min(limit, 8),
        "countrycodes": "in",
    }
    headers = {
        "User-Agent": "HindiKundaliApp/0.1",
        "Referer": "http://127.0.0.1:8000",
        "Accept-Language": "hi,en",
    }
    try:
        response = httpx.get(NOMINATIM_URL, params=params, headers=headers, timeout=5)
        response.raise_for_status()
    except httpx.HTTPError:
        return []

    results = []
    seen = set()
    for item in response.json():
        lat = _to_float(item.get("lat"))
        lon = _to_float(item.get("lon"))
        if lat is None or lon is None:
            continue
        address = item.get("address", {})
        name = (
            address.get("city")
            or address.get("town")
            or address.get("village")
            or address.get("suburb")
            or item.get("name")
            or item.get("display_name", "").split(",")[0]
        )
        state = address.get("state") or address.get("county") or ""
        display_name = item.get("display_name", name)
        key = (round(lat, 4), round(lon, 4), name)
        if key in seen:
            continue
        seen.add(key)
        results.append(
            {
                "name": name,
                "hindi": name,
                "state": state,
                "lat": lat,
                "lon": lon,
                "timezone_offset": 5.5,
                "display_name": display_name,
                "source": "openstreetmap",
            }
        )
    return results


def _to_float(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        return None
