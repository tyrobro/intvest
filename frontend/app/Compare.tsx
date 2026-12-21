"use client";
import { Play } from "lucide-react";
import { FormEvent, useState } from "react";
import { post } from "./api";

const pct = (x: number | null | undefined) =>
  x == null ? "n/a" : `${(x * 100).toFixed(1)}%`;
const tone = (x: number | null | undefined) => (x == null || x === 0 ? "" : x > 0 ? "up" : "down");

const returnOf = (r: any, who = "strategy") => r?.performance[who]?.total_return;
const fallOf = (r: any, who = "strategy") => r?.performance[who]?.max_drawdown;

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
  const cell = (value: number | null | undefined) => (
    <td className={tone(value)}>{pct(value)}</td>
  );

  return (
    <div className="card pad">
      <h3>Compare versions on unseen data</h3>
      <p className="muted" style={{ margin: "4px 0 14px" }}>
        Judge versions by the <b>test period</b>, which was not used to choose the numbers.
        The more versions you try on the same history, the more likely the best one is luck.
        A big gap between tuning and test is a warning.
      </p>
      <form onSubmit={run} className="cmp-grid">
        <label className="field"><span>NSE symbols</span><input name="symbols" placeholder="RELIANCE, TCS" required /></label>
        <label className="field"><span>Tuning from</span><input name="t1" type="date" defaultValue="2019-01-01" required /></label>
        <label className="field"><span>Tuning to</span><input name="t2" type="date" defaultValue="2022-12-31" required /></label>
        <label className="field"><span>Test from</span><input name="u1" type="date" defaultValue="2023-01-01" required /></label>
        <label className="field"><span>Test to (optional)</span><input name="u2" type="date" /></label>
        <div style={{ alignSelf: "end" }}>
          <button className="btn" disabled={!!status}>
            <Play size={14} fill="currentColor" /> Run all {versions.length} versions
          </button>
        </div>
      </form>
      {status && <p className="muted">{status}</p>}
      {error && <p className="warn">{error}</p>}
      {symbols.map((s) => {
        const mine = rows.filter((r) => r.symbol === s).sort((a, b) => a.version - b.version);
        return (
          <div className="scroll" style={{ overflowX: "auto", marginTop: 10 }} key={s}>
            <table className="cmp-table">
              <thead>
                <tr><th>{s}</th><th>Tuning return</th><th>Tuning worst fall</th>
                  <th>Test return</th><th>Test worst fall</th><th>Test trades</th></tr>
              </thead>
              <tbody>
                {mine.map((r) => (
                  <tr key={r.version}>
                    <td>Version {r.version}</td>
                    {cell(returnOf(r.tuning))}{cell(fallOf(r.tuning))}
                    {cell(returnOf(r.test))}{cell(fallOf(r.test))}
                    <td>{r.test?.stats.trades ?? "n/a"}</td>
                  </tr>
                ))}
                <tr>
                  <td className="muted">Buy &amp; hold</td>
                  {cell(returnOf(mine[0].tuning, "buy_and_hold"))}{cell(fallOf(mine[0].tuning, "buy_and_hold"))}
                  {cell(returnOf(mine[0].test, "buy_and_hold"))}{cell(fallOf(mine[0].test, "buy_and_hold"))}
                  <td></td>
                </tr>
              </tbody>
            </table>
          </div>
        );
      })}
    </div>
  );
}