"""Measures how well the local model interprets some known ideas."""
import json
import time
from pathlib import Path

from app.dsl import Strategy
from app.interpreter import MODEL, interpret

SAMPLE = Path(__file__).parent / "examples" / "sample_strategy.json"


def ema_cross(direction):
    return {"type": "crossover", "left": {"type": "ema", "period": 9},
            "direction": direction, "right": {"type": "ema", "period": 21}}


EMA_STRATEGY = {"version": 1, "name": "ema",
                "entry": ema_cross("above"), "exit": ema_cross("below")}

def rsi_compare(operator, level):
    return {"type": "comparison", "left": {"type": "rsi", "period": 14},
            "operator": operator, "right": {"type": "value", "value": level}}


SHORT_STRATEGY = {"version": 1, "name": "fade", "direction": "short",
                  "entry": rsi_compare(">", 70), "exit": rsi_compare("<", 50)}

# (idea, expected status, expected rules when the status is "ready")
CASES = [
    ("Buy when the 20-day SMA crosses above the 50-day SMA and RSI is above "
     "50. Exit when the 20 SMA crosses below the 50 SMA or on a 5% loss.",
     "ready", json.loads(SAMPLE.read_text(encoding="utf-8"))),
    ("Buy when the 9 EMA crosses above the 21 EMA. Sell when it crosses "
     "back below.", "ready", EMA_STRATEGY),
    ("Buy when momentum is strong.", "needs_clarification", None),
    ("Buy when RSI drops below 30.", "needs_clarification", None),
    ("Short the stock when RSI(14) goes above 70, cover when it is below 50.",
     "ready", SHORT_STRATEGY),
    ("Buy when RSI drops below 30 and short when it rises above 70.",
     "unsupported", None),
]


def canonical(node):
    """Makes the order of conditions inside AND/OR not matter."""
    if isinstance(node, list):
        return [canonical(item) for item in node]
    if not isinstance(node, dict):
        return node
    result = {key: canonical(value) for key, value in node.items()}
    if result.get("type") == "group":
        result["conditions"] = sorted(result["conditions"], key=str)
    return result


def rules_of(strategy):
    return canonical(strategy.model_dump(
        include={"entry", "exit", "stop_loss_pct", "direction"}))


def main():
    passed = 0
    print(f"Model: {MODEL}")
    for idea, status, expected in CASES:
        started = time.time()
        result = interpret([{"role": "user", "content": idea}])
        ok = result.status == status
        if ok and expected:
            wanted = Strategy.model_validate(expected)
            ok = rules_of(result.strategy) == rules_of(wanted)
        passed += ok
        print(f"\n{'PASS' if ok else 'FAIL'} "
              f"({time.time() - started:.0f}s) {idea}")
        print(result.rules or "\n".join(result.questions))
    print(f"\n{passed} of {len(CASES)} passed.")


if __name__ == "__main__":
    main()