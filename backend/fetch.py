import sys

import pandas as pd

from app.market_data import load_prices
from app.quality import check_prices

symbols = sys.argv[1:]
if not symbols:
    sys.exit("Usage: python fetch.py SYMBOL [SYMBOL ...]")

START = "2018-01-01"
for symbol in symbols:
    try:
        df = load_prices(symbol, START)
    except ValueError as error:
        print(error)
        continue
    print(f"\n{symbol.upper()}: {len(df)} days, "
          f"{df.index[0].date()} to {df.index[-1].date()}")
    print(df[["open", "high", "low", "close", "volume"]].tail())

    actions = df[(df["dividends"] > 0) | (df["splits"] != 0)]
    print("\nLatest dividends and splits (compare with a chart site):")
    print(actions[["close", "dividends", "splits"]].tail(8).to_string()
          if len(actions) else "none")

    print("\nData check:")
    for issue in check_prices(df, pd.Timestamp(START), None)["issues"]:
        dates = f"  {', '.join(issue['dates'])}" if issue["dates"] else ""
        print(f"- [{issue['severity']}] {issue['message']}{dates}")