"""Checks that a symbol is a real NSE-listed share, using NSE's own list."""
import csv
import difflib
import io
import time
from pathlib import Path

import httpx2

URL = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
CACHE = Path(__file__).resolve().parent.parent / "data_cache" / "EQUITY_L.csv"
MAX_AGE = 7 * 24 * 3600   # refresh the list weekly
RETRY_AFTER = 600         # after a failed download, wait before trying again

_names: set[str] | None = None
_next_try = 0.0


def parse(text: str) -> set[str]:
    """NSE's column names carry stray spaces, so they are trimmed."""
    found = set()
    for row in csv.DictReader(io.StringIO(text)):
        row = {(k or "").strip(): (v or "").strip() for k, v in row.items()}
        if row.get("SYMBOL"):
            found.add(row["SYMBOL"].upper())
    return found


def _download() -> str | None:
    try:
        response = httpx2.get(
            URL, timeout=20, follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        response.raise_for_status()
        return response.text
    except httpx2.HTTPError:
        return None


def listed_symbols() -> set[str] | None:
    """All NSE symbols, or None when the list cannot be had."""
    global _names, _next_try
    if _names is not None:
        return _names
    if time.time() < _next_try:
        return None

    fresh = CACHE.exists() and time.time() - CACHE.stat().st_mtime < MAX_AGE
    text = CACHE.read_text(encoding="utf-8") if fresh else _download()
    if text and not fresh:
        CACHE.parent.mkdir(exist_ok=True)
        CACHE.write_text(text, encoding="utf-8")
    if text is None and CACHE.exists():  # an old list beats none
        text = CACHE.read_text(encoding="utf-8")

    _names = parse(text) if text else None
    if not _names:
        _names, _next_try = None, time.time() + RETRY_AFTER
    return _names


def unlisted_hint(symbol: str) -> str | None:
    """Explains why a symbol is not on NSE's current list, or None if it is
    listed (or the list is unavailable). A delisted, merged or renamed company
    is missing from the list but may still have old prices, so this is a
    warning and not an error."""
    names = listed_symbols()
    if names is None or symbol in names:
        return None
    close = difflib.get_close_matches(symbol, names, n=3, cutoff=0.7)
    hint = f" Did you mean {', '.join(close)}?" if close else ""
    return f"{symbol} is not on NSE's current list of listed shares.{hint}"