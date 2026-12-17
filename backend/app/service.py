"""One backtest workflow, shared by the terminal script and the API."""
import json
from datetime import date
from typing import Annotated

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.compiler import compile_signals
from app.dsl import Strategy
from app.engine import Settings, run_backtest
from app.market_data import load_prices, suspicious_rows
from app.metrics import performance, trade_stats

# Strict pattern: symbols end up in cache file names.
Symbol = Annotated[str, StringConstraints(
    strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z0-9&-]{1,20}$")]


class BacktestSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    symbols: list[Symbol] = Field(min_length=1, max_length=50)
    start: date = date(2019, 1, 1)
    end: date | None = None
    capital: float = Field(default=100_000, gt=0)
    fraction: float = Field(default=1.0, gt=0, le=1)
    cost_pct: float = Field(default=0.15, ge=0, le=5)
    slippage_pct: float = Field(default=0.05, ge=0, le=5)


class BacktestRequest(BacktestSettings):
    strategy: Strategy


def assumptions(request: BacktestRequest) -> list[str]:
    return [
        "Signals are read at the close and filled at the next open.",
        f"{request.cost_pct}% cost and {request.slippage_pct}% slippage "
        "per side.",
        f"{request.fraction:.0%} of cash per trade, whole shares only.",
        "Benchmarks have no costs. NIFTY 50 excludes dividends.",
        "Sharpe and Sortino use a 0% risk-free rate.",
        "Picking stocks listed today can flatter results.",
        "Past performance does not predict the future.",
    ]


def run_symbol(symbol: str, request: BacktestRequest) -> dict:
    start = pd.Timestamp(request.start)
    end = pd.Timestamp(request.end) if request.end else None
    # Extra earlier history lets indicators warm up before the start date.
    warm_up = str((start - pd.DateOffset(years=3)).date())

    data = load_prices(symbol, warm_up)
    signals = compile_signals(request.strategy, data)
    window = data.loc[start:end]
    if len(window) < 2:
        raise ValueError(f"{symbol}: not enough data in that period")

    settings = Settings(request.capital, request.fraction,
                        request.cost_pct, request.slippage_pct)
    result = run_backtest(window, signals,
                          request.strategy.stop_loss_pct, settings)

    capital = request.capital
    hold = capital * window["close"] / window["close"].iloc[0]
    warnings = []
    nifty = None
    try:
        index = load_prices("^NSEI", warm_up).loc[start:end, "close"]
        nifty = performance(capital * index / index.iloc[0], capital)
    except (ValueError, IndexError):
        warnings.append("NIFTY 50 benchmark is unavailable.")

    if (result.trades["reason"] == "open").any():
        warnings.append("One position is still open and is not counted "
                        "in the trade statistics.")
    odd = len(suspicious_rows(window))
    if odd:
        warnings.append(f"{odd} data rows look unusual.")

    curve = [
        {"date": str(day.date()), "strategy": round(float(own), 2),
         "buy_and_hold": round(float(other), 2)}
        for day, own, other in zip(window.index, result.equity, hold)
    ]
    return {
        "symbol": symbol,
        "start": str(window.index[0].date()),
        "end": str(window.index[-1].date()),
        "performance": {
            "strategy": performance(result.equity, capital),
            "buy_and_hold": performance(hold, capital),
            "nifty_50": nifty,
        },
        "stats": trade_stats(result.trades),
        "time_in_market": float(result.in_market.mean()),
        "equity_curve": curve,
        # to_json turns dates into text and missing values into null
        "trades": json.loads(
            result.trades.to_json(orient="records", date_format="iso")),
        "warnings": warnings,
    }


def run(request: BacktestRequest) -> dict:
    results, errors = [], []
    for symbol in dict.fromkeys(request.symbols):  # drops duplicates
        try:
            results.append(run_symbol(symbol, request))
        except ValueError as error:
            errors.append({"symbol": symbol, "message": str(error)})
    return {
        "rules": request.strategy.describe(),
        "assumptions": assumptions(request),
        "results": results,
        "errors": errors,
    }