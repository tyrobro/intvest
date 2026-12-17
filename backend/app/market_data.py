from datetime import date
from pathlib import Path

import pandas as pd
import yfinance as yf

CACHE_DIR = Path(__file__).resolve().parent.parent / "data_cache"
PRICES = ["open", "high", "low", "close"]


def download(symbol: str, start: str, end: str) -> pd.DataFrame:
    """Download adjusted daily NSE candles. The end date is excluded."""
    raw = yf.Ticker(f"{symbol}.NS").history(
        start=start, end=end, interval="1d", auto_adjust=True
    )
    if raw.empty:
        raise ValueError(f"No data for {symbol}. Check the symbol and dates.")
    df = raw.rename(columns=str.lower)[PRICES + ["volume"]]
    df.index = pd.DatetimeIndex(df.index.date, name="date")
    return df


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df[~df.index.duplicated()].sort_index().dropna()
    return df[(df[PRICES] > 0).all(axis=1)]


def suspicious_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Rows worth checking by hand. They are reported, not removed."""
    bad = (
        (df["high"] < df[PRICES].max(axis=1) * 0.999)
        | (df["low"] > df[PRICES].min(axis=1) * 1.001)
        | (df["close"].pct_change().abs() > 0.25)
        | (df["volume"] == 0)
    )
    return df[bad]


def load_prices(symbol: str, start: str, end: str | None = None,
                refresh: bool = False) -> pd.DataFrame:
    symbol = symbol.strip().upper()
    today = date.today().isoformat()
    end = min(end or today, today)  # never include today's unfinished candle
    path = CACHE_DIR / f"{symbol}_{start}_{end}.csv"

    if path.exists() and not refresh:
        return pd.read_csv(path, index_col="date", parse_dates=True)

    df = clean(download(symbol, start, end))
    CACHE_DIR.mkdir(exist_ok=True)
    df.to_csv(path)
    return df

def download(symbol: str, start: str, end: str) -> pd.DataFrame:
    """Download adjusted daily NSE candles. The end date is excluded."""
    ticker = symbol if symbol.startswith("^") else f"{symbol}.NS"
    raw = yf.Ticker(ticker).history(
        start=start, end=end, interval="1d", auto_adjust=True
    )
    if raw.empty:
        raise ValueError(f"No data for {symbol}. Check the symbol and dates.")
    df = raw.rename(columns=str.lower)[PRICES + ["volume"]]
    df.index = pd.DatetimeIndex(df.index.date, name="date")
    return df