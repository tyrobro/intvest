"use client";
import { useEffect, useRef, useState } from "react";
import { inr, num, pct, tone } from "../format";

function useCount(target: number) {
  const [value, setValue] = useState(target);
  const from = useRef(target);
  useEffect(() => {
    const start = performance.now();
    const a = from.current;
    let raf = 0;
    const tick = (now: number) => {
      const k = Math.min(1, (now - start) / 450);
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

const minus = (x: number) => inr(x).replace("−", "");

export default function Kpis({ result, symbols, onSelect }: {
  result: any;
  symbols: string[];
  onSelect: (symbol: string) => void;
}) {
  const m = result.money;
  const net = useCount(m.net_profit);
  const s = result.performance.strategy;
  const hold = result.performance.buy_and_hold;
  const nifty = result.performance.nifty_50;
  const st = result.stats;
  const gap = (s.total_return - hold.total_return) * 100;

  const tiles: [string, string, string, string][] = [
    ["Return", pct(s.total_return), tone(s.total_return), "Gain or loss over the whole period, before tax."],
    ["CAGR", pct(s.cagr), tone(s.cagr), "Average growth per year."],
    ["Max drawdown", pct(s.max_drawdown), "down", "Worst fall from a high point."],
    ["Sharpe", num(s.sharpe), "", "Return for the amount of ups and downs. Above 1 is good."],
  ];
  const stats: [string, string, string][] = [
    ["Win rate", pct(st.win_rate), "Share of closed trades that made money."],
    ["Profit factor", num(st.profit_factor), "Rupees won for each rupee lost. Above 1 means profit."],
    ["Trades", String(st.trades), "Closed trades."],
    ["Sortino", num(s.sortino), "Like Sharpe, but only counts the falls."],
    ["In market", pct(result.time_in_market), "Share of days holding the stock."],
  ];

  return (
    <div className="kpis">
      <div className="card hero">
        <div className="title">
          {symbols.length > 1 ? (
            <div className="seg">
              {symbols.map((s) => (
                <button key={s} className={s === result.symbol ? "on" : ""} onClick={() => onSelect(s)}>{s}</button>
              ))}
            </div>
          ) : (
            <b>{result.symbol}</b>
          )}
        </div>
        <div className="label" style={{ marginTop: 4 }}>Net profit</div>
        <div className={`big ${tone(net)}`}>{net < 0 ? "−" : "+"}{minus(Math.abs(net))}</div>
        <div className="muted small">after charges and estimated tax ·{" "}<span style={{ whiteSpace: "nowrap" }}>{result.start} to {result.end}</span></div>
        <div className="breakdown">
          <span>Before costs <b>{inr(m.gross_profit)}</b></span>
          <span>Charges <b>−{minus(m.charges)}</b></span>
          <span>Slippage <b>−{minus(m.slippage)}</b></span>
          <span>Tax <b>−{minus(m.tax)}</b></span>
          {m.dividends > 0 && <span>Dividends <b className="up">+{minus(m.dividends)}</b></span>}
        </div>
      </div>

      <div className="card metrics">
        <div className="tiles">
          {tiles.map(([label, value, t, hint]) => (
            <div key={label} className="tile" title={hint}>
              <small>{label}</small>
              <b className={t}>{value}</b>
            </div>
          ))}
        </div>
        <div className="statline">
          {stats.map(([label, value, hint]) => (
            <span key={label} className="stat" title={hint}>
              <small>{label}</small><b>{value}</b>
            </span>
          ))}
        </div>
        <div className="versus">
          <span className="chip">Buy &amp; hold <b className={tone(hold.total_return)}>{pct(hold.total_return)}</b></span>
          <span className="chip">NIFTY 50 <b className={tone(nifty?.total_return)}>{nifty ? pct(nifty.total_return) : "n/a"}</b></span>
          <span className="chip">
            vs buy &amp; hold <b className={gap >= 0 ? "up" : "down"}>{gap >= 0 ? "+" : "−"}{Math.abs(gap).toFixed(1)} pts</b>
          </span>
        </div>
      </div>
    </div>
  );
}