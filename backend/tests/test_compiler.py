from pathlib import Path

import pandas as pd
import pytest
from pydantic import ValidationError

from app.compiler import compile_signals
from app.dsl import Strategy

SAMPLE = Path(__file__).parent.parent / "examples" / "sample_strategy.json"
CLOSE = {"type": "price", "field": "close"}


def number(x):
    return {"type": "value", "value": x}


def make(entry, **extra):
    return Strategy.model_validate(
        {"version": 1, "name": "test", "entry": entry,
         "stop_loss_pct": 5, **extra}
    )


def prices(*closes):
    return pd.DataFrame({c: list(map(float, closes))
                         for c in ["open", "high", "low", "close", "volume"]})


def test_crossover_fires_only_on_the_crossing_day():
    strategy = make(
        {"type": "crossover", "left": CLOSE,
         "direction": "above", "right": number(10)},
    )
    signals = compile_signals(strategy, prices(9, 11, 12, 9, 10, 11))
    assert signals["entry"].tolist() == [False, True, False, False, False, True]
    assert not signals["exit"].any()


def test_and_group():
    def compare(op, x):
        return {"type": "comparison", "left": CLOSE,
                "operator": op, "right": number(x)}

    strategy = make({"type": "group", "operator": "AND",
                     "conditions": [compare(">", 10), compare("<", 13)]})
    signals = compile_signals(strategy, prices(9, 11, 12, 14))
    assert signals["entry"].tolist() == [False, True, True, False]


def test_warm_up_days_never_signal():
    strategy = make(
        {"type": "comparison", "left": {"type": "sma", "period": 3},
         "operator": ">", "right": number(0.5)},
    )
    signals = compile_signals(strategy, prices(1, 2, 3, 4))
    assert signals["entry"].tolist() == [False, False, True, True]


def test_sample_strategy_loads():
    strategy = Strategy.model_validate_json(SAMPLE.read_text(encoding="utf-8"))
    assert "SMA(20)[t] > SMA(50)[t]" in strategy.describe()


@pytest.mark.parametrize("left", [
    {"type": "vwap", "period": 5},                # unsupported indicator
    {"type": "sma"},                              # missing period
    {"type": "sma", "period": 0},                 # impossible period
    {"type": "sma", "period": 5, "code": "x"},    # unexpected field
    number(1),                                    # two fixed numbers
])
def test_invalid_rules_are_rejected(left):
    with pytest.raises(ValidationError):
        make({"type": "comparison", "left": left,
              "operator": ">", "right": number(1)})