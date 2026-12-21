"""One backtest workflow, shared by the terminal script and the API."""
import json
from datetime import date
from typing import Annotated

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.compiler import compile_signals
from app.dsl import Strategy
from app.engine import Settings, run_backtest
from app.market_data import load_prices
from app.metrics import performance, trade_stats
from app.money import summarise
from app.quality import check_prices, liquidity_issue
from app.symbols import unlisted_hint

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
    # Delivery trades on NSE, per side. Defaults follow a typical discount
    # broker: no brokerage, 0.1% STT, other statutory charges averaged.
    brokerage_pct: float = Field(default=0.0, ge=0, le=2)
    stt_pct: float = Field(default=0.1, ge=0, le=0.5)
    other_charges_pct: float = Field(default=0.011, ge=0, le=0.5)
    dp_charge: float = Field(default=15.34, ge=0, le=200)  # rupees per sale
    slippage_pct: float = Field(default=0.05, ge=0, le=2)
    # Tax rates for listed equity in FY 2026-27.
    stcg_pct: float = Field(default=20, ge=0, le=50)
    ltcg_pct: float = Field(default=12.5, ge=0, le=50)
    ltcg_exemption: float = Field(default=125_000, ge=0, le=10_000_000)
    cess_pct: float = Field(default=4, ge=0, le=10)
    dividend_tax_pct: float = Field(default=30, ge=0, le=50)  # your income-tax slab


class BacktestRequest(BacktestSettings):
    strategy: Strategy


def assumptions(request: BacktestRequest) -> list[str]:
    return [
        "Signals are read at the close and filled at the next open.",
        f"Charges per side: {request.brokerage_pct}% brokerage, "
        f"{request.stt_pct}% STT, {request.other_charges_pct}% other fees; "
        f"₹{request.dp_charge:g} depository charge per sale; "
        f"{request.slippage_pct}% slippage.",
        f"Tax estimate: {request.stcg_pct:g}% short-term, "
        f"{request.ltcg_pct:g}% long-term above ₹{request.ltcg_exemption:,.0f} "
        f"a year, plus {request.cess_pct:g}% cess. Losses are not carried "
        "forward and open positions are not taxed.",
        f"Dividends are taxed at {request.dividend_tax_pct:g}% (your slab rate) "
        f"plus {request.cess_pct:g}% cess.",
        f"{request.fraction:.0%} of cash per trade, whole shares only.",
        "Prices are adjusted for splits and bonuses only, like most charts. "
        "Dividends are paid as cash to shares you hold on the ex-date.",
        "Buy and hold reinvests dividends and has no costs or tax. "
        "NIFTY 50 is the price index, without dividends.",
        "Only shares with price data still available can be tested. Delisted, "
        "merged or renamed companies are usually missing, which flatters results.",
        "Sharpe and Sortino use a 0% risk-free rate.",
        "Picking stocks listed today can flatter results.",
        "Past performance does not predict the future.",
    ]


def run_symbol(symbol: str, request: BacktestRequest,
               with_candles: bool = True) -> dict:
    start = pd.Timestamp(request.start)
    end = pd.Timestamp(request.end) if request.end else None
    # Extra earlier history lets indicators warm up before the start date.
    warm_up = str((start - pd.DateOffset(years=3)).date())

    try:
        data = load_prices(symbol, warm_up)
    except ValueError as error:
        hint = unlisted_hint(symbol)
        raise ValueError(f"{error} {hint}" if hint else str(error)) from None
    for column in ("dividends", "splits"):  # older or simpler data may lack them
        if column not in data:
            data[column] = 0.0
    signals = compile_signals(request.strategy, data)
    window = data.loc[start:end]
    if len(window) < 2:
        raise ValueError(f"{symbol}: not enough data in that period")

    settings = Settings(
        request.capital, request.fraction,
        request.brokerage_pct + request.stt_pct + request.other_charges_pct,
        request.slippage_pct, request.dp_charge)
    result = run_backtest(window, signals,
                          request.strategy.stop_loss_pct, settings)

    capital = request.capital
    # Buy and hold reinvests each dividend, so it is a fair total-return benchmark.
    reinvested = (1 + window["dividends"] / window["close"].shift()).fillna(1).cumprod()
    hold = capital * window["close"] / window["close"].iloc[0] * reinvested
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

    quality = check_prices(window, start, end)
    crowded = liquidity_issue(result.trades, window)
    if crowded:
        quality["issues"].append(crowded)
    hint = unlisted_hint(symbol)
    if hint:
        quality["issues"].append({
            "kind": "not_listed", "severity": "warning", "dates": [],
            "message": hint + " It may be delisted, merged or renamed, so older "
                       "history can be incomplete."})

    peak = result.equity.cummax().clip(lower=capital)
    fall = result.equity / peak - 1
    curve = [
        {"date": str(day.date()), "strategy": round(float(own), 2),
         "buy_and_hold": round(float(other), 2),
         "drawdown": round(float(down), 4)}
        for day, own, other, down in zip(
            window.index, result.equity, hold, fall)
    ]
    report = {
        "symbol": symbol,
        "start": str(window.index[0].date()),
        "end": str(window.index[-1].date()),
        "performance": {
            "strategy": performance(result.equity, capital),
            "buy_and_hold": performance(hold, capital),
            "nifty_50": nifty,
        },
        "stats": trade_stats(result.trades),
        "money": summarise(result, capital, request.stcg_pct,
                           request.ltcg_pct, request.ltcg_exemption,
                           request.cess_pct, request.dividend_tax_pct),
        "data_quality": quality,
        "time_in_market": float(result.in_market.mean()),
        "equity_curve": curve,
        # to_json turns dates into text and missing values into null
        "trades": json.loads(
            result.trades.to_json(orient="records", date_format="iso")),
        "warnings": warnings,
    }
    if with_candles:  # saved runs leave these out to keep the database small
        report["candles"] = [
            {"time": str(day.date()), "open": round(float(b.open), 2),
             "high": round(float(b.high), 2), "low": round(float(b.low), 2),
             "close": round(float(b.close), 2), "volume": int(b.volume)}
            for day, b in zip(window.index, window.itertuples())
        ]
    return report


def run(request: BacktestRequest, with_candles: bool = True) -> dict:
    results, errors = [], []
    for symbol in dict.fromkeys(request.symbols):  # drops duplicates
        try:
            results.append(run_symbol(symbol, request, with_candles))
        except ValueError as error:
            errors.append({"symbol": symbol, "message": str(error)})
    return {
        "rules": request.strategy.describe(),
        "assumptions": assumptions(request),
        "results": results,
        "errors": errors,
    }