"""Measures how well the local model interprets some known ideas."""
import time

from app.interpreter import MODEL, interpret

CASES = [
    ("Buy when the 20-day SMA crosses above the 50-day SMA and RSI is above "
     "50. Exit when the 20 SMA crosses below the 50 SMA or on a 5% loss.",
     "ready"),
    ("Buy when the 9 EMA crosses above the 21 EMA. Sell when it crosses "
     "back below.", "ready"),
    ("Buy when momentum is strong.", "needs_clarification"),
    ("Buy when RSI drops below 30.", "needs_clarification"),
    ("Short the stock when RSI goes above 70, cover below 50.",
     "unsupported"),
]

passed = 0
print(f"Model: {MODEL}")
for idea, expected in CASES:
    started = time.time()
    result = interpret([{"role": "user", "content": idea}])
    ok = result.status == expected
    passed += ok
    print(f"\n{'PASS' if ok else 'FAIL'} ({time.time() - started:.0f}s) "
          f"{idea}")
    print(result.rules or "\n".join(result.questions))
print(f"\n{passed} of {len(CASES)} passed. Read the rules above too: a "
      "matching status does not prove the rules are right.")