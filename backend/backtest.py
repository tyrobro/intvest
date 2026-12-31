import argparse
from pathlib import Path

import pandas as pd

from app.dsl import Strategy
from app.service import BacktestRequest, run

RESULTS = Path(__file__).parent / "results"


def pct(x):
    return "n/a" if x is None else f"{x * 100:.1f}%"


def num(x):
    return "n/a" if x is None else f"{x:.2f}"


def arguments():
    parser = argparse.ArgumentParser(description="Backtest a strategy")
    parser.add_argument("strategy")
    parser.add_argument("symbols", nargs="+")
    parser.add_argument("--start", default="2019-01-01")
    parser.add_argument("--end")
    parser.add_argument("--capital", type=float, default=100_000)
    parser.add_argument("--fraction", type=float, default=1.0)
    parser.add_argument("--brokerage", type=float, default=0.0)
    parser.add_argument("--slippage", type=float, default=0.05)
    parser.add_argument("--market", choices=["india", "global"], default="india")
    return parser.parse_args()


def show(result):
    print(f"\n=== {result['symbol']}  {result['start']} to "
          f"{result['end']} ===")
    names = {"strategy": "Strategy", "buy_and_hold": "Buy & hold",
             "benchmark": result["benchmark_name"] or "Benchmark"}
    columns = {names[k]: v for k, v in result["performance"].items() if v}
    print(f"{'':16}" + "".join(f"{name:>13}" for name in columns))
    for label, key, fmt in [
        ("Total return", "total_return", pct), ("CAGR", "cagr", pct),
        ("Max drawdown", "max_drawdown", pct), ("Sharpe", "sharpe", num),
        ("Sortino", "sortino", num),
    ]:
        print(f"{label:16}" +
              "".join(f"{fmt(c[key]):>13}" for c in columns.values()))

    stats = result["stats"]
    print(f"\nClosed trades:  {stats['trades']}")
    print(f"Win rate:       {pct(stats['win_rate'])}")
    print(f"Profit factor:  {num(stats['profit_factor'])}")
    print(f"Average win:    {num(stats['average_win'])}")
    print(f"Average loss:   {num(stats['average_loss'])}")
    print(f"Time in market: {pct(result['time_in_market'])}")
    for warning in result["warnings"]:
        print(f"Note: {warning}")

    RESULTS.mkdir(exist_ok=True)
    file = RESULTS / f"{result['symbol']}_trades.csv"
    pd.DataFrame(result["trades"]).to_csv(file, index=False)
    print(f"Trades saved to results/{file.name}")


def main():
    args = arguments()
    strategy = Strategy.model_validate_json(
        Path(args.strategy).read_text(encoding="utf-8"))
    report = run(BacktestRequest(
        strategy=strategy, symbols=args.symbols, start=args.start,
        end=args.end, capital=args.capital, fraction=args.fraction,
        cost_pct=args.brokerage, slippage_pct=args.slippage, market=args.market,
    ))

    print(report["rules"])
    for result in report["results"]:
        show(result)
    for error in report["errors"]:
        print(f"\n{error['message']}")
    print("\nAssumptions:")
    for line in report["assumptions"]:
        print(f"- {line}")


if __name__ == "__main__":
    main()