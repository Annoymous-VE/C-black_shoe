"""Search history: which trade + city searches give leads, and which are used up."""
import csv
from datetime import datetime

from core import config

COLUMNS = ["When", "Trade", "City", "Found", "Duplicates", "Rejected", "Saved", "Remaining"]


def record_search(trade: str, city: str, stats: dict) -> None:
    path = config.HISTORY_CSV
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(COLUMNS)
        w.writerow([datetime.now().strftime("%Y-%m-%d %H:%M"), trade, city,
                    stats["found"], stats["duplicates"], stats["rejected"],
                    stats["saved"], stats["remaining"]])


def search_summary() -> list[dict]:
    """One row per trade + city, newest first: total saved and what's left now.

    "Remaining" is from the latest run of that search, so it shows whether the
    search is worth repeating ("0" = used up).
    """
    if not config.HISTORY_CSV.exists():
        return []
    by_search: dict[tuple, dict] = {}
    with config.HISTORY_CSV.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            key = (r["Trade"], r["City"].strip().lower())
            s = by_search.setdefault(key, {"trade": r["Trade"], "city": r["City"],
                                           "runs": 0, "saved": 0})
            s["runs"] += 1
            s["saved"] += int(r["Saved"])
            s["remaining"] = int(r["Remaining"])
            s["last_run"] = r["When"]
    return sorted(by_search.values(), key=lambda s: s["last_run"], reverse=True)
