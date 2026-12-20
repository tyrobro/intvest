import { inr, inr2, tone } from "../format";

export default function Trades({ trades }: { trades: any[] }) {
  return (
    <details className="panel" open>
      <summary>Trade history ({trades.length})</summary>
      <div className="scroll tall">
        <table className="mono">
          <thead>
            <tr><th>Bought</th><th>Price</th><th>Shares</th><th>Sold</th><th>Price</th><th>Why</th><th>Profit</th><th>%</th><th>Dividends</th></tr>
          </thead>
          <tbody>
            {trades.map((t) => (
              <tr key={t.entry_date}>
                <td>{t.entry_date.slice(0, 10)}</td>
                <td>{inr2(t.entry_price)}</td>
                <td>{t.shares}</td>
                <td>{t.exit_date ? t.exit_date.slice(0, 10) : "open"}</td>
                <td>{t.exit_date ? inr2(t.exit_price) : "-"}</td>
                <td>{t.reason}</td>
                <td className={tone(t.pnl)}>{inr(t.pnl)}</td>
                <td className={tone(t.pnl)}>{t.return_pct.toFixed(1)}%</td>
                <td>{t.dividends ? inr(t.dividends) : "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}