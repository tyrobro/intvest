"""Rupee totals and an estimate of the tax on the profits."""
import pandas as pd

from app.engine import Result


def tax_estimate(trades: pd.DataFrame, stcg_pct: float, ltcg_pct: float,
                 exemption: float, cess_pct: float) -> float:
    """Capital gains tax on closed trades, financial year by financial year.

    Short-term (held up to 12 months) and long-term gains are taxed at their
    own rates. A short-term loss can reduce a long-term gain in the same year;
    the long-term exemption applies after that. Losses are not carried to
    later years and surcharge is not included, so treat this as an estimate.
    """
    closed = trades[trades["reason"] != "open"]
    if closed.empty:
        return 0.0
    exit_day = pd.to_datetime(closed["exit_date"])
    held = (exit_day - pd.to_datetime(closed["entry_date"])).dt.days
    long_term = held > 365
    year = exit_day.dt.year.where(exit_day.dt.month >= 4, exit_day.dt.year - 1)

    tax = 0.0
    for fy in sorted(year.unique()):
        mine = (year == fy)
        short = closed.loc[mine & ~long_term, "pnl"].sum()
        long = closed.loc[mine & long_term, "pnl"].sum()
        if short < 0 < long:
            moved = min(-short, long)
            short, long = short + moved, long - moved
        tax += max(short, 0) * stcg_pct / 100
        tax += max(long - exemption, 0) * ltcg_pct / 100
    return tax * (1 + cess_pct / 100)


def summarise(result: Result, capital: float, stcg_pct: float,
              ltcg_pct: float, exemption: float, cess_pct: float,
              dividend_tax_pct: float = 0.0) -> dict:
    """Dividends are already in the account's cash. Their tax is separate from
    capital gains tax: dividends are taxed at your income-tax slab rate."""
    after_charges = float(result.equity.iloc[-1]) - capital
    gains_tax = tax_estimate(result.trades, stcg_pct, ltcg_pct, exemption, cess_pct)
    dividend_tax = result.dividends * dividend_tax_pct / 100 * (1 + cess_pct / 100)
    tax = gains_tax + dividend_tax
    return {
        "starting": round(capital, 2),
        "gross_profit": round(
            after_charges + result.charges + result.slippage, 2),
        "charges": round(result.charges, 2),
        "slippage": round(result.slippage, 2),
        "dividends": round(result.dividends, 2),
        "capital_gains_tax": round(gains_tax, 2),
        "dividend_tax": round(dividend_tax, 2),
        "tax": round(tax, 2),
        "net_profit": round(after_charges - tax, 2),
        "ending_value": round(capital + after_charges - tax, 2),
    }