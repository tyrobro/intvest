"use client";
import { FormEvent, useState } from "react";
import { post } from "./api";
import Results from "./Results";
import Link from "next/link";

export default function Home() {
  const [text, setText] = useState("");
  const [messages, setMessages] = useState<{ role: string; content: string }[]>([]);
  const [reply, setReply] = useState<any>(null);
  const [strategyId, setStrategyId] = useState<number | null>(null);
  const [versionId, setVersionId] = useState<number | null>(null);
  const [report, setReport] = useState<any>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  async function task(label: string, work: () => Promise<void>) {
    setBusy(label);
    setError("");
    try { await work(); } catch (e) { setError((e as Error).message); }
    setBusy("");
  }

  const send = () => task("Reading your idea (this can take a minute)…", async () => {
    const next = [...messages, { role: "user", content: text }];
    const r = await post("/interpret", { messages: next });
    setMessages([...next, { role: "assistant", content: r.reply }]);
    setReply(r);
    setVersionId(null);
    setReport(null);
    setText("");
  });

  const approve = () => task("Saving…", async () => {
    if (strategyId) {
      const v = await post(`/strategies/${strategyId}/versions`, reply.strategy);
      setVersionId(v.id);
    } else {
      const s = await post("/strategies",
        { strategy: reply.strategy, description: messages[0].content });
      setStrategyId(s.id);
      setVersionId(s.versions[0].id);
    }
  });

  function backtest(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const body = {
      symbols: String(f.get("symbols")).split(/[,\s]+/).filter(Boolean),
      start: f.get("start"),
      end: f.get("end") || null,
      capital: Number(f.get("capital")),
      fraction: Number(f.get("fraction")) / 100,
      cost_pct: Number(f.get("cost")),
      slippage_pct: Number(f.get("slippage")),
    };
    task("Running backtest…", async () => {
      setReport(await post(`/versions/${versionId}/backtests`, body));
    });
  }

  const field = (label: string, name: string, type: string, value = "") => (
    <label>{label}
      <input name={name} type={type} defaultValue={value} step="any" required={name !== "end"} />
    </label>
  );

  return (
    <main>
      <h1>intvest</h1>
      <p>Test your trading idea against history. No stock tips, no predictions.</p>
      <p><Link href="/library">Saved strategies and comparison →</Link></p>
      <section>
        {messages.filter((m) => m.role === "user").map((m, i) => (
          <p key={i} className="said">{m.content}</p>
        ))}
        {reply?.questions.map((q: string) => <p key={q}>{q}</p>)}
        {reply?.rules && (
          <>
            <pre>{reply.rules}</pre>
            {reply.assumptions.map((a: string) => <p key={a}>Assumed: {a}</p>)}
            {reply.unstated.map((u: string) => (
              <p key={u} className="warn">You did not type this, please check: {u}</p>
            ))}
            {!versionId && <button onClick={approve} disabled={!!busy}>Approve rules</button>}
          </>
        )}
        <textarea rows={3} value={text} onChange={(e) => setText(e.target.value)}
          placeholder={messages.length ? "Answer, or describe a change" : "Describe when to buy and when to sell"} />
        <button onClick={send} disabled={!!busy || !text.trim()}>Send</button>{" "}
        <button onClick={() => location.reload()}>Start over</button>
      </section>

      {versionId && (
        <form onSubmit={backtest}>
          {field("NSE symbols, separated by commas", "symbols", "text")}
          {field("From", "start", "date", "2019-01-01")}
          {field("To (optional)", "end", "date")}
          {field("Capital (₹)", "capital", "number", "100000")}
          {field("Cash used per trade (%)", "fraction", "number", "100")}
          {field("Cost per side (%)", "cost", "number", "0.15")}
          {field("Slippage per side (%)", "slippage", "number", "0.05")}
          <button disabled={!!busy}>Run backtest</button>
        </form>
      )}

      {busy && <p>{busy}</p>}
      {error && <p className="warn">{error}</p>}
      {report && <Results report={report} />}
    </main>
  );
}