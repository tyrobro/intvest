import pandas as pd
import pytest

from app.engine import Settings, run_backtest
from app.metrics import performance

FREE = Settings(capital=1000, cost_pct=0, slippage_pct=0)


def run(rows, entry=(), exit_=(), stop=None, settings=FREE):
    """rows are (open, low, close); entry and exit are day numbers."""
    days = pd.date_range("2024-01-01", periods=len(rows))
    df = pd.DataFrame(rows, columns=["open", "low", "close"], index=days)
    signals = pd.DataFrame(
        {"entry": [i in entry for i in range(len(rows))],
         "exit": [i in exit_ for i in range(len(rows))]}, index=days)
    return run_backtest(df, signals, stop, settings)


def test_orders_fill_at_next_open():
    rows = [(90, 90, 95), (100, 99, 105), (106, 104, 108), (110, 109, 111)]
    trade = run(rows, entry={0}, exit_={2}).trades.iloc[0]
    assert (trade.entry_price, trade.exit_price) == (100, 110)
    assert (trade.shares, trade.pnl) == (10, 100)


def test_stop_loss_fills_at_stop_price():
    rows = [(100, 100, 100), (100, 99, 100), (99, 94, 98)]
    trade = run(rows, entry={0}, stop=5).trades.iloc[0]
    assert trade.exit_price == pytest.approx(95)
    assert trade.reason == "stop-loss"


def test_gap_below_stop_fills_at_open():
    rows = [(100, 100, 100), (100, 99, 100), (90, 88, 89)]
    assert run(rows, entry={0}, stop=5).trades.iloc[0].exit_price == 90


def test_stop_loss_works_on_the_entry_day():
    rows = [(100, 100, 100), (100, 90, 92)]
    trade = run(rows, entry={0}, stop=5).trades.iloc[0]
    assert trade.entry_date == trade.exit_date


def test_costs_are_charged_on_both_sides():
    rows = [(100, 100, 100)] * 4
    settings = Settings(capital=1000, cost_pct=1, slippage_pct=0)
    result = run(rows, entry={0}, exit_={1}, settings=settings)
    assert result.trades.iloc[0].pnl == pytest.approx(-18)
    assert result.equity.iloc[-1] == pytest.approx(982)


def test_open_position_is_marked_to_market():
    result = run([(100, 100, 100), (100, 100, 120)], entry={0})
    assert result.trades.iloc[0].reason == "open"
    assert result.equity.iloc[-1] == 1200


def test_signal_on_last_day_is_not_traded():
    assert run([(100, 100, 100)] * 2, entry={1}).trades.empty


def test_performance():
    days = pd.date_range("2024-01-01", periods=4)
    stats = performance(pd.Series([100.0, 120, 90, 108], index=days), 100)
    assert stats["total_return"] == pytest.approx(0.08)
    assert stats["max_drawdown"] == pytest.approx(-0.25)