import sys
from pathlib import Path

from app.compiler import compile_signals
from app.dsl import Strategy
from app.market_data import load_prices

if len(sys.argv) != 3:
    sys.exit("Usage: python signals.py STRATEGY.json SYMBOL")

path, symbol = sys.argv[1:]
strategy = Strategy.model_validate_json(Path(path).read_text(encoding="utf-8"))
signals = compile_signals(strategy, load_prices(symbol, "2018-01-01"))

print(strategy.describe())
for column in ["entry", "exit"]:
    days = signals.index[signals[column]]
    print(f"\n{len(days)} {column} signals. Latest:")
    for day in days[-5:]:
        print(f"  {day.date()}")