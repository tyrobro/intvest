"""Simulates one asset, one position at a time, going long or short."""
import math
from dataclasses import dataclass

import pandas as pd

TRADE_COLUMNS = ["entry_date", "entry_price", "shares", "exit_date",
                 "exit_price", "reason", "pnl", "return_pct", "dividends", "fees"]


@dataclass(frozen=True)
class Settings:
    capital: float = 100_000
    fraction: float = 1.0       # share of available cash used per trade
    cost_pct: float = 0.15      # percentage charges on each side
    slippage_pct: float = 0.05  # price moves against you on each side
    sell_fee: float = 0.0       # flat rupees per sale, such as the DP charge
    fractional: bool = False    # crypto and currency pairs can be bought in parts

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
    dividends: float = 0.0  # dividends received (negative when a short paid them)
    skipped: int = 0        # signals the cash could not afford even one unit of


def _record(position, exit_date, exit_price, value, reason, closing_fee=0.0):
    """value is what the position is worth: its sale proceeds for a long, or
    what it costs to buy back for a short."""
    if position["short"]:
        pnl = position["paid"] - value          # sold high, bought back for less
        base = position["shares"] * position["price"]
    else:
        pnl = value - position["paid"]
        base = position["paid"]
    return {
        "entry_date": position["date"], "entry_price": position["price"],
        "shares": position["shares"], "exit_date": exit_date,
        "exit_price": exit_price, "reason": reason, "pnl": pnl,
        "return_pct": 100 * pnl / base,
        # Dividends are paid as cash and are not part of the price profit above.
        "dividends": position["dividends"],
        "fees": position["fee"] + closing_fee,
    }


def run_backtest(df: pd.DataFrame, signals: pd.DataFrame,
                 stop_loss_pct: float | None = None,
                 settings: Settings = Settings(),
                 direction: str = "long") -> Result:
    short = direction == "short"
    cost = settings.cost_pct / 100
    slip = settings.slippage_pct / 100
    cash = settings.capital
    position = None
    pending = None  # order decided at yesterday's close: "open" or "close"
    trades, equity, in_market = [], [], []
    fees = slipped = received = 0.0
    skipped = 0

    def close(day, price, reason):
        nonlocal cash, position, fees, slipped
        if short:  # buy back, paying a little more than the price
            fill = price * (1 + slip)
            gross = position["shares"] * fill
            fee = gross * cost
            value = gross + fee
            cash -= value
            slipped += position["shares"] * (fill - price)
        else:      # sell, receiving a little less than the price
            fill = price * (1 - slip)
            gross = position["shares"] * fill
            fee = gross * cost + settings.sell_fee
            value = gross - fee
            cash += value
            slipped += position["shares"] * (price - fill)
        fees += fee
        trades.append(_record(position, day, fill, value, reason, fee))
        position = None

    for bar, signal in zip(df.itertuples(), signals.loc[df.index].itertuples()):
        day = bar.Index

        # 1. A position held at yesterday's close gets (or pays) the dividend
        #    going ex today, even if it is closed at today's open.
        paid_out = getattr(bar, "dividends", 0.0)
        if position and paid_out > 0:
            amount = position["shares"] * paid_out * (-1 if short else 1)
            cash += amount
            received += amount
            position["dividends"] += amount

        # 2. Orders from yesterday are filled at today's open.
        if pending == "close":
            stop = position["stop"]
            gapped = stop is not None and (
                bar.open >= stop if short else bar.open <= stop)
            close(day, bar.open, "stop-loss" if gapped else "signal")
        elif pending == "open":
            fill = bar.open * (1 - slip if short else 1 + slip)
            budget = cash * settings.fraction / (fill * (1 + cost))
            shares = budget if settings.fractional else math.floor(budget)
            if shares <= (1e-9 if settings.fractional else 0):
                skipped += 1
            else:
                fee = shares * fill * cost
                if short:  # sell now, buy back later
                    paid = shares * fill - fee           # what the sale brings in
                    cash += paid
                    slipped += shares * (bar.open - fill)
                    stop = fill * (1 + stop_loss_pct / 100) if stop_loss_pct else None
                else:
                    paid = shares * fill + fee
                    cash -= paid
                    slipped += shares * (fill - bar.open)
                    stop = fill * (1 - stop_loss_pct / 100) if stop_loss_pct else None
                fees += fee
                position = {"date": day, "price": fill, "shares": shares,
                            "paid": paid, "stop": stop, "dividends": 0.0,
                            "fee": fee, "short": short}
        held = position is not None

        # 3. Stop-loss during the day. A gap past the stop fills at the open.
        if position and position["stop"] is not None:
            if short and bar.high >= position["stop"]:
                close(day, max(bar.open, position["stop"]), "stop-loss")
            elif not short and bar.low <= position["stop"]:
                close(day, min(bar.open, position["stop"]), "stop-loss")

        # 4. Value the account at the close. A short is a debt: buying it back
        #    at today's close would cost shares x close.
        holding = (position["shares"] * bar.close * (-1 if short else 1)
                   if position else 0)
        equity.append(cash + holding)
        in_market.append(held)

        # 5. Decide tomorrow's order. Exit wins if both signals are true.
        if position:
            pending = "close" if signal.exit else None
        else:
            pending = "open" if signal.entry and not signal.exit else None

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
        skipped=skipped,
    )