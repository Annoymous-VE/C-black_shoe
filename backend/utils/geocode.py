"""City name -> map area (bounding box) to search in.

1. OpenStreetMap Nominatim: exact city boundary. Works well locally, but it often
   refuses requests from shared cloud servers (e.g. Render), so it may fail there.
2. US Census Bureau place list (fallback, offline, always works): bundled as
   us_places.csv.gz, built from the 2025 Census Gazetteer "places" file
   (https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html).
   It gives each city's center and land area; the box is a square around the center.
"""
import csv
import gzip
import math
import re
from functools import lru_cache
from pathlib import Path

import httpx

from core import config

PLACES_FILE = Path(__file__).with_name("us_places.csv.gz")

# Box side = SIZE_FACTOR x the side of a square with the city's land area.
# 2.0 matches OpenStreetMap's Orlando box closely (37 x 37 km vs 37 x 30 km).
SIZE_FACTOR = 2.0
MIN_HALF_KM = 6.0  # small towns: still cover the surrounding area

STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA",
    "colorado": "CO", "connecticut": "CT", "delaware": "DE", "district of columbia": "DC",
    "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID", "illinois": "IL",
    "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY", "louisiana": "LA",
    "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI", "minnesota": "MN",
    "mississippi": "MS", "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
    "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY",
    "north carolina": "NC", "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR",
    "pennsylvania": "PA", "rhode island": "RI", "south carolina": "SC", "south dakota": "SD",
    "tennessee": "TN", "texas": "TX", "utah": "UT", "vermont": "VT", "virginia": "VA",
    "washington": "WA", "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY",
    "puerto rico": "PR",
}
# Prefer real cities/towns over census-only areas (CDP) when names collide.
KIND_RANK = {"city": 0, "town": 1, "village": 1, "borough": 1, "municipality": 1}


def _norm(name: str) -> str:
    n = name.lower().replace(".", "").replace("saint ", "st ")
    n = re.sub(r"^ft ", "fort ", n)
    return re.sub(r"[^a-z0-9]+", " ", n).strip()


def _split(city: str) -> tuple[str, str]:
    """'Orlando, FL' / 'Orlando, Florida' / 'Orlando FL' / 'Orlando' -> (name, state)."""
    parts = [p.strip() for p in city.split(",") if p.strip()]
    if len(parts) >= 2:
        name, state = parts[0], parts[1]
    else:
        words = city.strip().split()
        if len(words) > 1 and words[-1].upper() in STATES.values():
            name, state = " ".join(words[:-1]), words[-1]
        else:
            name, state = city.strip(), ""
    state = state.strip()
    state = STATES.get(state.lower(), state.upper()[:2] if state else "")
    return name, state


@lru_cache(maxsize=1)
def _places() -> dict[str, list[dict]]:
    by_name: dict[str, list[dict]] = {}
    with gzip.open(PLACES_FILE, "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            r["lat"], r["lon"], r["land_sqmi"] = float(r["lat"]), float(r["lon"]), float(r["land_sqmi"])
            by_name.setdefault(_norm(r["name"]), []).append(r)
    return by_name


def census_bbox(city: str) -> dict:
    name, state = _split(city)
    key = _norm(name)
    hits = _places().get(key, [])
    if state:
        hits = [h for h in hits if h["state"] == state]
    if not hits:
        # Combined city-county names, e.g. "Nashville-Davidson", "Louisville/Jefferson County"
        hits = [h for k, hs in _places().items() if k.startswith(key + " ")
                for h in hs if (not state or h["state"] == state) and re.search(r"[-/]", h["name"])]
    if not hits:
        raise ValueError(f"City not found: {city}. Try the form 'City, ST', e.g. 'Orlando, FL'.")
    best = min(hits, key=lambda h: (KIND_RANK.get(h["kind"], 5), -h["land_sqmi"]))
    side_km = math.sqrt(best["land_sqmi"] * 2.58999) * SIZE_FACTOR
    half_km = max(side_km / 2, MIN_HALF_KM)
    dlat = half_km / 111.0
    dlon = half_km / (111.0 * math.cos(math.radians(best["lat"])))
    return {"name": f"{best['name']}, {best['state']} (US Census)",
            "xmin": best["lon"] - dlon, "xmax": best["lon"] + dlon,
            "ymin": best["lat"] - dlat, "ymax": best["lat"] + dlat}


def nominatim_bbox(city: str) -> dict:
    r = httpx.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": city, "format": "json", "limit": 1, "countrycodes": "us"},
        headers={"User-Agent": config.USER_AGENT},
        timeout=8,
    )
    r.raise_for_status()
    hits = r.json()
    if not hits:
        raise ValueError(f"City not found: {city}")
    s, n, w, e = map(float, hits[0]["boundingbox"])
    return {"name": hits[0]["display_name"], "xmin": w, "xmax": e, "ymin": s, "ymax": n}


def city_bbox(city: str) -> dict:
    """OpenStreetMap first (most exact); Census list if it refuses or fails."""
    try:
        return nominatim_bbox(city)
    except (httpx.HTTPError, ValueError, KeyError):
        return census_bbox(city)
