import pandas as pd
import pytest

from app.engine import Settings, run_backtest
from app.money import tax_estimate


def trade(entry, exit_, pnl):
    return {"entry_date": pd.Timestamp(entry), "exit_date": pd.Timestamp(exit_),
            "pnl": pnl, "reason": "signal"}


def tax(*trades, exemption=125_000, cess=0):
    return tax_estimate(pd.DataFrame(trades), 20, 12.5, exemption, cess)


def test_short_term_gain_is_taxed_at_the_short_term_rate():
    assert tax(trade("2024-05-01", "2024-06-01", 10_000)) == pytest.approx(2000)


def test_long_term_gain_uses_the_yearly_exemption():
    gain = trade("2023-01-01", "2024-05-01", 225_000)
    assert tax(gain) == pytest.approx(100_000 * 0.125)


def test_short_term_loss_reduces_long_term_gain_in_the_same_year():
    loss = trade("2024-05-01", "2024-06-01", -20_000)
    gain = trade("2023-01-01", "2024-07-01", 150_000)
    assert tax(loss, gain) == pytest.approx((150_000 - 20_000 - 125_000) * 0.125)


def test_losses_do_not_cross_financial_years():
    loss = trade("2024-05-01", "2024-06-01", -20_000)   # FY 2024-25
    gain = trade("2025-04-10", "2025-05-01", 10_000)    # FY 2025-26
    assert tax(loss, gain) == pytest.approx(2000)


def test_open_trades_are_not_taxed_and_cess_is_added():
    open_trade = {**trade("2024-05-01", "2024-06-01", 10_000), "reason": "open"}
    assert tax(open_trade) == 0
    assert tax(trade("2024-05-01", "2024-06-01", 10_000), cess=4) == pytest.approx(2080)


def test_engine_reports_charges_and_the_flat_sale_fee():
    days = pd.date_range("2024-01-01", periods=4)
    df = pd.DataFrame(100.0, index=days, columns=["open", "low", "close"])
    signals = pd.DataFrame({"entry": [True, False, False, False],
                            "exit": [False, True, False, False]}, index=days)
    settings = Settings(capital=1000, cost_pct=1, slippage_pct=0, sell_fee=5)
    result = run_backtest(df, signals, None, settings)
    assert result.charges == pytest.approx(9 + 9 + 5)   # buy, sell, flat fee
    assert result.trades.iloc[0].pnl == pytest.approx(-23)
    
def dividend_run(held_from, sold_on=None, ex_day=2, per_share=5.0):
    """Price is flat at 100. Capital 1000 buys 10 shares. Dividend goes ex on ex_day."""
    days = pd.date_range("2024-01-01", periods=6)
    dividends = [per_share if i == ex_day else 0.0 for i in range(6)]
    df = pd.DataFrame({"open": 100.0, "low": 100.0, "close": 100.0,
                       "dividends": dividends}, index=days)
    signals = pd.DataFrame({"entry": [i == held_from for i in range(6)],
                            "exit": [i == sold_on for i in range(6)]}, index=days)
    free = Settings(capital=1000, cost_pct=0, slippage_pct=0)
    return run_backtest(df, signals, None, free)


def test_dividend_is_paid_to_shares_held_before_the_ex_date():
    result = dividend_run(held_from=0)          # bought at day 1's open
    assert result.dividends == pytest.approx(50)
    assert result.equity.iloc[-1] == pytest.approx(1050)
    assert result.trades.iloc[0].dividends == pytest.approx(50)


def test_selling_on_the_ex_date_still_earns_the_dividend():
    result = dividend_run(held_from=0, sold_on=1)   # sold at day 2's open = ex-date
    assert result.dividends == pytest.approx(50)


def test_buying_on_the_ex_date_earns_nothing():
    result = dividend_run(held_from=1)          # bought at day 2's open = ex-date
    assert result.dividends == 0


