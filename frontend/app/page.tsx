"use client";
import { MessageSquare, Play, Receipt, SlidersHorizontal, LineChart } from "lucide-react";
import { FormEvent, useEffect, useRef, useState } from "react";
import { post } from "./api";
import Chat, { Turn } from "./components/Chat";
import { CostPanel, Costs, DEFAULT_COSTS, StrategyPanel } from "./components/Controls";
import Kpis from "./components/Kpis";
import PriceChart from "./components/PriceChart";
import TopBar from "./components/TopBar";
import Tray from "./components/Tray";

type Side = "chat" | "strategy" | "costs";

export default function Home() {
  const [side, setSide] = useState<Side>("chat");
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
  const dirty = !!definition && JSON.stringify(definition) !== savedKey;

  return (
    <div className="shell">
      <TopBar busy={running || chatBusy} />
      <div className="workspace">
        <aside className="sidebar">
          <div className="sidebar-tabs">
            <div className="seg full">
              <button className={side === "chat" ? "on" : ""} onClick={() => setSide("chat")}>
                <MessageSquare size={14} /> Chat
              </button>
              <button className={side === "strategy" ? "on" : ""} onClick={() => setSide("strategy")}>
                <SlidersHorizontal size={14} /> Strategy {dirty && <span className="dot amber" />}
              </button>
              <button className={side === "costs" ? "on" : ""} onClick={() => setSide("costs")}>
                <Receipt size={14} /> Costs &amp; tax
              </button>
            </div>
          </div>
          <div className="sidebar-body">
            {side === "chat" && (
              <Chat thread={thread} busy={chatBusy} error={chatError}
                approvedIndex={approvedIndex} saving={saving}
                onSend={send} onApprove={approve} onTune={() => setSide("strategy")} />
            )}
            {side === "strategy" && (
              <StrategyPanel definition={definition} onChange={setDefinition}
                dirty={dirty} onSave={saveVersion} saving={saving} />
            )}
            {side === "costs" && <CostPanel costs={costs} onChange={setCosts} />}
          </div>
        </aside>

        <section className="main">
          <form className="runbar" onSubmit={run}>
            <label className="field"><span>NSE symbols</span>
              <input name="symbols" placeholder="RELIANCE, TCS" required /></label>
            <label className="field"><span>From</span>
              <input name="start" type="date" defaultValue="2019-01-01" required /></label>
            <label className="field"><span>To</span>
              <input name="end" type="date" /></label>
            <label className="field"><span>Capital (₹)</span>
              <input name="capital" type="number" defaultValue={100000} min={1000} required /></label>
            <button className="btn" disabled={!definition}>
              <Play size={14} fill="currentColor" /> {committed ? "Run again" : "Run backtest"}
            </button>
          </form>

          {runError && <p className="warn">{runError}</p>}
          {report?.errors.map((e: any) => <p key={e.symbol} className="warn">{e.message}</p>)}

          {!result && (
            <div className="card empty">
              <LineChart size={34} color="#6c8cff" style={{ margin: "0 auto" }} />
              <h2>{definition ? "Ready when you are" : "Test an idea against real history"}</h2>
              <p>
                {definition
                  ? "Enter one or more NSE symbols above and press Run backtest."
                  : "Results appear here, with a chart you can zoom, buy and sell markers, and sliders for every number in your strategy and every charge and tax."}
              </p>
              <div className="steps">
                <span className="step"><b>1</b> Describe your idea</span>
                <span className="step"><b>2</b> Approve the rules</span>
                <span className="step"><b>3</b> Run and tune</span>
              </div>
            </div>
          )}

          {result && (
            <Kpis result={result} symbols={report.results.map((r: any) => r.symbol)} onSelect={setActive} />
          )}
          {result && <PriceChart result={result} />}
          {result && <Tray result={result} definition={definition} assumptions={report.assumptions} />}
        </section>
      </div>
    </div>
  );
}