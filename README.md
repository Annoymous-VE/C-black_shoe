# Lead Finder (demo)

Finds local trade businesses (roofers, plumbers, HVAC, …) in a US city whose website is weak or missing, checks their phone number, and adds **only new** ones to a lead sheet (CSV for now).

## Folder layout

```
black_shoe/
├── backend/
│   ├── main.py          API endpoints (run, trades, leads, history, CSV download)
│   ├── core/config.py   settings (.env) and the trade list
│   ├── utils/           pipeline steps: search, dedupe, qualify, verify_phone, sinks, history, pipeline
│   ├── data/            leads.csv, seen.csv, search_history.csv, cache/ (created on first run, not in git)
│   ├── static/          old single-file page (served at /)
│   ├── .env.example     copy to .env and add your keys (.env is not in git)
│   ├── requirements.txt
│   └── start.bat
├── frontend/            React + Vite UI
└── Refernces/           internal background documents (not in git)
```

## Run it

**1. Backend** (runs in its own virtual environment, `backend/.venv`, so its packages never mix with the system Python's):
```
cd backend
copy .env.example .env        # then add your Serper key (see "Keys" below)
start.bat                     # creates .venv + installs packages the first time, then starts the server
```
Manual equivalent:
```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m uvicorn main:app --port 8000
```

**2. Frontend** (in a second terminal):
```
cd frontend
npm install
npm run build        # then open http://localhost:8000/ui/  (served by the backend)
# or, while changing the UI:
npm run dev          # http://localhost:5173/ui/  (API calls go to the backend on :8000)
```
The backend must be running on port 8000 in both cases. The UI has a trade dropdown grouped as Home building / Home improvement / Service trades, live progress through the 5 steps, the new leads, the full lead sheet, and the search history. Each search shows how many businesses are left; "Run again" refills the form, and "Used up" means nothing is left to check.

The old single-file page is still at http://localhost:8000/.

The first search in a new city downloads that city's map data (about 30 s). Later searches in the same city take seconds.

Command-line version (from `backend/`): `.venv\Scripts\python.exe -m utils.pipeline Roofer "Orlando, FL" 10`

## Search history

`backend/data/search_history.csv` logs every run: trade, city, found, duplicates, rejected, saved, and how many businesses are still left to check.

## What each step uses

| Step | How |
|---|---|
| 1. Search trade + city | The city's map area comes from OpenStreetMap (exact boundary). When OpenStreetMap refuses the request, as it often does on shared cloud servers like Render, the bundled US Census city list (`backend/utils/us_places.csv.gz`) is used instead. Then [Overture Maps](https://docs.overturemaps.org/) places (free, open data) are read with DuckDB, keeping open businesses that have a phone and confidence ≥ 0.6. |
| 2. Already in the sheet? | Each business is matched on Overture ID, phone (E.164), own website domain, and name + city. A match on **any** one means skip. `data/seen.csv` remembers every business checked, rejected ones included, so each run brings new ones. |
| 3. Suitable? | Kept if: no website; only a Facebook/Yelp/Wix page; site down; domain not working; no HTTPS; not mobile-friendly; © older than 5 years; or very thin content. Rejected if the site looks modern. |
| 4. Phone check | The format is checked first (libphonenumber). Then the business is looked up on the live map listing via **Serper** or **Google Places**. Same number → `Verified`. Different number → the listing's number is used and marked `Needs check`. Permanently closed → dropped. If the listing shows a different website, that site is judged instead. Optional **Twilio Lookup** confirms the line is real (~$0.008 each). |
| 5. Save | `data/leads.csv` with 9 columns: Business, Trade, City, Phone, Other Phone, Phone Status, Website, Why Chosen, Added On. When the map data and Google Maps show different numbers, Phone holds Google's number, Other Phone holds the other one, and the status reads `Needs check (numbers differ)`. |

## Keys (`.env`)

- `PHONE_PROVIDER=serper` with `SERPER_API_KEY`: get a key at serper.dev (free credits on signup).
- `PHONE_PROVIDER=google` with `GOOGLE_PLACES_API_KEY`: needs a Google Cloud project with "Places API (New)" enabled. Requests that include phone fields are billed at Google's highest Places price tier.
- With no key, numbers are only format-checked and every lead is marked `Needs check (no lookup key set)`.
- `USE_TWILIO=true` with `TWILIO_SID` / `TWILIO_TOKEN` adds the paid line check.

## Moving to Google Sheets later

All storage goes through `CsvSink` in `backend/utils/sinks.py` (`existing_keys`, `append`, `mark_seen`). Write a `GoogleSheetSink` with the same three methods, using `gspread` and a service account: a "Leads" tab plus a hidden "Seen" tab. Then pass it to `utils.pipeline.run(..., sink=...)`.

## Adding a trade

Add it to `TRADES` in `backend/core/config.py`, under its group: the Overture `taxonomy.primary` values to search (e.g. `roofing`, `hvac_service`) and the words expected in its Google Maps category.
