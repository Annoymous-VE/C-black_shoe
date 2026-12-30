"""Step 1: find businesses of one trade in one city (Overture Maps + DuckDB)."""
import json
import re

import duckdb
import httpx

from core import config


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def geocode_city(city: str) -> dict:
    """City name -> bounding box, via OpenStreetMap Nominatim (cached on disk)."""
    config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = config.CACHE_DIR / f"geo_{_slug(city)}.json"
    if path.exists():
        return json.loads(path.read_text())
    r = httpx.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": city, "format": "json", "limit": 1, "countrycodes": "us"},
        headers={"User-Agent": config.USER_AGENT},
        timeout=15,
    )
    r.raise_for_status()
    hits = r.json()
    if not hits:
        raise ValueError(f"City not found: {city}")
    s, n, w, e = map(float, hits[0]["boundingbox"])
    geo = {"name": hits[0]["display_name"], "xmin": w, "xmax": e, "ymin": s, "ymax": n}
    path.write_text(json.dumps(geo))
    return geo


def _city_parquet(city: str, geo: dict) -> str:
    """Download all home-service places in the city's bbox once, cache as parquet."""
    path = config.CACHE_DIR / f"places_{_slug(city)}_{config.OVERTURE_RELEASE}.parquet"
    if path.exists():
        return str(path)
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';")
    cats = ", ".join(f"'{c}'" for c in config.BASIC_CATEGORIES)
    con.execute(
        f"""
        COPY (
          SELECT id, names.primary AS name, taxonomy.primary AS category,
                 phones, websites, operating_status, confidence, addresses
          FROM read_parquet('{config.OVERTURE_PLACES}', hive_partitioning=1)
          WHERE bbox.xmin BETWEEN ? AND ? AND bbox.ymin BETWEEN ? AND ?
            AND basic_category IN ({cats})
        ) TO '{path.as_posix()}' (FORMAT parquet)
        """,
        [geo["xmin"], geo["xmax"], geo["ymin"], geo["ymax"]],
    )
    return str(path)


def find_places(trade: str, city: str) -> list[dict]:
    """Open businesses of `trade` in `city` that have a phone, best first."""
    geo = geocode_city(city)
    parquet = _city_parquet(city, geo)
    cats = config.TRADE_CATEGORIES[trade]
    con = duckdb.connect()
    rows = con.execute(
        f"""
        SELECT id, name, category, phones[1] AS phone,
               websites[1] AS website, confidence,
               addresses[1].locality AS locality, addresses[1].region AS region
        FROM read_parquet('{parquet}')
        WHERE category IN ({", ".join("?" for _ in cats)})
          AND len(phones) > 0
          AND coalesce(operating_status, 'open') = 'open'
          AND coalesce(confidence, 0) >= ?
        ORDER BY confidence DESC, id
        """,
        [*cats, config.MIN_CONFIDENCE],
    ).fetchall()
    cols = ["id", "name", "category", "phone", "website", "confidence", "locality", "region"]
    return [dict(zip(cols, r)) for r in rows]
