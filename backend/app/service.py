"""One backtest workflow, shared by the terminal script and the API."""
import json
from datetime import date
from typing import Annotated, Literal

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.compiler import compile_signals
from app.dsl import Strategy
from app.engine import Settings, run_backtest
from app.fx import rate_for, series_to_inr, to_inr, to_rupees
from app.instruments import classify
from app.market_data import load_prices
from app.metrics import performance, trade_stats
from app.money import summarise
from app.quality import check_prices, liquidity_issue
from app.symbols import unlisted_hint

# Strict pattern: symbols end up in cache file names.
Symbol = Annotated[str, StringConstraints(
    strip_whitespace=True, to_upper=True,
    pattern=r"^[A-Za-z0-9^][A-Za-z0-9&.=^-]{0,19}$")]


class BacktestSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    symbols: list[Symbol] = Field(min_length=1, max_length=50)
    market: Literal["india", "global"] = "india"
    currency: Literal["native", "inr"] = "native"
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
    tax_regime: Literal["capital_gains", "flat", "no_offset"] = "capital_gains"
    flat_tax_pct: float = Field(default=30, ge=0, le=60)
    long_term_days: int = Field(default=365, ge=30, le=3650)


class BacktestRequest(BacktestSettings):
    strategy: Strategy


def _tax_line(request: BacktestRequest) -> str:
    cess = f"plus {request.cess_pct:g}% cess"
    if request.tax_regime == "flat":
        return (f"Tax estimate: {request.flat_tax_pct:g}% on each financial year's "
                f"net gain, {cess}. Losses reduce gains within a year only.")
    if request.tax_regime == "no_offset":
        return (f"Tax estimate: {request.flat_tax_pct:g}% on every winning trade, "
                f"{cess}. Losses cannot be set off and fees are not deductible.")
    months = round(request.long_term_days / 30.4)
    exempt = (f" above ₹{request.ltcg_exemption:,.0f} a year"
              if request.ltcg_exemption else "")
    return (f"Tax estimate: {request.stcg_pct:g}% short-term, {request.ltcg_pct:g}% "
            f"long-term (held over {months} months){exempt}, {cess}. Losses are "
            "not carried forward and open positions are not taxed.")


def assumptions(request: BacktestRequest, converted: bool = False) -> list[str]:
    charges = (f"Charges per side: {request.brokerage_pct}% brokerage, "
               f"{request.stt_pct}% transaction taxes, "
               f"{request.other_charges_pct}% other fees")
    if request.dp_charge:
        charges += f"; ₹{request.dp_charge:g} depository charge per sale"
    lines = [
        "Signals are read at the close and filled at the next open.",
        f"{charges}; {request.slippage_pct}% slippage.",
        _tax_line(request),
        f"Dividends are taxed at {request.dividend_tax_pct:g}% (your slab rate) "
        f"plus {request.cess_pct:g}% cess.",
        f"{request.fraction:.0%} of cash per trade, in whole units. Crypto and "
        "currency pairs can be bought in parts.",
        "Prices are adjusted for splits and bonuses only, like most charts. "
        "Dividends are paid as cash to shares you hold on the ex-date.",
        "Buy and hold reinvests dividends and has no costs or tax. "
        "The benchmark is a price index, without dividends.",
        "Only assets with price data still available can be tested. Delisted, "
        "merged or renamed companies are usually missing, which flatters results.",
        "Sharpe and Sortino use a 0% risk-free rate.",
        "Picking assets that exist today can flatter results.",
        "Past performance does not predict the future.",
    ]
    if request.strategy.direction == "short":
        lines.insert(1, "Short positions sell first and buy back later. They pay any "
                        "dividends, the amount sold short is limited to your cash, and "
                        "no borrowing or funding costs are included.")
        
    if converted:
        lines.insert(2, "The strategy runs on the asset's own prices, so the trades are the "
                        "same in either view. Capital is in the asset's own currency. "
                        "Amounts are shown in rupees at each day's USD/INR close, so "
                        "currency moves while you hold are included.")
    return lines


def _no_data(instrument) -> str:
    message = f"No prices found for {instrument.symbol}."
    if instrument.market == "india":
        hint = (unlisted_hint(instrument.symbol)
                if instrument.asset_class in ("india_share", "india_etf") else None)
        return (f"{message}{' ' + hint if hint else ''} For foreign shares, "
                "commodities, currencies or crypto, switch the market to Global.")
    return (f"{message} Global symbols use Yahoo Finance names, such as AAPL, "
            "GC=F, BTC-USD or EURUSD=X. For NSE shares, switch the market to India.")


