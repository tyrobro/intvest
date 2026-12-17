import argparse
from pathlib import Path

import pandas as pd

from app.compiler import compile_signals
from app.dsl import Strategy
from app.engine import Settings, run_backtest
from app.market_data import load_prices, suspicious_rows
from app.metrics import performance, trade_stats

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
    parser.add_argument("--cost", type=float, default=0.15)
    parser.add_argument("--slippage", type=float, default=0.05)
    return parser.parse_args()


def report(symbol, strategy, args, settings):
    # Extra earlier history lets indicators warm up before the start date.
    warm_up = str((pd.Timestamp(args.start) - pd.DateOffset(years=3)).date())
    data = load_prices(symbol, warm_up)
    signals = compile_signals(strategy, data)
    window = data.loc[args.start:args.end]
    if len(window) < 2:
        raise ValueError(f"{symbol}: not enough data in that period")

    result = run_backtest(window, signals, strategy.stop_loss_pct, settings)
    capital = settings.capital
    columns = {
        "Strategy": performance(result.equity, capital),
        "Buy & hold": performance(
            capital * window["close"] / window["close"].iloc[0], capital),
    }
    try:
        nifty = load_prices("^NSEI", warm_up).loc[args.start:args.end, "close"]
        columns["NIFTY 50"] = performance(
            capital * nifty / nifty.iloc[0], capital)
    except ValueError as error:
        print(error)

    print(f"\n=== {symbol.upper()}  {window.index[0].date()} to "
          f"{window.index[-1].date()} ===")
    print(f"{'':16}" + "".join(f"{name:>13}" for name in columns))
    for label, key, show in [
        ("Total return", "total_return", pct), ("CAGR", "cagr", pct),
        ("Max drawdown", "max_drawdown", pct), ("Sharpe", "sharpe", num),
        ("Sortino", "sortino", num),
    ]:
        print(f"{label:16}" +
              "".join(f"{show(c[key]):>13}" for c in columns.values()))

    stats = trade_stats(result.trades)
    print(f"\nClosed trades:  {stats['trades']}")
    print(f"Win rate:       {pct(stats['win_rate'])}")
    print(f"Profit factor:  {num(stats['profit_factor'])}")
    print(f"Average win:    {num(stats['average_win'])}")
    print(f"Average loss:   {num(stats['average_loss'])}")
    print(f"Time in market: {pct(result.in_market.mean())}")
    if (result.trades["reason"] == "open").any():
        print("One position is still open and is not counted above.")
    odd = len(suspicious_rows(window))
    if odd:
        print(f"Warning: {odd} data rows look unusual.")

    RESULTS.mkdir(exist_ok=True)
    file = RESULTS / f"{symbol.upper()}_trades.csv"
    result.trades.to_csv(file, index=False)
    print(f"Trades saved to results/{file.name}")


def main():
    args = arguments()
    strategy = Strategy.model_validate_json(
        Path(args.strategy).read_text(encoding="utf-8"))
    settings = Settings(args.capital, args.fraction, args.cost, args.slippage)
    print(strategy.describe())

    for symbol in args.symbols:
        try:
            report(symbol, strategy, args, settings)
        except ValueError as error:
            print(error)

    print(f"\nAssumptions: signals at the close, filled at the next open; "
          f"{settings.cost_pct}% cost and {settings.slippage_pct}% slippage "
          f"per side; {settings.fraction:.0%} of cash per trade; whole shares."
          f"\nBenchmarks have no costs. NIFTY 50 excludes dividends. Sharpe "
          f"and Sortino use a 0% risk-free rate.\nPicking stocks listed today "
          f"can flatter results. Past performance does not predict the future.")


if __name__ == "__main__":
    main()