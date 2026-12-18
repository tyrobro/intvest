"use client";
import { FormEvent, useState } from "react";
import { post } from "./api";

const pct = (x: number | null | undefined) =>
  x == null ? "n/a" : `${(x * 100).toFixed(1)}%`;

const returnOf = (r: any, who = "strategy") =>
  pct(r?.performance[who]?.total_return);
const fallOf = (r: any, who = "strategy") =>
  pct(r?.performance[who]?.max_drawdown);

export default function Compare({ versions }: { versions: any[] }) {
  const [rows, setRows] = useState<any[]>([]);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");

  async function run(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const symbols = String(f.get("symbols")).split(/[,\s]+/).filter(Boolean);
    const periods = {
      tuning: { start: String(f.get("t1")), end: String(f.get("t2")) },
      test: { start: String(f.get("u1")), end: String(f.get("u2")) || null },
    };
    if (periods.tuning.end >= periods.test.start) {
      setError("The test period must start after the tuning period ends.");
      return;
    }
    setError("");
    setRows([]);

    const found: Record<string, any> = {};
    try {
      for (const v of versions) {
        for (const [name, p] of Object.entries(periods)) {
          setStatus(`Running version ${v.number}, ${name} period…`);
          const report = await post(`/versions/${v.id}/backtests`,
            { symbols, start: p.start, end: p.end });
          for (const r of report.results) {
            const key = `${v.number}|${r.symbol}`;
            found[key] = { ...found[key], version: v.number, symbol: r.symbol, [name]: r };
          }
        }
      }
      setRows(Object.values(found));
    } catch (err) {
      setError((err as Error).message);
    }
    setStatus("");
  }

  const symbols = [...new Set(rows.map((r) => r.symbol))];

  return (
    <section>
      <h2>Compare versions on unseen data</h2>
      <p>
        <small>
          Judge versions by the <b>test period</b>, which was not used to choose
          the numbers. The more versions you try on the same history, the more
          likely the best one is luck. A big gap between tuning and test is a warning.
        </small>
      </p>
      <form onSubmit={run}>
        <label>NSE symbols, separated by commas
          <input name="symbols" required />
        </label>
        <label>Tuning period from <input name="t1" type="date" defaultValue="2019-01-01" required /></label>
        <label>Tuning period to <input name="t2" type="date" defaultValue="2022-12-31" required /></label>
        <label>Test period from <input name="u1" type="date" defaultValue="2023-01-01" required /></label>
        <label>Test period to (optional) <input name="u2" type="date" /></label>
        <button disabled={!!status}>Run all {versions.length} versions</button>
      </form>
      {status && <p>{status}</p>}
      {error && <p className="warn">{error}</p>}
      {symbols.map((s) => {
        const mine = rows.filter((r) => r.symbol === s).sort((a, b) => a.version - b.version);
        return (
          <div className="scroll" key={s}>
            <table>
              <thead>
                <tr><th>{s}</th><th>Tuning return</th><th>Tuning worst fall</th>
                  <th>Test return</th><th>Test worst fall</th><th>Test trades</th></tr>
              </thead>
              <tbody>
                {mine.map((r) => (
                  <tr key={r.version}>
                    <td>Version {r.version}</td>
                    <td>{returnOf(r.tuning)}</td><td>{fallOf(r.tuning)}</td>
                    <td>{returnOf(r.test)}</td><td>{fallOf(r.test)}</td>
                    <td>{r.test?.stats.trades ?? "n/a"}</td>
                  </tr>
                ))}
                <tr>
                  <td>Buy &amp; hold</td>
                  <td>{returnOf(mine[0].tuning, "buy_and_hold")}</td>
                  <td>{fallOf(mine[0].tuning, "buy_and_hold")}</td>
                  <td>{returnOf(mine[0].test, "buy_and_hold")}</td>
                  <td>{fallOf(mine[0].test, "buy_and_hold")}</td>
                  <td></td>
                </tr>
              </tbody>
            </table>
          </div>
        );
      })}
    </section>
  );
}