def run_symbol(symbol: str, request: BacktestRequest,
               with_candles: bool = True) -> dict:
    instrument = classify(symbol, request.market)
    if request.strategy.direction == "short" and not instrument.can_short:
        raise ValueError(
            f"{symbol}: short selling is not possible on Indian shares and ETFs, because "
            "the cash market does not let you hold a short overnight. Test a global "
            "asset or an index instead (futures are coming).")
    start = pd.Timestamp(request.start)
    end = pd.Timestamp(request.end) if request.end else None
    # Extra earlier history lets indicators warm up before the start date.
    warm_up = str((start - pd.DateOffset(years=3)).date())

    try:
        data = load_prices(instrument.ticker, warm_up)
    except ValueError:
        raise ValueError(_no_data(instrument)) from None
    for column in ("dividends", "splits"):  # older or simpler data may lack them
        if column not in data:
            data[column] = 0.0

    # The strategy always runs on the asset's own prices, in its own currency.
    # The rupee view only changes how the result is shown, so trades are identical.
    signals = compile_signals(request.strategy, data)

    usd_inr = None
    if request.currency == "inr" and instrument.currency != "INR":
        if instrument.currency != "USD":
            raise ValueError(f"{symbol}: the rupee view works for dollar-priced "
                             "assets only. Switch to the asset's own currency.")
        usd_inr = load_prices("USDINR=X", warm_up)["close"]
    currency = "INR" if (instrument.currency == "INR" or usd_inr is not None) \
        else instrument.currency

    window = data.loc[start:end]
    if len(window) < 2:
        raise ValueError(f"{symbol}: not enough data in that period")

    capital = request.capital  # always in the asset's own currency
    rates = None
    if usd_inr is not None:
        rates = rate_for(window.index, usd_inr)

    settings = Settings(
        capital, request.fraction,
        request.brokerage_pct + request.stt_pct + request.other_charges_pct,
        request.slippage_pct, request.dp_charge,
        fractional=instrument.asset_class in ("crypto", "forex"))
    result = run_backtest(window, signals, request.strategy.stop_loss_pct,
                          settings, request.strategy.direction)
    
    # Buy and hold reinvests each dividend, so it is a fair total-return benchmark.
    reinvested = (1 + window["dividends"] / window["close"].shift()).fillna(1).cumprod()
    hold = capital * window["close"] / window["close"].iloc[0] * reinvested
    shown = window
    if rates is not None:  # show the same result in rupees
        result = to_rupees(result, rates)
        hold = hold * rates
        shown = to_inr(window, usd_inr)
        capital = capital * float(rates.iloc[0])  # the starting value in rupees
    warnings = []
    benchmark, benchmark_name = None, None
    if instrument.benchmark:
        ticker, benchmark_name = instrument.benchmark
        try:
            closes = load_prices(ticker, warm_up)["close"]
            if usd_inr is not None:
                closes = series_to_inr(closes, usd_inr)
            closes = closes.loc[start:end]
            benchmark = performance(capital * closes / closes.iloc[0], capital)
        except (ValueError, IndexError):
            warnings.append(f"{benchmark_name} benchmark is unavailable.")

    if result.skipped:
        warnings.append(
            f"{result.skipped} buy signal(s) were skipped because the cash could not "
            "buy even one unit at that price. Raise the capital or choose a cheaper asset.")
    if (result.trades["reason"] == "open").any():
        warnings.append("One position is still open and is not counted "
                        "in the trade statistics.")

    quality = check_prices(window, start, end, expect_volume=instrument.expects_volume,
                           big_move=instrument.big_move)
    crowded = liquidity_issue(result.trades, window)
    if crowded:
        quality["issues"].append(crowded)
    hint = unlisted_hint(symbol) if instrument.asset_class in ("india_share", "india_etf") else None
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
        "asset_class": instrument.asset_class,
        "asset_label": instrument.preset["label"],
        "asset_kind": instrument.preset["kind"],
        "currency": currency,
        "direction": request.strategy.direction,
        "benchmark_name": benchmark_name,
        "start": str(window.index[0].date()),
        "end": str(window.index[-1].date()),
        "performance": {
            "strategy": performance(result.equity, capital),
            "buy_and_hold": performance(hold, capital),
            "benchmark": benchmark,
        },
        "stats": trade_stats(result.trades),
        "money": summarise(result, capital, request.stcg_pct,
                           request.ltcg_pct, request.ltcg_exemption,
                           request.cess_pct, request.dividend_tax_pct,
                           request.tax_regime, request.flat_tax_pct,
                           request.long_term_days),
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
            for day, b in zip(shown.index, shown.itertuples())
        ]
    return report


def run(request: BacktestRequest, with_candles: bool = True) -> dict:
    results, errors = [], []
    for symbol in dict.fromkeys(request.symbols):  # drops duplicates
        try:
            results.append(run_symbol(symbol, request, with_candles))
        except ValueError as error:
            errors.append({"symbol": symbol, "message": str(error)})
    converted = request.currency == "inr" and any(
        classify(s, request.market).currency == "USD" for s in request.symbols)
    return {
        "rules": request.strategy.describe(),
        "assumptions": assumptions(request, converted),
        "results": results,
        "errors": errors,
    }