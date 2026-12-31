"""Converts dollar prices to rupees using the daily USD/INR rate."""
import pandas as pd

from app.engine import Result

PRICE_COLUMNS = ("open", "high", "low", "close", "dividends")


def rate_for(index: pd.DatetimeIndex, usd_inr: pd.Series) -> pd.Series:
    """The latest known rate on each date, so holidays use the previous day's."""
    rate = usd_inr.reindex(index.union(usd_inr.index)).ffill().reindex(index).bfill()
    if rate.isna().any():
        raise ValueError("Exchange rates are missing for part of this period.")
    return rate


def to_inr(df: pd.DataFrame, usd_inr: pd.Series) -> pd.DataFrame:
    rate = rate_for(df.index, usd_inr)
    out = df.copy()
    for column in PRICE_COLUMNS:
        if column in out:
            out[column] = df[column] * rate
    return out


def series_to_inr(prices: pd.Series, usd_inr: pd.Series) -> pd.Series:
    return prices * rate_for(prices.index, usd_inr)


def to_rupees(result: Result, rates: pd.Series) -> Result:
    """The same trades, valued in rupees at each day's rate.

    A purchase is valued at the rate on the day it was bought and a sale at the
    rate on the day it was sold, so currency moves while you hold are part of
    the profit. Charges and dividends use the rate on the sale day.
    """
    trades = result.trades.copy()
    if not trades.empty:
        sold = pd.to_datetime(trades["exit_date"]).fillna(rates.index[-1])
        entry_rate = pd.to_datetime(trades["entry_date"]).map(rates)
        exit_rate = sold.map(rates)
        entry = trades["entry_price"] * entry_rate
        leave = trades["exit_price"] * exit_rate
        trades["pnl"] = trades["shares"] * (leave - entry) - trades["fees"] * exit_rate
        trades["return_pct"] = 100 * trades["pnl"] / (trades["shares"] * entry)
        trades["dividends"] = trades["dividends"] * exit_rate
        trades["fees"] = trades["fees"] * exit_rate
        trades["entry_price"], trades["exit_price"] = entry, leave
    average = float(rates.mean())
    return Result(
        equity=result.equity * rates, in_market=result.in_market, trades=trades,
        charges=result.charges * average, slippage=result.slippage * average,
        dividends=result.dividends * average, skipped=result.skipped)