def test_dividend_tax_is_separate_from_capital_gains_tax():
    from app.money import summarise
    result = dividend_run(held_from=0)
    money = summarise(result, 1000, 20, 12.5, 125_000, 4, dividend_tax_pct=30)
    assert money["dividends"] == pytest.approx(50)
    assert money["dividend_tax"] == pytest.approx(50 * 0.30 * 1.04)
    assert money["net_profit"] == pytest.approx(50 - money["dividend_tax"])
    assert money["gross_profit"] - money["charges"] - money["slippage"] \
        - money["tax"] == pytest.approx(money["net_profit"])
        
def test_flat_tax_with_offset_lets_losses_reduce_gains_within_a_year():
    from app.money import flat_tax
    trades = pd.DataFrame([trade("2024-05-01", "2024-06-01", 10_000),
                           trade("2024-07-01", "2024-08-01", -4_000)])
    assert flat_tax(trades, 30, 0, offset=True) == pytest.approx(6_000 * 0.30)


def test_flat_tax_with_offset_does_not_cross_financial_years():
    from app.money import flat_tax
    trades = pd.DataFrame([trade("2024-05-01", "2024-06-01", -4_000),     # FY 2024-25
                           trade("2025-05-01", "2025-06-01", 10_000)])    # FY 2025-26
    assert flat_tax(trades, 30, 0, offset=True) == pytest.approx(3_000)


def test_crypto_style_tax_ignores_losses_and_does_not_deduct_fees():
    from app.money import flat_tax
    trades = pd.DataFrame([{**trade("2024-05-01", "2024-06-01", 10_000), "fees": 100},
                           {**trade("2024-07-01", "2024-08-01", -4_000), "fees": 50}])
    assert flat_tax(trades, 30, 0, offset=False) == pytest.approx(10_100 * 0.30)


def test_long_term_threshold_can_be_two_years():
    held = trade("2023-01-01", "2024-05-01", 10_000)          # about 16 months
    one_year = tax_estimate(pd.DataFrame([held]), 30, 12.5, 0, 0, long_term_days=365)
    two_years = tax_estimate(pd.DataFrame([held]), 30, 12.5, 0, 0, long_term_days=730)
    assert one_year == pytest.approx(1_250)                   # long-term rate
    assert two_years == pytest.approx(3_000)                  # still short-term


def test_summary_uses_the_chosen_regime():
    from app.money import summarise
    result = dividend_run(held_from=0)
    gains_only = summarise(result, 1000, 20, 12.5, 0, 0, regime="no_offset", flat_tax_pct=30)
    assert gains_only["capital_gains_tax"] == 0          # nothing was sold, so no gain taxed


def test_engine_records_fees_per_trade():
    days = pd.date_range("2024-01-01", periods=4)
    df = pd.DataFrame(100.0, index=days, columns=["open", "low", "close"])
    signals = pd.DataFrame({"entry": [True, False, False, False],
                            "exit": [False, True, False, False]}, index=days)
    settings = Settings(capital=1000, cost_pct=1, slippage_pct=0, sell_fee=5)
    result = run_backtest(df, signals, None, settings)
    assert result.trades.iloc[0].fees == pytest.approx(9 + 9 + 5)


def test_small_accounts_report_skipped_buys_instead_of_failing_silently():
    days = pd.date_range("2024-01-01", periods=4)
    df = pd.DataFrame(500.0, index=days, columns=["open", "low", "close"])
    signals = pd.DataFrame({"entry": [True, False, False, False],
                            "exit": [False, False, False, False]}, index=days)
    free = Settings(capital=100, cost_pct=0, slippage_pct=0)
    result = run_backtest(df, signals, None, free)
    assert result.skipped == 1 and result.trades.empty


def test_fractional_assets_can_be_bought_in_parts():
    days = pd.date_range("2024-01-01", periods=4)
    df = pd.DataFrame(500.0, index=days, columns=["open", "low", "close"])
    signals = pd.DataFrame({"entry": [True, False, False, False],
                            "exit": [False, False, False, False]}, index=days)
    settings = Settings(capital=100, cost_pct=0, slippage_pct=0, fractional=True)
    result = run_backtest(df, signals, None, settings)
    assert result.skipped == 0
    assert result.trades.iloc[0].shares == pytest.approx(0.2)