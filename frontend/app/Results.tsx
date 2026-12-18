const pct = (x: number | null) => (x == null ? "n/a" : `${(x * 100).toFixed(1)}%`);
const num = (x: number | null) => (x == null ? "n/a" : x.toFixed(2));

const ROWS: [string, string, string, (x: number | null) => string][] = [
  ["Total return", "total_return", "Gain or loss over the whole period", pct],
  ["CAGR", "cagr", "Average growth per year", pct],
  ["Max drawdown", "max_drawdown", "Worst fall from a high point", pct],
  ["Sharpe", "sharpe", "Return for the amount of ups and downs", num],
  ["Sortino", "sortino", "Like Sharpe, but only counts falls", num],
];

function Chart({ curve }: { curve: any[] }) {
  const all = curve.flatMap((p) => [p.strategy, p.buy_and_hold]);
  const low = Math.min(...all);
  const span = Math.max(...all) - low || 1;
  const points = (key: string) => curve
    .map((p, i) => `${(i / (curve.length - 1)) * 600},${195 - ((p[key] - low) / span) * 190}`)
    .join(" ");
  return (
    <>
      <svg viewBox="0 0 600 200">
        <polyline points={points("buy_and_hold")} stroke="gray" />
        <polyline points={points("strategy")} stroke="#2f81f7" />
      </svg>
      <small>Blue: your strategy. Grey: buy and hold.</small>
    </>
  );
}

export default function Results({ report }: { report: any }) {
  return (
    <>
      {report.errors.map((e: any) => <p key={e.symbol} className="warn">{e.message}</p>)}
      {report.results.map((r: any) => (
        <section key={r.symbol}>
          <h2>{r.symbol}</h2>
          <small>{r.start} to {r.end}</small>
          <Chart curve={r.equity_curve} />
          <div className="scroll">
            <table>
              <thead><tr><th>Measure</th><th>Strategy</th><th>Buy &amp; hold</th><th>NIFTY 50</th></tr></thead>
              <tbody>
                {ROWS.map(([label, key, help, show]) => (
                  <tr key={key}>
                    <td>{label}<br /><small>{help}</small></td>
                    {["strategy", "buy_and_hold", "nifty_50"].map((c) => (
                      <td key={c}>{show(r.performance[c]?.[key] ?? null)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>
            {r.stats.trades} closed trades, {pct(r.stats.win_rate)} profitable.
            Money won for each rupee lost: {num(r.stats.profit_factor)}.
            In the market {pct(r.time_in_market)} of days.
          </p>
          {r.warnings.map((w: string) => <p key={w} className="warn">{w}</p>)}
          <details>
            <summary>Trade history</summary>
            <div className="scroll">
              <table>
                <thead><tr><th>Bought</th><th>Sold</th><th>Reason</th><th>Profit (₹)</th></tr></thead>
                <tbody>
                  {r.trades.map((t: any) => (
                    <tr key={t.entry_date}>
                      <td>{t.entry_date.slice(0, 10)}</td>
                      <td>{t.exit_date?.slice(0, 10) ?? "open"}</td>
                      <td>{t.reason}</td>
                      <td>{t.pnl.toFixed(0)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </section>
      ))}
      <ul>{report.assumptions.map((a: string) => <li key={a}><small>{a}</small></li>)}</ul>
    </>
  );
}