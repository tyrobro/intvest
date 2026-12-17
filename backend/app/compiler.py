"""Turns a validated strategy into daily True/False buy and sell signals."""
import operator
from functools import reduce

import pandas as pd

from app.dsl import Strategy
from app.indicators import atr, ema, macd, rsi, sma

COMPARE = {
    ">": operator.gt, "<": operator.lt,
    ">=": operator.ge, "<=": operator.le,
}


def values(item, df: pd.DataFrame) -> pd.Series:
    match item.type:
        case "price":
            return df[item.field]
        case "value":
            return pd.Series(item.value, index=df.index)
        case "sma":
            return sma(df["close"], item.period)
        case "ema":
            return ema(df["close"], item.period)
        case "rsi":
            return rsi(df["close"], item.period)
        case "atr":
            return atr(df, item.period)
        case "macd":
            table = macd(df["close"], item.fast, item.slow, item.signal)
            return table[item.output]
    raise ValueError(f"Unknown operand: {item.type}")


def evaluate(condition, df: pd.DataFrame) -> pd.Series:
    if condition.type == "group":
        combine = operator.and_ if condition.operator == "AND" else operator.or_
        return reduce(combine, (evaluate(c, df) for c in condition.conditions))

    left = values(condition.left, df)
    right = values(condition.right, df)
    # Comparisons with a missing value (warm-up days) are always False.
    if condition.type == "comparison":
        return COMPARE[condition.operator](left, right)
    if condition.direction == "above":
        return (left > right) & (left.shift() <= right.shift())
    return (left < right) & (left.shift() >= right.shift())


def compile_signals(strategy: Strategy, df: pd.DataFrame) -> pd.DataFrame:
    """Signals are known only after that day's close."""
    entry = evaluate(strategy.entry, df)
    if strategy.exit is None:
        exit_ = pd.Series(False, index=df.index)
    else:
        exit_ = evaluate(strategy.exit, df)
    return pd.DataFrame({"entry": entry, "exit": exit_})