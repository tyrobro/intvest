"use client";
import { useEffect, useRef, useState } from "react";
import { inr, inr2, num, pct, tone } from "../format";

function useCount(target: number) {
  const [value, setValue] = useState(target);
  const from = useRef(target);
  useEffect(() => {
    const start = performance.now();
    const a = from.current;
    let raf = 0;
    const tick = (now: number) => {
      const k = Math.min(1, (now - start) / 500);
      const v = a + (target - a) * (1 - Math.pow(1 - k, 3));
      from.current = v;
      setValue(v);
      if (k < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target]);
  return value;
}

export default function Kpis({ result }: { result: any }) {
  const m = result.money;
  const net = useCount(m.net_profit);
  const s = result.performance.strategy;
  const hold = result.performance.buy_and_hold;
  const nifty = result.performance.nifty_50;
  const st = result.stats;

  const cells: [string, string, string, string][] = [
    ["Return", pct(s.total_return), "Gain or loss over the whole period, before tax.", tone(s.total_return)],
    ["CAGR", pct(s.cagr), "Average growth per year.", tone(s.cagr)],
    ["Max drawdown", pct(s.max_drawdown), "Worst fall from a high point.", "down"],
    ["Sharpe", num(s.sharpe), "Return for the amount of ups and downs. Above 1 is good.", ""],
    ["Sortino", num(s.sortino), "Like Sharpe, but only counts the falls.", ""],
    ["Win rate", pct(st.win_rate), "Share of closed trades that made money.", ""],
    ["Profit factor", num(st.profit_factor), "Rupees won for each rupee lost. Above 1 means profit.", ""],
    ["Trades", String(st.trades), "Closed trades.", ""],
    ["In market", pct(result.time_in_market), "Share of days holding the stock.", ""],
    ["Buy & hold", pct(hold.total_return), "Just buying on day one and holding.", tone(hold.total_return)],
    ["NIFTY 50", nifty ? pct(nifty.total_return) : "n/a", "The index over the same period, without dividends.", tone(nifty?.total_return)],
  ];

  return (
    <div className="kpis">
      <div className="counter">
        <div className="label">NET PROFIT <small>after charges and estimated tax</small></div>
        <div className={`big mono ${tone(net)}`}>{net < 0 ? "−" : "+"}{inr(Math.abs(net)).replace("−", "")}</div>
        <div className="breakdown mono">
          <span>Before costs <b className={tone(m.gross_profit)}>{inr(m.gross_profit)}</b></span>
          <span>Charges <b>−{inr(m.charges).replace("−", "")}</b></span>
          <span>Slippage <b>−{inr(m.slippage).replace("−", "")}</b></span>
          <span>Est. tax <b>−{inr(m.tax).replace("−", "")}</b></span>
        </div>
        {m.dividends > 0 && (
          <div className="muted">Includes {inr(m.dividends)} of dividends received</div>
        )}
        <div className="muted">
          {inr2(m.starting)} becomes {inr2(m.ending_value)}
        </div>
      </div>
      <div className="cells">
        {cells.map(([label, value, hint, t]) => (
          <div key={label} className="cell" title={hint}>
            <small>{label}</small>
            <b className={`mono ${t}`}>{value}</b>
          </div>
        ))}
      </div>
    </div>
  );
}