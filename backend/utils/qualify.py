"""Step 3: is the business a good prospect? (It needs a better website.)"""
import re
from datetime import date

import httpx

from core import config
from utils.dedupe import SHARED_HOSTS, domain

_VIEWPORT = re.compile(r"<meta[^>]+name=[\"']viewport[\"']", re.I)
_COPYRIGHT = re.compile(r"(?:©|&copy;|copyright)\s*(?:\d{4}\s*[-–]\s*)?(\d{4})", re.I)
OLD_YEAR = date.today().year - 5


def website_weakness(url: str | None) -> str | None:
    """Return why the website is weak (=> good lead), or None if it looks fine."""
    if not url:
        return "No website"
    d = domain(url)
    if d in SHARED_HOSTS:
        return f"Only a {d} page"
    if not url.startswith("http"):
        url = "http://" + url
    try:
        r = httpx.get(url, follow_redirects=True, timeout=config.HTTP_TIMEOUT,
                      headers={"User-Agent": "Mozilla/5.0 (compatible; lead-finder-demo)"})
    except httpx.ConnectError as e:
        return "Website domain not working" if "getaddrinfo" in str(e) else "Website down"
    except httpx.HTTPError:
        return "Website down"
    if r.status_code >= 400:
        # Some sites block bots (403); that is not proof the site is weak.
        return None if r.status_code in (401, 403, 429) else f"Website error ({r.status_code})"
    final = str(r.url)
    if domain(final) in SHARED_HOSTS:
        return f"Website redirects to {domain(final)}"
    html = r.text[:300_000]
    problems = []
    if not final.startswith("https://"):
        problems.append("No HTTPS")
    if not _VIEWPORT.search(html):
        problems.append("Not mobile-friendly")
    years = [int(y) for y in _COPYRIGHT.findall(html) if 1995 <= int(y) <= date.today().year]
    if years and max(years) < OLD_YEAR:
        problems.append(f"Outdated (© {max(years)})")
    if len(re.sub(r"<[^>]+>", " ", html).split()) < 80:
        problems.append("Very thin content")
    return ", ".join(problems) or None
