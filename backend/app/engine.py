"""Simulates one stock, long-only, one position at a time."""
import math
from dataclasses import dataclass

import pandas as pd

TRADE_COLUMNS = ["entry_date", "entry_price", "shares", "exit_date",
                 "exit_price", "reason", "pnl", "return_pct", "dividends"]


@dataclass(frozen=True)
class Settings:
    capital: float = 100_000
    fraction: float = 1.0       # share of available cash used per trade
    cost_pct: float = 0.15      # percentage charges on each side
    slippage_pct: float = 0.05  # price moves against you on each side
    sell_fee: float = 0.0       # flat rupees per sale, such as the DP charge

    def __post_init__(self):
        if self.capital <= 0:
            raise ValueError("Capital must be positive")
        if not 0 < self.fraction <= 1:
            raise ValueError("Fraction must be above 0 and at most 1")
        if min(self.cost_pct, self.slippage_pct, self.sell_fee) < 0:
            raise ValueError("Costs and slippage cannot be negative")


@dataclass
class Result:
    equity: pd.Series
    in_market: pd.Series
    trades: pd.DataFrame
    charges: float = 0.0    # fees and taxes paid, in rupees
    slippage: float = 0.0   # rupees lost to slippage
    dividends: float = 0.0  # dividends received, before tax


def _record(position, exit_date, exit_price, value, reason):
    pnl = value - position["paid"]
    return {
        "entry_date": position["date"], "entry_price": position["price"],
        "shares": position["shares"], "exit_date": exit_date,
        "exit_price": exit_price, "reason": reason, "pnl": pnl,
        "return_pct": 100 * pnl / position["paid"],
        # Dividends are paid as cash and are not part of the price profit above.
        "dividends": position["dividends"],
    }


def run_backtest(df: pd.DataFrame, signals: pd.DataFrame,
                 stop_loss_pct: float | None = None,
                 settings: Settings = Settings()) -> Result:
    cost = settings.cost_pct / 100
    slip = settings.slippage_pct / 100
    cash = settings.capital
    position = None
    pending = None  # order decided at yesterday's close
    trades, equity, in_market = [], [], []
    fees = slipped = received = 0.0

    def sell(day, price, reason):
        nonlocal cash, position, fees, slipped
        fill = price * (1 - slip)
        gross = position["shares"] * fill
        fee = gross * cost + settings.sell_fee
        fees += fee
        slipped += position["shares"] * (price - fill)
        value = gross - fee
        cash += value
        trades.append(_record(position, day, fill, value, reason))
        position = None

    for bar, signal in zip(df.itertuples(), signals.loc[df.index].itertuples()):
        day = bar.Index

        # 1. A share held at yesterday's close earns the dividend going ex today,
        #    even if it is sold at today's open.
        paid_out = getattr(bar, "dividends", 0.0)
        if position and paid_out > 0:
            cash_in = position["shares"] * paid_out
            cash += cash_in
            received += cash_in
            position["dividends"] += cash_in

        # 2. Orders from yesterday are filled at today's open.
        if pending == "sell":
            stop = position["stop"]
            gapped = stop is not None and bar.open <= stop
            sell(day, bar.open, "stop-loss" if gapped else "signal")
        elif pending == "buy":
            fill = bar.open * (1 + slip)
            shares = math.floor(cash * settings.fraction / (fill * (1 + cost)))
            if shares > 0:
                paid = shares * fill * (1 + cost)
                cash -= paid
                fees += shares * fill * cost
                slipped += shares * (fill - bar.open)
                stop = (fill * (1 - stop_loss_pct / 100)
                        if stop_loss_pct else None)
                position = {"date": day, "price": fill, "shares": shares,
                            "paid": paid, "stop": stop, "dividends": 0.0}
        held = position is not None

        # 3. Stop-loss during the day. A gap below the stop fills at the open.
        if position and position["stop"] is not None:
            if bar.low <= position["stop"]:
                sell(day, min(bar.open, position["stop"]), "stop-loss")

        # 4. Value the account at the close.
        holding = position["shares"] * bar.close if position else 0
        equity.append(cash + holding)
        in_market.append(held)

        # 5. Decide tomorrow's order. Exit wins if both signals are true.
        if position:
            pending = "sell" if signal.exit else None
        else:
            pending = "buy" if signal.entry and not signal.exit else None

    if position:  # still open: show its value, but it is not a closed trade
        last = df["close"].iloc[-1]
        trades.append(_record(position, None, last,
                              position["shares"] * last, "open"))

    return Result(
        pd.Series(equity, index=df.index),
        pd.Series(in_market, index=df.index),
        pd.DataFrame(trades, columns=TRADE_COLUMNS),
        charges=fees,
        slippage=slipped,
        dividends=received,
    )