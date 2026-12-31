import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import service
from app.main import app

client = TestClient(app)
SAMPLE = Path(__file__).parent.parent / "examples" / "sample_strategy.json"
STRATEGY = json.loads(SAMPLE.read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def fake_prices(monkeypatch):
    """Tests must not depend on the internet."""
    def load(symbol, start):
        if symbol.startswith("MISSING"):
            raise ValueError("No data for MISSING.")
        days = pd.date_range(start, "2021-12-31", freq="B")
        steps = np.random.default_rng(5).normal(0, 1, len(days))
        close = pd.Series(500 + steps.cumsum(), index=days)
        return pd.DataFrame({"open": close, "high": close + 2,
                             "low": close - 2, "close": close,
                             "volume": 1000.0})

    monkeypatch.setattr(service, "load_prices", load)


def post(**extra):
    body = {"strategy": STRATEGY, "symbols": ["reliance"], **extra}
    return client.post("/backtests", json=body)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_validate_strategy():
    response = client.post("/strategies/validate", json=STRATEGY)
    assert "Buy when" in response.json()["rules"]


def test_backtest():
    result = post().json()["results"][0]
    assert result["symbol"] == "RELIANCE"
    assert result["start"] >= "2019-01-01"
    assert result["equity_curve"] and result["trades"]


def test_one_bad_symbol_does_not_stop_the_rest():
    body = post(symbols=["MISSING", "TCS"]).json()
    assert [r["symbol"] for r in body["results"]] == ["TCS"]
    assert body["errors"][0]["symbol"] == "MISSING"


@pytest.mark.parametrize("extra", [
    {"symbols": ["../secret"]},
    {"symbols": []},
    {"fraction": 2},
    {"unknown": 1},
])
def test_bad_requests_are_rejected(extra):
    assert post(**extra).status_code == 422


def test_report_has_what_the_charts_need():
    result = post().json()["results"][0]
    assert {"time", "open", "high", "low", "close"} <= set(result["candles"][0])
    assert "drawdown" in result["equity_curve"][0]
    money = result["money"]
    assert money["gross_profit"] - money["charges"] - money["slippage"] \
        - money["tax"] == pytest.approx(money["net_profit"], abs=0.02)


def test_higher_charges_reduce_profit():
    cheap = post(stt_pct=0, dp_charge=0).json()["results"][0]["money"]
    dear = post(stt_pct=0.5, dp_charge=100).json()["results"][0]["money"]
    assert dear["net_profit"] < cheap["net_profit"]


def test_a_typo_with_no_data_gets_a_suggestion(monkeypatch):
    from app import symbols
    monkeypatch.setattr(symbols, "listed_symbols", lambda: {"RELIANCE", "TCS"})
    real = service.load_prices

    def load(symbol, start):
        if symbol.startswith("RELAINCE"):
            raise ValueError("No data for RELAINCE.")
        return real(symbol, start)

    monkeypatch.setattr(service, "load_prices", load)
    body = post(symbols=["RELAINCE", "TCS"]).json()
    assert [r["symbol"] for r in body["results"]] == ["TCS"]
    assert "Did you mean RELIANCE" in body["errors"][0]["message"]


def test_an_unlisted_symbol_that_has_data_runs_with_a_warning(monkeypatch):
    from app import symbols
    monkeypatch.setattr(symbols, "listed_symbols", lambda: {"TCS"})
    result = post(symbols=["OLDCO"]).json()["results"][0]
    kinds = [i["kind"] for i in result["data_quality"]["issues"]]
    assert "not_listed" in kinds


def test_report_includes_a_data_check_and_dividend_figures():
    result = post().json()["results"][0]
    assert result["data_quality"]["bars"] > 100
    money = result["money"]
    assert {"dividends", "dividend_tax", "capital_gains_tax"} <= set(money)


def test_global_market_uses_the_us_benchmark_and_dollars():
    result = post(symbols=["AAPL"], market="global").json()["results"][0]
    assert result["asset_class"] == "global_stock"
    assert result["currency"] == "USD"
    assert result["benchmark_name"] == "S&P 500"
    assert result["performance"]["benchmark"] is not None


def test_rupee_view_converts_prices_and_benchmark(monkeypatch):
    def load(ticker, start):
        days = pd.date_range(start, "2021-12-31", freq="B")
        level = 80.0 if ticker == "USDINR=X" else 100.0
        return pd.DataFrame(level, index=days,
                            columns=["open", "high", "low", "close", "volume"])

    monkeypatch.setattr(service, "load_prices", load)
    native = post(symbols=["AAPL"], market="global").json()["results"][0]
    rupees = post(symbols=["AAPL"], market="global", currency="inr").json()
    assert native["currency"] == "USD" and native["candles"][0]["close"] == 100
    result = rupees["results"][0]
    assert result["currency"] == "INR" and result["candles"][0]["close"] == 8000
    assert any("shown in rupees" in line for line in rupees["assumptions"])


def test_rupee_view_trades_the_same_way_as_the_dollar_view(monkeypatch):
    """Only the display changes. With a steady rate of 80, rupees = 80 x dollars."""
    real = service.load_prices

    def load(ticker, start):
        data = real(ticker, start)
        if ticker == "USDINR=X":
            data = data.copy()
            data[["open", "high", "low", "close"]] = 80.0
        return data

    monkeypatch.setattr(service, "load_prices", load)
    native = post(symbols=["AAPL"], market="global", capital=1250).json()["results"][0]
    rupees = post(symbols=["AAPL"], market="global", capital=1250,
                  currency="inr").json()["results"][0]
    assert native["trades"] and len(native["trades"]) == len(rupees["trades"])
    for a, b in zip(native["trades"], rupees["trades"]):
        assert a["entry_date"] == b["entry_date"] and a["shares"] == b["shares"]
        assert b["pnl"] == pytest.approx(a["pnl"] * 80, rel=1e-6)
    assert rupees["money"]["starting"] == 100_000
    assert rupees["money"]["net_profit"] == pytest.approx(native["money"]["net_profit"] * 80, rel=1e-3)
    assert rupees["performance"]["strategy"]["total_return"] == pytest.approx(
        native["performance"]["strategy"]["total_return"], rel=1e-6)


def test_rupee_view_is_refused_for_other_currencies():
    body = post(symbols=["7203.T"], market="global", currency="inr").json()
    assert body["results"] == []
    assert "dollar-priced" in body["errors"][0]["message"]


def test_wrong_market_gets_a_helpful_message():
    body = post(symbols=["MISSING"], market="global").json()
    assert "switch the market to India" in body["errors"][0]["message"]
    body = post(symbols=["MISSING"], market="india").json()
    assert "switch the market to Global" in body["errors"][0]["message"]


def test_zero_volume_is_only_a_concern_for_assets_that_trade_with_volume(monkeypatch):
    def load(ticker, start):
        days = pd.date_range(start, "2021-12-31", freq="B")
        return pd.DataFrame({"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0,
                             "volume": 0.0}, index=days)

    monkeypatch.setattr(service, "load_prices", load)

    def kinds(symbol, market):
        result = post(symbols=[symbol], market=market).json()["results"][0]
        return [i["kind"] for i in result["data_quality"]["issues"]]

    assert "no_volume" not in kinds("^NSEI", "india")        # indices have no volume
    assert "no_volume" not in kinds("EURUSD=X", "global")    # nor do currency pairs
    assert "no_volume" in kinds("RELIANCE", "india")         # but a share should


def test_classify_endpoint_returns_defaults():
    found = client.get("/instruments/classify",
                       params={"market": "global", "symbols": "GC=F, AAPL"}).json()
    assert [f["asset_class"] for f in found] == ["commodity_future", "global_stock"]
    assert found[0]["preset"]["tax_regime"] == "flat"
    assert client.get("/instruments/classify",
                      params={"market": "global", "symbols": "../x"}).status_code == 422


def test_crypto_tax_regime_is_applied():
    result = post(symbols=["BTC-USD"], market="global", tax_regime="no_offset").json()
    assert any("every winning trade" in line for line in result["assumptions"])
    
def test_the_web_page_is_allowed_to_call_the_api():
    """The browser sends a permission check first. If it fails, nothing works."""
    for path, method in [("/interpret", "POST"), ("/backtests", "POST"),
                         ("/strategies", "GET"), ("/export", "POST")]:
        response = client.options(path, headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": "content-type"})
        assert response.status_code == 200, path
        assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_other_websites_are_not_allowed():
    response = client.options("/interpret", headers={
        "Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in response.headers


SHORT = {**STRATEGY, "direction": "short"}


def test_short_selling_is_blocked_on_indian_shares_and_etfs():
    for symbol in ("RELIANCE", "GOLDBEES"):
        body = post(strategy=SHORT, symbols=[symbol]).json()
        assert body["results"] == []
        assert "not possible on Indian shares and ETFs" in body["errors"][0]["message"]


def test_short_selling_works_on_global_assets_and_indices():
    for symbol, market in (("AAPL", "global"), ("GC=F", "global"), ("^NSEI", "india")):
        result = post(strategy=SHORT, symbols=[symbol], market=market).json()
        assert result["errors"] == [], symbol
        assert result["results"][0]["direction"] == "short"
    assert any("Short positions" in line for line in result["assumptions"])


def test_the_classifier_says_who_can_be_shorted():
    found = client.get("/instruments/classify",
                       params={"market": "india", "symbols": "RELIANCE,^NSEBANK"}).json()
    assert [f["can_short"] for f in found] == [False, True]