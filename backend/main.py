"""Lead Finder API.  Run from backend/:  python -m uvicorn main:app --port 8000

React UI: http://localhost:8000/ui/   Old single-file page: http://localhost:8000/
"""
import csv
import json
import threading

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from core import config
from utils.history import search_summary
from utils.pipeline import run
from utils.sinks import CsvSink

app = FastAPI(title="Lead Finder")

if config.FRONTEND_URLS:
    app.add_middleware(CORSMiddleware, allow_origins=config.FRONTEND_URLS,
                       allow_methods=["GET"], allow_headers=["*"])

# React UI (frontend/), once built with `npm run build`, is served at /ui.
_UI_DIST = config.BASE_DIR.parent / "frontend" / "dist"
if _UI_DIST.exists():
    app.mount("/ui", StaticFiles(directory=_UI_DIST, html=True), name="ui")
_lock = threading.Lock()  # one run at a time, so two runs can't save the same business


@app.get("/")
def index():
    return FileResponse(config.BASE_DIR / "static" / "index.html")


@app.get("/trades")
def trades():
    return list(config.TRADE_CATEGORIES)


@app.get("/trade-groups")
def trade_groups():
    """{"Home building": ["General contractor", "Roofer", ...], ...}"""
    return config.TRADE_GROUPS


@app.get("/history")
def history():
    return search_summary()


@app.get("/leads")
def leads():
    """The whole lead sheet as JSON rows, newest first."""
    CsvSink()
    with config.LEADS_CSV.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))[::-1]


@app.get("/run")
def run_search(trade: str, city: str, want: int = 10):
    if trade not in config.TRADE_CATEGORIES:
        raise HTTPException(400, "Unknown trade")
    want = max(1, min(want, 50))

    def stream():
        if not _lock.acquire(blocking=False):
            yield _sse({"type": "error", "msg": "Another search is running; try again in a moment"})
            return
        try:
            for ev in run(trade, city, want):
                yield _sse(ev)
        except Exception as e:  # show the problem on the page instead of a dead stream
            yield _sse({"type": "error", "msg": f"{e.__class__.__name__}: {e}"})
        finally:
            _lock.release()

    return StreamingResponse(stream(), media_type="text/event-stream")


@app.get("/leads.csv")
def download():
    CsvSink()  # makes sure the file exists
    return FileResponse(config.LEADS_CSV, filename="leads.csv", media_type="text/csv")


def _sse(ev: dict) -> str:
    return f"data: {json.dumps(ev)}\n\n"
