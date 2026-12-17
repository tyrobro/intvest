import sys

from app.market_data import load_prices, suspicious_rows

symbols = sys.argv[1:]
if not symbols:
    sys.exit("Usage: python fetch.py SYMBOL [SYMBOL ...]")

for symbol in symbols:
    try:
        df = load_prices(symbol, "2018-01-01")
    except ValueError as error:
        print(error)
        continue
    print(f"\n{symbol.upper()}: {len(df)} days, "
          f"{df.index[0].date()} to {df.index[-1].date()}")
    print(df.tail())
    print(f"Rows to check: {len(suspicious_rows(df))}")