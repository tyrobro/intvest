from datetime import date
from pathlib import Path

import pandas as pd
import yfinance as yf
import re

CACHE_DIR = Path(__file__).resolve().parent.parent / "data_cache"
PRICES = ["open", "high", "low", "close"]
COLUMNS = PRICES + ["volume", "dividends", "splits"]
CACHE_VERSION = "v2"  # v1 files were adjusted for dividends and had no corporate actions


def standardise(raw: pd.DataFrame) -> pd.DataFrame:
    """Prices are adjusted for splits and bonuses only, like the charts most
    traders use. Dividends come separately, as cash per share on the ex-date."""
    df = raw.rename(columns=str.lower).rename(columns={"stock splits": "splits"})
    for column in ("dividends", "splits"):
        if column not in df:
            df[column] = 0.0
    df = df[COLUMNS].copy()
    df.index = pd.DatetimeIndex(df.index.date, name="date")
    return df


def download(ticker: str, start: str, end: str) -> pd.DataFrame:
    """Download daily candles for an exact Yahoo ticker. The end date is excluded."""
    raw = yf.Ticker(ticker).history(
        start=start, end=end, interval="1d", auto_adjust=False, actions=True
    )
    if raw.empty:
        raise ValueError(f"No data for {ticker}. Check the symbol and dates.")
    return standardise(raw)


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df[~df.index.duplicated()].sort_index().dropna()
    return df[(df[PRICES] > 0).all(axis=1)]


def load_prices(ticker: str, start: str, end: str | None = None,
                refresh: bool = False) -> pd.DataFrame:
    """The ticker is used exactly as given: RELIANCE.NS, AAPL, GC=F, BTC-USD."""
    ticker = ticker.strip().upper()
    today = date.today().isoformat()
    end = min(end or today, today)  # never include today's unfinished candle
    safe = re.sub(r"[^A-Z0-9._-]", "_", ticker)  # it becomes part of a file name
    path = CACHE_DIR / f"{safe}_{start}_{end}_{CACHE_VERSION}.csv"

    if path.exists() and not refresh:
        return pd.read_csv(path, index_col="date", parse_dates=True)

    df = clean(download(ticker, start, end))
    CACHE_DIR.mkdir(exist_ok=True)
    df.to_csv(path)
    return df