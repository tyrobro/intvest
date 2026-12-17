import numpy as np
import pandas as pd


def _check_period(period: int) -> None:
    if not isinstance(period, int) or period < 1:
        raise ValueError("period must be a positive whole number")


def sma(series: pd.Series, period: int) -> pd.Series:
    _check_period(period)
    return series.rolling(period).mean()


def _seeded_average(series: pd.Series, period: int, alpha: float) -> pd.Series:
    """Exponential average that starts from the mean of the first `period` values."""
    _check_period(period)
    result = pd.Series(np.nan, index=series.index)
    valid = series.dropna()
    if len(valid) < period:
        return result
    seeded = valid.iloc[period - 1:].copy()
    seeded.iloc[0] = valid.iloc[:period].mean()
    result.loc[seeded.index] = seeded.ewm(alpha=alpha, adjust=False).mean()
    return result


def ema(series: pd.Series, period: int) -> pd.Series:
    return _seeded_average(series, period, 2 / (period + 1))


def wilder(series: pd.Series, period: int) -> pd.Series:
    return _seeded_average(series, period, 1 / period)


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    change = close.diff()
    gain = wilder(change.clip(lower=0), period)
    loss = wilder(-change.clip(upper=0), period)
    total = gain + loss
    # A completely flat price has no gains or losses: call that neutral.
    return (100 * gain / total).where(total != 0, 50.0)


def macd(close: pd.Series, fast: int = 12, slow: int = 26,
         signal: int = 9) -> pd.DataFrame:
    if fast >= slow:
        raise ValueError("fast period must be smaller than slow period")
    line = ema(close, fast) - ema(close, slow)
    signal_line = ema(line, signal)
    return pd.DataFrame(
        {"macd": line, "signal": signal_line, "histogram": line - signal_line}
    )


def atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    previous = df["close"].shift()
    ranges = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - previous).abs(),
            (df["low"] - previous).abs(),
        ],
        axis=1,
    )
    # The first day has no previous close, so it has no true range.
    true_range = ranges.max(axis=1).where(previous.notna())
    return wilder(true_range, period)