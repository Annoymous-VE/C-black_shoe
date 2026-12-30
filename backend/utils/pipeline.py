"""One run of the flow: search -> skip seen -> suitable? -> verify phone -> save.

Yields progress events (dicts) so the web page can show them live.
CLI (from backend/):  python -m utils.pipeline Roofer "Orlando, FL" 10
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from utils.dedupe import domain, keys_for
from utils.history import record_search
from utils.qualify import website_weakness
from utils.search import find_places
from utils.sinks import CsvSink
from utils.verify_phone import get_provider, verify

BATCH = 8  # websites checked in parallel


def run(trade: str, city: str, want: int = 10, sink=None):
    sink = sink or CsvSink()
    today = date.today().isoformat()
    stats = {"found": 0, "duplicates": 0, "rejected": 0, "saved": 0}
    provider = get_provider()
    yield {"type": "log", "msg": f"Phone check: {provider.label if provider else 'format only (no API key set)'}"}

    yield {"type": "log", "msg": f"Searching Overture Maps for {trade} in {city}…"}
    places = find_places(trade, city)
    stats["found"] = len(places)
    yield {"type": "log", "msg": f"Found {len(places)} open {trade.lower()} businesses with a phone"}

    seen = sink.existing_keys()
    this_run: set[str] = set()
    fresh, before, twice = [], 0, 0
    for p in places:
        k = keys_for(p)
        if k & seen:
            before += 1
        elif k & this_run:
            twice += 1  # same business listed twice (or a chain sharing one number)
        else:
            this_run |= k
            p["_keys"] = k
            fresh.append(p)
    stats["duplicates"] = before + twice
    yield {"type": "log", "msg": f"Skipped {before} already in the sheet / checked before, "
                                 f"{twice} listed twice; {len(fresh)} new to check"}

    with ThreadPoolExecutor(BATCH) as pool:
        for i in range(0, len(fresh), BATCH):
            if stats["saved"] >= want:
                break
            batch = fresh[i:i + BATCH]
            weaknesses = list(pool.map(lambda p: website_weakness(p["website"]), batch))
            for p, weak in zip(batch, weaknesses):
                if stats["saved"] >= want:
                    break  # left unchecked, so it stays available for the next run
                if weak is None:
                    stats["rejected"] += 1
                    sink.mark_seen(p["_keys"], "strong_website", today)
                    yield {"type": "skip", "name": p["name"], "why": "Website already good"}
                    continue
                place_city = ", ".join(x for x in (p["locality"], (p["region"] or "").removeprefix("US-")) if x)
                check = verify(p, place_city or city, provider, trade)
                phone, reject, listing_site = check.phone, check.reject, check.listing_site
                website = p["website"] or ""
                if phone and listing_site and domain(listing_site) != domain(website):
                    # The live listing shows a different site than Overture's (often a
                    # dead old domain). Judge the business by the site it uses today.
                    website, weak = listing_site, website_weakness(listing_site)
                    if weak is None:
                        phone, reject = None, "strong_website"
                if phone is None:
                    stats["rejected"] += 1
                    sink.mark_seen(p["_keys"], reject, today)
                    yield {"type": "skip", "name": p["name"],
                           "why": "Website already good" if reject == "strong_website" else reject.replace("_", " ")}
                    continue
                row = {"Business": p["name"], "Trade": trade, "City": place_city or city,
                       "Phone": phone, "Other Phone": check.other_phone,
                       "Phone Status": check.status, "Website": website,
                       "Why Chosen": weak, "Added On": today}
                sink.append(row)
                sink.mark_seen(p["_keys"] | {f"phone:{phone}"}, "saved", today)  # both numbers
                stats["saved"] += 1
                yield {"type": "lead", "row": row}

    # Businesses never checked yet: what the next run of this search can still use.
    stats["remaining"] = len(fresh) - stats["rejected"] - stats["saved"]
    if stats["saved"] < want:
        yield {"type": "log", "msg": "No more new businesses for this search; try another trade or city"}
    record_search(trade, city, stats)
    yield {"type": "done", "stats": stats}


if __name__ == "__main__":
    trade, city = sys.argv[1], sys.argv[2]
    want = int(sys.argv[3]) if len(sys.argv) > 3 else 10
    for ev in run(trade, city, want):
        if ev["type"] == "lead":
            r = ev["row"]
            print(f"+ {r['Business']} | {r['Phone']} | {r['Phone Status']} | {r['Why Chosen']}")
        elif ev["type"] == "skip":
            print(f"- {ev['name']}: {ev['why']}")
        else:
            print(ev.get("msg") or ev.get("stats"))
