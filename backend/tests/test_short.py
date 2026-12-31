import pandas as pd
import pytest
from pydantic import ValidationError

from app.dsl import Strategy
from app.engine import Settings, run_backtest
from app.money import summarise

FREE = Settings(capital=1000, cost_pct=0, slippage_pct=0)
CLOSE = {"type": "price", "field": "close"}


def make(**extra):
    return Strategy.model_validate({
        "version": 1, "name": "t", "stop_loss_pct": 5,
        "entry": {"type": "comparison", "left": CLOSE, "operator": ">",
                  "right": {"type": "value", "value": 1}}, **extra})


def short(rows, entry=(), exit_=(), stop=None, settings=FREE, dividends=None):
    """rows are (open, high, low, close). The strategy is short."""
    days = pd.date_range("2024-01-01", periods=len(rows))
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=days)
    if dividends:
        df["dividends"] = [dividends.get(i, 0.0) for i in range(len(rows))]
    signals = pd.DataFrame(
        {"entry": [i in entry for i in range(len(rows))],
         "exit": [i in exit_ for i in range(len(rows))]}, index=days)
    return run_backtest(df, signals, stop, settings, "short")


FALLING = [(100, 100, 100, 100), (100, 101, 99, 95), (95, 96, 90, 90), (90, 91, 89, 90)]


def test_direction_defaults_to_long_and_rejects_anything_else():
    assert make().direction == "long"
    assert make(direction="short").direction == "short"
    with pytest.raises(ValidationError):
        make(direction="sideways")


def test_short_rules_read_correctly():
    text = make(direction="short").describe()
    assert "Sell short when" in text and "Buy back when" in text
    assert "5% above entry price" in text
    assert "Buy when" in make().describe() and "below entry price" in make().describe()


def test_a_short_profits_when_the_price_falls():
    result = short(FALLING, entry={0}, exit_={2})
    trade = result.trades.iloc[0]
    assert (trade.entry_price, trade.exit_price, trade.shares) == (100, 90, 10)
    assert trade.pnl == pytest.approx(100) and trade.return_pct == pytest.approx(10)
    assert result.equity.iloc[-1] == pytest.approx(1100)


def test_a_short_is_marked_to_market_every_day():
    result = short(FALLING, entry={0}, exit_={2})
    # sold 10 at 100 (cash 2,000). At a close of 95 buying back costs 950.
    assert result.equity.tolist() == pytest.approx([1000, 1050, 1100, 1100])


def test_a_short_loses_when_the_price_rises():
    rising = [(100, 100, 100, 100), (100, 101, 99, 105), (105, 111, 104, 110), (110, 111, 109, 110)]
    trade = short(rising, entry={0}, exit_={2}).trades.iloc[0]
    assert trade.pnl == pytest.approx(-100)


def test_stop_loss_sits_above_a_short_and_fills_at_the_stop():
    rows = [(100, 100, 100, 100), (100, 101, 99, 100), (101, 106, 100, 104), (104, 104, 103, 103)]
    trade = short(rows, entry={0}, stop=5).trades.iloc[0]
    assert trade.reason == "stop-loss" and trade.exit_price == pytest.approx(105)
    assert trade.pnl == pytest.approx(-50)


def test_a_gap_above_the_stop_fills_at_the_open():
    rows = [(100, 100, 100, 100), (100, 101, 99, 100), (108, 110, 107, 109), (109, 109, 108, 108)]
    trade = short(rows, entry={0}, stop=5).trades.iloc[0]
    assert trade.exit_price == pytest.approx(108) and trade.reason == "stop-loss"


def test_costs_are_charged_on_both_sides_of_a_short():
    costly = Settings(capital=1000, cost_pct=1, slippage_pct=0)
    result = short(FALLING, entry={0}, exit_={2}, settings=costly)
    trade = result.trades.iloc[0]
    # 9 shares sold at 100 (891 after 1%), bought back at 90 for 810 plus 8.10 fee
    assert trade.shares == 9
    assert trade.pnl == pytest.approx(891 - 818.1)
    assert trade.fees == pytest.approx(9 + 8.1)
    assert result.charges == pytest.approx(17.1)


def test_slippage_works_against_a_short():
    slippy = Settings(capital=1000, cost_pct=0, slippage_pct=1)
    trade = short(FALLING, entry={0}, exit_={2}, settings=slippy).trades.iloc[0]
    assert trade.entry_price == pytest.approx(99)      # sold a little lower
    assert trade.exit_price == pytest.approx(90.9)     # bought back a little higher


def test_a_short_pays_the_dividend_and_it_is_not_taxed_as_income():
    result = short(FALLING, entry={0}, exit_={2}, dividends={2: 2.0})
    assert result.dividends == pytest.approx(-20)
    assert result.trades.iloc[0].dividends == pytest.approx(-20)
    assert result.equity.iloc[-1] == pytest.approx(1100 - 20)
    money = summarise(result, 1000, 20, 12.5, 0, 0, dividend_tax_pct=30)
    assert money["dividend_tax"] == 0


def test_opening_a_short_on_the_ex_date_owes_no_dividend():
    result = short(FALLING, entry={0}, exit_={2}, dividends={1: 2.0})   # the day it opens
    assert result.dividends == 0


def test_a_long_still_works_the_same_way():
    rows = [(100, 100, 100, 100), (100, 101, 99, 105), (105, 111, 104, 110), (110, 111, 109, 110)]
    days = pd.date_range("2024-01-01", periods=4)
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=days)
    signals = pd.DataFrame({"entry": [True, False, False, False],
                            "exit": [False, False, True, False]}, index=days)
    trade = run_backtest(df, signals, None, FREE).trades.iloc[0]   # direction defaults to long
    assert trade.pnl == pytest.approx(100)