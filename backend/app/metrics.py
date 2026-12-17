import math

import pandas as pd


def performance(equity: pd.Series, capital: float) -> dict:
    returns = equity.pct_change()
    returns.iloc[0] = equity.iloc[0] / capital - 1
    total = equity.iloc[-1] / capital - 1
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    peak = equity.cummax().clip(lower=capital)
    spread = returns.std()
    downside = math.sqrt((returns.clip(upper=0) ** 2).mean())
    yearly = math.sqrt(252)
    return {
        "total_return": total,
        "cagr": (1 + total) ** (1 / years) - 1 if years >= 1 else None,
        "max_drawdown": (equity / peak - 1).min(),
        "sharpe": returns.mean() / spread * yearly if spread > 0 else None,
        "sortino": returns.mean() / downside * yearly if downside > 0 else None,
    }


def trade_stats(trades: pd.DataFrame) -> dict:
    closed = trades[trades["reason"] != "open"]
    wins = closed.loc[closed["pnl"] > 0, "pnl"]
    losses = closed.loc[closed["pnl"] <= 0, "pnl"]
    return {
        "trades": len(closed),
        "win_rate": len(wins) / len(closed) if len(closed) else None,
        "profit_factor": (wins.sum() / -losses.sum()
                          if losses.sum() < 0 else None),
        "average_win": wins.mean() if len(wins) else None,
        "average_loss": losses.mean() if len(losses) else None,
    }