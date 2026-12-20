"use client";
import Link from "next/link";
import { FormEvent, useEffect, useRef, useState } from "react";
import { post } from "./api";
import Chat, { Turn } from "./components/Chat";
import DataQuality from "./components/DataQuality";
import { CostPanel, Costs, DEFAULT_COSTS, StrategyPanel } from "./components/Controls";
import Kpis from "./components/Kpis";
import PriceChart from "./components/PriceChart";
import Trades from "./components/Trades";
import ExportCode from "./components/ExportCode";

export default function Home() {
  const [thread, setThread] = useState<Turn[]>([]);
  const [chatBusy, setChatBusy] = useState(false);
  const [chatError, setChatError] = useState("");

  const [definition, setDefinition] = useState<any>(null);
  const [savedKey, setSavedKey] = useState("");
  const [strategyId, setStrategyId] = useState<number | null>(null);
  const [approvedIndex, setApprovedIndex] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);

  const [costs, setCosts] = useState<Costs>(DEFAULT_COSTS);
  const [committed, setCommitted] = useState<any>(null);
  const [report, setReport] = useState<any>(null);
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState("");
  const [active, setActive] = useState("");
  const seq = useRef(0);

  async function send(text: string) {
    const next: Turn[] = [...thread, { role: "user", content: text }];
    setThread(next);
    setChatBusy(true);
    setChatError("");
    try {
      const view = await post("/interpret", {
        messages: next.map(({ role, content }) => ({ role, content })),
      });
      setThread([...next, { role: "assistant", content: view.reply, view }]);
    } catch (e) {
      setChatError((e as Error).message);
    }
    setChatBusy(false);
  }

  // Approving saves the rules, and only approved rules reach the workbench.
  async function approve(index: number) {
    const strategy = thread[index].view.strategy;
    setSaving(true);
    setChatError("");
    try {
      if (strategyId) {
        await post(`/strategies/${strategyId}/versions`, strategy);
      } else {
        const saved = await post("/strategies",
          { strategy, description: thread[0].content });
        setStrategyId(saved.id);
      }
      setDefinition(strategy);
      setSavedKey(JSON.stringify(strategy));
      setApprovedIndex(index);
    } catch (e) {
      setChatError((e as Error).message);
    }
    setSaving(false);
  }

  async function saveVersion() {
    setSaving(true);
    setRunError("");
    try {
      await post(`/strategies/${strategyId}/versions`, definition);
      setSavedKey(JSON.stringify(definition));
    } catch (e) {
      setRunError((e as Error).message);
    }
    setSaving(false);
  }

  function run(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setCommitted({
      symbols: String(f.get("symbols")).split(/[,\s]+/).filter(Boolean),
      start: f.get("start"),
      end: f.get("end") || null,
      capital: Number(f.get("capital")),
    });
  }

  // After the first run, moving any slider re-runs the backtest.
  useEffect(() => {
    if (!committed || !definition) return;
    const id = ++seq.current;
    const timer = setTimeout(async () => {
      setRunning(true);
      setRunError("");
      try {
        const { fraction, ...rest } = costs;
        const r = await post("/backtests", {
          strategy: definition, ...committed, ...rest, fraction: fraction / 100,
        });
        if (id === seq.current) setReport(r);
      } catch (e) {
        if (id === seq.current) setRunError((e as Error).message);
      }
      if (id === seq.current) setRunning(false);
    }, 450);
    return () => clearTimeout(timer);
  }, [definition, costs, committed]);

  const result = report?.results.find((r: any) => r.symbol === active) ?? report?.results[0];

  return (
    <div className="app">
      <header className="bar">
        <b>intvest</b>
        <span className="muted">From trading ideas to quantitative evidence</span>
        <Link href="/library">Saved strategies</Link>
      </header>
      <div className="workspace">
        <aside className="left">
          <Chat thread={thread} busy={chatBusy} error={chatError}
            approvedIndex={approvedIndex} saving={saving}
            onSend={send} onApprove={approve} />
        </aside>

        <section className="right">
          <form className="runbar" onSubmit={run}>
            <label>NSE symbols<input name="symbols" placeholder="RELIANCE, TCS" required /></label>
            <label>From<input name="start" type="date" defaultValue="2019-01-01" required /></label>
            <label>To<input name="end" type="date" /></label>
            <label>Capital (₹)<input name="capital" type="number" defaultValue={100000} min={1000} required /></label>
            <button disabled={!definition}>{committed ? "Run again" : "Run backtest"}</button>
          </form>

          {!definition && (
            <div className="empty">
              <h2>Describe an idea, approve the rules, then test it.</h2>
              <p>Results appear here, with a chart you can zoom, buy and sell markers,
                and sliders for every number in your strategy and every charge and tax.</p>
            </div>
          )}
          {running && <div className="running">Running…</div>}
          {runError && <p className="warn">{runError}</p>}
          {report?.errors.map((e: any) => <p key={e.symbol} className="warn">{e.message}</p>)}

          {report && report.results.length > 1 && (
            <div className="seg tabs">
              {report.results.map((r: any) => (
                <button key={r.symbol} className={r.symbol === result?.symbol ? "on" : ""}
                  onClick={() => setActive(r.symbol)}>{r.symbol}</button>
              ))}
            </div>
          )}

          {result && <Kpis result={result} />}
          {result && <PriceChart result={result} />}
          {result && <DataQuality result={result} />}

          {definition && (
            <div className="grid2">
              <StrategyPanel definition={definition} onChange={setDefinition}
                dirty={JSON.stringify(definition) !== savedKey}
                onSave={saveVersion} saving={saving} />
              <CostPanel costs={costs} onChange={setCosts} />
            </div>
          )}
          
          {definition && <ExportCode definition={definition} />}
          {result && <Trades trades={result.trades} />}
          {result?.warnings.map((w: string) => <p key={w} className="warn">{w}</p>)}
          {report && (
            <ul className="assume">
              {report.assumptions.map((a: string) => <li key={a}>{a}</li>)}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}