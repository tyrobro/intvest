"""Checks on the price data, so problems are shown rather than hidden."""
from datetime import date

import pandas as pd

BIG_MOVE = 0.20          # NSE price bands are at most 20% for most shares
GAP_DAYS = 7             # no real market holiday is longer than this
STALE_DAYS = 10
CROWDED = 0.01           # an order above 1% of the day's volume is large


def _dates(index, limit: int = 5) -> list[str]:
    days = [str(d.date()) for d in index]
    return days[:limit] + (["…"] if len(days) > limit else [])


def _issue(kind: str, severity: str, message: str, dates=None) -> dict:
    return {"kind": kind, "severity": severity, "message": message,
            "dates": dates or []}


def check_prices(window: pd.DataFrame, start: pd.Timestamp,
                 end: pd.Timestamp | None, today: date | None = None,
                 expect_volume: bool = True, big_move: float = BIG_MOVE) -> dict:
    today = pd.Timestamp(today or date.today())
    wanted_end = min(end or today, today)
    first, last = window.index[0], window.index[-1]
    issues = []

    if first > start + pd.Timedelta(days=7):
        issues.append(_issue(
            "late_start", "warning",
            f"Prices only begin on {first.date()}, after your start date. The test "
            "covers less time than you asked for (the stock may have listed later)."))
    if last < wanted_end - pd.Timedelta(days=STALE_DAYS):
        issues.append(_issue(
            "stale_end", "warning",
            f"The last price is from {last.date()}. The stock may have been delisted, "
            "suspended, merged or renamed, so later history is missing."))

    gaps = window.index.to_series().diff().dt.days
    long_gaps = gaps[gaps > GAP_DAYS]
    if len(long_gaps):
        issues.append(_issue(
            "gaps", "warning",
            f"{len(long_gaps)} gap(s) of more than {GAP_DAYS} days between prices. "
            "Days may be missing.", _dates(long_gaps.index)))

    moves = window["close"].pct_change().abs()
    big = moves[moves > big_move]
    if len(big):
        issues.append(_issue(
            "big_moves", "warning",
            f"Price moved more than {big_move:.0%} in a day. A real crash and an "
            "unadjusted split or bonus issue look the same, so check these dates.",
            _dates(big.index)))

    top = window[["open", "close"]].max(axis=1)
    bottom = window[["open", "close"]].min(axis=1)
    broken = window[(window["high"] < top * 0.999) | (window["low"] > bottom * 1.001)]
    if len(broken):
        issues.append(_issue(
            "bad_candles", "warning",
            f"{len(broken)} candle(s) have a high below the open or close, or a low "
            "above it. That is a data error.", _dates(broken.index)))

    quiet = window[window["volume"] == 0]
    if len(quiet) and expect_volume:
        issues.append(_issue(
            "no_volume", "info", f"{len(quiet)} day(s) show no volume.", _dates(quiet.index)))

    splits = window[window.get("splits", 0) != 0] if "splits" in window else window.iloc[:0]
    if len(splits):
        ratios = ", ".join(f"{r:g}-for-1" for r in splits["splits"].head(5))
        issues.append(_issue(
            "splits", "info",
            f"Prices are adjusted for {len(splits)} split or bonus event(s) ({ratios}).",
            _dates(splits.index)))

    paid = window[window["dividends"] > 0] if "dividends" in window else window.iloc[:0]
    if len(paid):
        issues.append(_issue(
            "dividends", "info",
            f"{len(paid)} dividend payment(s) in this period. They are paid as cash "
            "when you hold the shares, and are not folded into prices.", _dates(paid.index)))

    return {"first_date": str(first.date()), "last_date": str(last.date()),
            "bars": len(window), "issues": issues}


def liquidity_issue(trades: pd.DataFrame, window: pd.DataFrame) -> dict | None:
    """Flags orders that are a big share of a day's volume."""
    worst, days = 0.0, []
    for trade in trades.itertuples():
        for day in (trade.entry_date, trade.exit_date):
            if day is None or pd.isna(day) or day not in window.index:
                continue
            volume = window.at[day, "volume"]
            if volume > 0 and trade.shares / volume > CROWDED:
                days.append(day)
                worst = max(worst, trade.shares / volume)
    if not days:
        return None
    return _issue(
        "liquidity", "warning",
        f"{len(days)} order(s) were more than {CROWDED:.0%} of that day's total volume "
        f"(largest {worst:.1%}). Orders this big move the price, so real fills would "
        "be worse than shown.", _dates(pd.DatetimeIndex(sorted(set(days)))))