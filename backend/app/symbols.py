"""Checks that a symbol is a real NSE-listed share or ETF, using NSE's own lists."""
import csv
import difflib
import io
import time
from pathlib import Path

import httpx2

BASE = "https://nsearchives.nseindia.com/content/equities/"
CACHE_DIR = Path(__file__).resolve().parent.parent / "data_cache"
MAX_AGE = 7 * 24 * 3600   # refresh the lists weekly
RETRY_AFTER = 600         # after a failed download, wait before trying again

# Common ETFs, in case NSE's ETF list cannot be downloaded.
BUILTIN_ETFS = {
    "NIFTYBEES", "BANKBEES", "JUNIORBEES", "GOLDBEES", "SILVERBEES",
    "LIQUIDBEES", "ITBEES", "PSUBNKBEES", "CPSEETF", "MON100",
}


def parse(text: str) -> set[str]:
    """NSE's column names carry stray spaces, so they are trimmed."""
    found = set()
    for row in csv.DictReader(io.StringIO(text)):
        row = {(k or "").strip(): (v or "").strip() for k, v in row.items()}
        if row.get("SYMBOL"):
            found.add(row["SYMBOL"].upper())
    return found


class Source:
    """One downloadable list, cached on disk and remembered in memory."""

    def __init__(self, file: str):
        self.url = BASE + file
        self.cache = CACHE_DIR / file
        self.names: set[str] | None = None
        self.next_try = 0.0

    def _download(self) -> str | None:
        try:
            response = httpx2.get(
                self.url, timeout=20, follow_redirects=True,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            response.raise_for_status()
            return response.text
        except httpx2.HTTPError:
            return None

    def get(self) -> set[str] | None:
        if self.names is not None:
            return self.names
        if time.time() < self.next_try:
            return None
        fresh = (self.cache.exists()
                 and time.time() - self.cache.stat().st_mtime < MAX_AGE)
        text = self.cache.read_text(encoding="utf-8") if fresh else self._download()
        if text and not fresh:
            self.cache.parent.mkdir(exist_ok=True)
            self.cache.write_text(text, encoding="utf-8")
        if text is None and self.cache.exists():  # an old list beats none
            text = self.cache.read_text(encoding="utf-8")
        self.names = parse(text) if text else None
        if not self.names:
            self.names, self.next_try = None, time.time() + RETRY_AFTER
        return self.names


_equity = Source("EQUITY_L.csv")
_etfs = Source("eq_etfseclist.csv")


def etf_symbols() -> set[str]:
    return (_etfs.get() or set()) | BUILTIN_ETFS


def listed_symbols() -> set[str] | None:
    """All NSE shares and ETFs, or None when the share list cannot be had."""
    shares = _equity.get()
    return None if shares is None else shares | etf_symbols()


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