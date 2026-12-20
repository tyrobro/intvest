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
        if symbol == "MISSING":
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
        if symbol == "RELAINCE":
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