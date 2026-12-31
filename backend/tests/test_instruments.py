import pandas as pd
import pytest

from app.fx import to_inr
from app.instruments import PRESETS, classify
from app.service import BacktestSettings


@pytest.mark.parametrize("symbol, market, asset_class, currency, ticker", [
    ("RELIANCE", "india", "india_share", "INR", "RELIANCE.NS"),
    ("goldbees", "india", "india_etf", "INR", "GOLDBEES.NS"),
    ("^NSEBANK", "india", "india_index", "INR", "^NSEBANK"),
    ("AAPL", "global", "global_stock", "USD", "AAPL"),
    ("BRK-B", "global", "global_stock", "USD", "BRK-B"),
    ("7203.T", "global", "global_stock", "OTHER", "7203.T"),
    ("GC=F", "global", "commodity_future", "USD", "GC=F"),
    ("EURUSD=X", "global", "forex", "USD", "EURUSD=X"),
    ("USDINR=X", "global", "forex", "INR", "USDINR=X"),
    ("USDJPY=X", "global", "forex", "OTHER", "USDJPY=X"),
    ("BTC-USD", "global", "crypto", "USD", "BTC-USD"),
    ("BTC-INR", "global", "crypto", "INR", "BTC-INR"),
    ("^GSPC", "global", "global_index", "USD", "^GSPC"),
    ("^FTSE", "global", "global_index", "OTHER", "^FTSE"),
])
def test_symbols_are_classified(symbol, market, asset_class, currency, ticker):
    found = classify(symbol, market)
    assert (found.asset_class, found.currency, found.ticker) == (asset_class, currency, ticker)


def test_benchmarks_and_data_expectations():
    assert classify("RELIANCE", "india").benchmark == ("^NSEI", "NIFTY 50")
    assert classify("AAPL", "global").benchmark == ("^GSPC", "S&P 500")
    assert classify("7203.T", "global").benchmark is None
    assert classify("GC=F", "global").benchmark is None
    assert not classify("^NSEI", "india").expects_volume
    assert not classify("EURUSD=X", "global").expects_volume
    assert classify("BTC-USD", "global").big_move > classify("AAPL", "global").big_move


@pytest.mark.parametrize("asset_class", PRESETS)
def test_every_preset_is_a_valid_request(asset_class):
    """The defaults sent to the interface must be accepted by the backtest."""
    preset = {k: v for k, v in PRESETS[asset_class].items() if k not in ("label", "kind", "note")}
    BacktestSettings(symbols=["X"], **preset)


def test_describe_leaves_out_text_from_the_numbers():
    described = classify("GC=F", "global").describe()
    assert described["label"] == "Commodity futures"
    assert described["kind"] == "Commodity future"
    assert "label" not in described["preset"] and "brokerage_pct" in described["preset"]


def test_dollar_prices_convert_with_the_latest_known_rate():
    days = pd.bdate_range("2024-01-01", periods=3)            # Mon, Tue, Wed
    df = pd.DataFrame({"open": 10.0, "high": 12.0, "low": 9.0, "close": 11.0,
                       "volume": 5.0, "dividends": [0.0, 1.0, 0.0]}, index=days)
    rate = pd.Series([80.0, 82.0], index=[days[0], days[2]])  # none on Tuesday
    out = to_inr(df, rate)
    assert out["close"].tolist() == [880.0, 880.0, 902.0]     # Tuesday uses Monday's rate
    assert out["dividends"].tolist() == [0.0, 80.0, 0.0]
    assert out["volume"].tolist() == [5.0] * 3                # volume is not money


def test_missing_exchange_rates_are_an_error():
    days = pd.bdate_range("2024-01-01", periods=2)
    df = pd.DataFrame({"close": [1.0, 2.0]}, index=days)
    with pytest.raises(ValueError, match="Exchange rates"):
        to_inr(df, pd.Series(dtype=float))


def test_currency_moves_while_holding_are_part_of_the_rupee_profit():
    from app.engine import Result
    from app.fx import to_rupees
    days = pd.bdate_range("2024-01-01", periods=3)
    rates = pd.Series([70.0, 75.0, 80.0], index=days)
    trades = pd.DataFrame([{
        "entry_date": days[0], "entry_price": 100.0, "shares": 10, "exit_date": days[2],
        "exit_price": 110.0, "reason": "signal", "pnl": 95.0, "return_pct": 9.5,
        "dividends": 0.0, "fees": 5.0}])
    result = Result(pd.Series([1000.0, 1000.0, 1095.0], index=days),
                    pd.Series([True, True, False], index=days), trades,
                    charges=5.0, slippage=0.0, dividends=0.0)
    rupees = to_rupees(result, rates)
    # bought at 100 x 70 = 7,000 a share, sold at 110 x 80 = 8,800, minus 5 x 80 of fees
    assert rupees.trades.iloc[0].pnl == pytest.approx(10 * (8800 - 7000) - 5 * 80)
    assert rupees.equity.tolist() == [70_000.0, 75_000.0, 87_600.0]
    
def test_only_indian_shares_and_etfs_cannot_be_shorted():
    from app.instruments import Instrument
    cannot = {c for c in PRESETS if not Instrument("X", "global", "X", c, "USD").can_short}
    assert cannot == {"india_share", "india_etf"}