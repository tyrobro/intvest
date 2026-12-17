import numpy as np
import pandas as pd
import pytest

from app.indicators import atr, ema, macd, rsi, sma

nan = np.nan


def check(actual, expected):
    np.testing.assert_allclose(actual.to_numpy(), expected)


def test_sma():
    check(sma(pd.Series([1.0, 2, 3, 4, 5]), 3), [nan, nan, 2, 3, 4])


def test_ema():
    check(ema(pd.Series([2.0, 4, 6, 12]), 3), [nan, nan, 4, 8])


def test_rsi():
    close = pd.Series([10.0, 11, 10, 12])
    check(rsi(close, 2), [nan, nan, 50, 100 * 1.25 / 1.5])


def test_rsi_flat_price_is_neutral():
    check(rsi(pd.Series([5.0] * 4), 2), [nan, nan, 50, 50])


def test_atr():
    df = pd.DataFrame({
        "high": [10.0, 12, 13, 15],
        "low": [8.0, 9, 11, 12],
        "close": [9.0, 11, 12, 14],
    })
    check(atr(df, 2), [nan, nan, 2.5, 2.75])


def test_macd_of_flat_price_is_zero():
    result = macd(pd.Series([100.0] * 40))
    assert result["macd"].first_valid_index() == 25
    assert result["signal"].first_valid_index() == 33
    assert (result.dropna() == 0).all().all()


def test_bad_period():
    with pytest.raises(ValueError):
        sma(pd.Series([1.0]), 0)


def test_no_look_ahead():
    """Adding future days must never change past values."""
    rng = np.random.default_rng(1)
    close = pd.Series(100 + rng.normal(0, 1, 200).cumsum())
    df = pd.DataFrame({"high": close + 1, "low": close - 1, "close": close})

    def everything(data):
        c = data["close"]
        return pd.concat(
            [sma(c, 20), ema(c, 20), rsi(c), atr(data), macd(c)], axis=1
        )

    pd.testing.assert_frame_equal(
        everything(df.iloc[:120]), everything(df).iloc[:120]
    )