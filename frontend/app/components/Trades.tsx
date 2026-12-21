import { inr, inr2, tone } from "../format";

export default function Trades({ trades }: { trades: any[] }) {
  if (!trades.length) {
    return <p className="muted">No trades in this period. Try a longer range or looser rules.</p>;
  }
  return (
    <table>
      <thead>
        <tr>
          <th>Bought</th><th className="r">Price</th><th className="r">Shares</th>
          <th>Sold</th><th className="r">Price</th><th>Why</th>
          <th className="r">Profit</th><th className="r">Return</th><th className="r">Dividends</th>
        </tr>
      </thead>
      <tbody>
        {trades.map((t) => (
          <tr key={t.entry_date}>
            <td>{t.entry_date.slice(0, 10)}</td>
            <td className="r">{inr2(t.entry_price)}</td>
            <td className="r">{t.shares}</td>
            <td>{t.exit_date ? t.exit_date.slice(0, 10) : <span className="pill open">open</span>}</td>
            <td className="r">{t.exit_date ? inr2(t.exit_price) : "-"}</td>
            <td><span className={`pill ${t.reason === "stop-loss" ? "stop" : t.reason === "open" ? "open" : ""}`}>{t.reason}</span></td>
            <td className={`r ${tone(t.pnl)}`}>{inr(t.pnl)}</td>
            <td className={`r ${tone(t.pnl)}`}>{t.return_pct.toFixed(1)}%</td>
            <td className="r">{t.dividends ? inr(t.dividends) : "-"}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}