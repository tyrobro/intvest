import pandas as pd

from app.market_data import standardise
from app.quality import check_prices, liquidity_issue

TODAY = pd.Timestamp("2024-06-30").date()


def candles(days, close=100.0, **extra):
    data = {"open": close, "high": close + 1, "low": close - 1, "close": close,
            "volume": 1_000.0, "dividends": 0.0, "splits": 0.0}
    frame = pd.DataFrame({k: pd.Series(v, index=days) if not hasattr(v, "__len__") else v
                          for k, v in data.items()}, index=days)
    for column, values in extra.items():
        frame[column] = values
    return frame


def kinds(report):
    return {i["kind"] for i in report["issues"]}


def check(frame, start="2024-01-01", end=None):
    return check_prices(frame, pd.Timestamp(start), end, TODAY)


def test_clean_data_has_no_warnings():
    days = pd.bdate_range("2024-01-01", "2024-06-28")
    report = check(candles(days))
    assert report["bars"] == len(days)
    assert not [i for i in report["issues"] if i["severity"] == "warning"]


def test_late_start_and_stale_end_are_flagged():
    days = pd.bdate_range("2024-03-01", "2024-04-30")
    found = kinds(check(candles(days)))
    assert {"late_start", "stale_end"} <= found


def test_gaps_and_big_moves_are_listed_with_dates():
    days = pd.bdate_range("2024-01-01", "2024-06-28").delete(range(20, 40))
    close = pd.Series(100.0, index=days)
    close.iloc[60:] = 60.0   # a 40% drop in one day
    frame = candles(days, close=close)
    report = check(frame)
    assert {"gaps", "big_moves"} <= kinds(report)
    drop = next(i for i in report["issues"] if i["kind"] == "big_moves")
    assert drop["dates"] == [str(days[60].date())]


def test_broken_candles_and_zero_volume():
    days = pd.bdate_range("2024-01-01", "2024-06-28")
    frame = candles(days)
    frame.iloc[5, frame.columns.get_loc("high")] = 90.0   # high below the close
    frame.iloc[8, frame.columns.get_loc("volume")] = 0.0
    assert {"bad_candles", "no_volume"} <= kinds(check(frame))


def test_splits_and_dividends_are_reported_as_information():
    days = pd.bdate_range("2024-01-01", "2024-06-28")
    frame = candles(days)
    frame.iloc[10, frame.columns.get_loc("splits")] = 2.0
    frame.iloc[20, frame.columns.get_loc("dividends")] = 5.0
    report = check(frame)
    info = {i["kind"]: i for i in report["issues"] if i["severity"] == "info"}
    assert "2-for-1" in info["splits"]["message"]
    assert "1 dividend payment" in info["dividends"]["message"]


def test_large_orders_are_flagged():
    days = pd.bdate_range("2024-01-01", "2024-01-10")
    window = candles(days)  # volume 1,000 a day
    trades = pd.DataFrame({"entry_date": [days[1]], "exit_date": [days[4]],
                           "shares": [50]})   # 5% of the day's volume
    issue = liquidity_issue(trades, window)
    assert issue["kind"] == "liquidity" and "5.0%" in issue["message"]
    assert liquidity_issue(trades.assign(shares=[5]), window) is None


def test_prices_are_standardised_to_split_adjusted_plus_dividends():
    index = pd.DatetimeIndex(pd.to_datetime(["2024-01-01", "2024-01-02"])
                             .tz_localize("Asia/Kolkata"))
    raw = pd.DataFrame({"Open": [1.0, 2], "High": [2.0, 3], "Low": [1.0, 1],
                        "Close": [2.0, 2], "Adj Close": [1.9, 2], "Volume": [10, 20],
                        "Dividends": [0, 5.0], "Stock Splits": [0, 2.0]}, index=index)
    frame = standardise(raw)
    assert list(frame.columns) == ["open", "high", "low", "close", "volume",
                                   "dividends", "splits"]
    assert frame["close"].tolist() == [2.0, 2.0]          # not the Adj Close
    assert frame["dividends"].tolist() == [0.0, 5.0]
    assert frame.index[0] == pd.Timestamp("2024-01-01") and frame.index.tz is None