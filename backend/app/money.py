"""Rupee totals and an estimate of the tax on the profits."""
import pandas as pd

from app.engine import Result


def _closed(trades: pd.DataFrame) -> pd.DataFrame:
    return trades[trades["reason"] != "open"]


def _financial_year(exit_day: pd.Series) -> pd.Series:
    return exit_day.dt.year.where(exit_day.dt.month >= 4, exit_day.dt.year - 1)


def tax_estimate(trades: pd.DataFrame, stcg_pct: float, ltcg_pct: float,
                 exemption: float, cess_pct: float,
                 long_term_days: int = 365) -> float:
    """Capital gains tax on closed trades, financial year by financial year.

    Short-term and long-term gains are taxed at their own rates. A short-term
    loss can reduce a long-term gain in the same year; the long-term exemption
    applies after that. Losses are not carried to later years and surcharge is
    not included, so treat this as an estimate.
    """
    closed = _closed(trades)
    if closed.empty:
        return 0.0
    exit_day = pd.to_datetime(closed["exit_date"])
    held = (exit_day - pd.to_datetime(closed["entry_date"])).dt.days
    long_term = held > long_term_days
    year = _financial_year(exit_day)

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


def flat_tax(trades: pd.DataFrame, rate_pct: float, cess_pct: float,
             offset: bool) -> float:
    """One rate on gains.

    With offset (business income, such as futures), each financial year's net
    result is taxed, so losses reduce gains within the year.
    Without offset (crypto), every winning trade is taxed and losses count for
    nothing. Trading fees are not deductible there, so they are added back.
    """
    closed = _closed(trades)
    if closed.empty:
        return 0.0
    if offset:
        exit_day = pd.to_datetime(closed["exit_date"])
        yearly = closed.groupby(_financial_year(exit_day))["pnl"].sum()
        taxable = yearly.clip(lower=0).sum()
    else:
        gains = closed["pnl"] + closed["fees"] if "fees" in closed else closed["pnl"]
        taxable = gains.clip(lower=0).sum()
    return taxable * rate_pct / 100 * (1 + cess_pct / 100)


def summarise(result: Result, capital: float, stcg_pct: float,
              ltcg_pct: float, exemption: float, cess_pct: float,
              dividend_tax_pct: float = 0.0, regime: str = "capital_gains",
              flat_tax_pct: float = 30.0, long_term_days: int = 365) -> dict:
    """Dividends are already in the account's cash. Their tax is separate from
    the tax on trading gains: dividends are taxed at your income-tax slab rate."""
    after_charges = float(result.equity.iloc[-1]) - capital
    if regime == "capital_gains":
        gains_tax = tax_estimate(result.trades, stcg_pct, ltcg_pct, exemption,
                                 cess_pct, long_term_days)
    else:
        gains_tax = flat_tax(result.trades, flat_tax_pct, cess_pct,
                             offset=(regime == "flat"))
    dividend_tax = max(result.dividends, 0) * dividend_tax_pct / 100 * (1 + cess_pct / 100)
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