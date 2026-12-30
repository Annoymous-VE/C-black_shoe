"""Step 5: where leads are stored. CSV now; a Google Sheet later with the same methods."""
import csv
from pathlib import Path

from core import config
from utils.dedupe import keys_for

# "Other Phone" is filled only when Google Maps and the map data disagree
# (Phone Status then says "Needs check (numbers differ)").
LEAD_COLUMNS = ["Business", "Trade", "City", "Phone", "Other Phone", "Phone Status",
                "Website", "Why Chosen", "Added On"]
SEEN_COLUMNS = ["keys", "outcome", "date"]


class CsvSink:
    def __init__(self, leads: Path = config.LEADS_CSV, seen: Path = config.SEEN_CSV):
        self.leads, self.seen = leads, seen
        leads.parent.mkdir(parents=True, exist_ok=True)
        for path, cols in ((leads, LEAD_COLUMNS), (seen, SEEN_COLUMNS)):
            if not path.exists():
                with path.open("w", newline="", encoding="utf-8") as f:
                    csv.writer(f).writerow(cols)
        self._upgrade_columns()

    def _upgrade_columns(self) -> None:
        """If the leads file was made with older columns, rewrite it with the
        current ones (new columns left blank, existing values kept)."""
        with self.leads.open(encoding="utf-8") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames == LEAD_COLUMNS:
                return
            rows = list(reader)
        with self.leads.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, LEAD_COLUMNS, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)

    def existing_keys(self) -> set[str]:
        """Keys of every business checked before, plus whatever is in the leads file
        (so a lead someone typed into the sheet by hand is also never added again)."""
        keys: set[str] = set()
        with self.seen.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                keys.update(k for k in row["keys"].split(" ") if k)
        with self.leads.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                keys |= keys_for({"id": "", "name": row["Business"], "phone": row["Phone"],
                                  "website": row["Website"], "locality": row["City"].split(",")[0]})
                if row.get("Other Phone"):
                    keys |= keys_for({"id": "", "name": "", "phone": row["Other Phone"]})
        keys.discard("id:")
        return keys

    def append(self, row: dict) -> None:
        with self.leads.open("a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, LEAD_COLUMNS).writerow(row)

    def mark_seen(self, keys: set[str], outcome: str, day: str) -> None:
        with self.seen.open("a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow([" ".join(sorted(keys)), outcome, day])


# Later: class GoogleSheetSink with the same existing_keys / append / mark_seen,
# using gspread + a service account; "Leads" tab and a hidden "Seen" tab.
