"use client";
import { useEffect, useRef, useState } from "react";

export type Turn = { role: "user" | "assistant"; content: string; view?: any };

const EXAMPLES = [
  "Buy when the 20-day SMA crosses above the 50-day SMA and RSI is above 50. Sell when it crosses back below or on a 5% loss.",
  "Buy when RSI(14) crosses above 30. Sell when RSI(14) is above 70.",
  "Buy when the MACD line crosses above its signal line. Sell when it crosses below. Stop-loss 4%.",
];

export default function Chat({ thread, busy, error, approvedIndex, saving, onSend, onApprove }: {
  thread: Turn[];
  busy: boolean;
  error: string;
  approvedIndex: number | null;
  saving: boolean;
  onSend: (text: string) => void;
  onApprove: (index: number) => void;
}) {
  const [text, setText] = useState("");
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [thread, busy]);

  function submit() {
    if (!text.trim() || busy) return;
    onSend(text.trim());
    setText("");
  }

  return (
    <div className="chat">
      <div className="thread">
        {!thread.length && (
          <div className="hint">
            <p>Describe when to buy and when to sell. I turn it into exact rules for you to
              approve. I never pick stocks or predict prices.</p>
            {EXAMPLES.map((e) => (
              <button key={e} className="example" onClick={() => setText(e)}>{e}</button>
            ))}
          </div>
        )}
        {thread.map((t, i) => t.role === "user" ? (
          <div key={i} className="bubble user">{t.content}</div>
        ) : (
          <div key={i} className="bubble ai">
            {t.view.status !== "ready" && (
              <>
                <div className="tag">{t.view.status === "unsupported" ? "Not supported" : "Need to know"}</div>
                {t.view.questions.map((q: string) => <p key={q}>{q}</p>)}
              </>
            )}
            {t.view.status === "ready" && (
              <>
                <div className="tag">Interpreted rules</div>
                <pre className="rules">{t.view.rules}</pre>
                {t.view.assumptions.map((a: string) => <p key={a} className="muted">Assumed: {a}</p>)}
                {t.view.unstated.map((u: string) => (
                  <p key={u} className="warn">You did not type this, please check: {u}</p>
                ))}
                {approvedIndex === i
                  ? <div className="ok">Approved and saved to your library</div>
                  : i === thread.length - 1 && (
                    <button disabled={saving} onClick={() => onApprove(i)}>
                      {saving ? "Saving…" : "Approve these rules"}
                    </button>
                  )}
              </>
            )}
          </div>
        ))}
        {busy && <div className="bubble ai muted">Reading your idea. This can take a minute…</div>}
        {error && <div className="bubble ai warn">{error}</div>}
        <div ref={end} />
      </div>
      <div className="composer">
        <textarea rows={3} value={text} placeholder={thread.length ? "Answer, or describe a change" : "Describe your strategy"}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }} />
        <button disabled={busy || !text.trim()} onClick={submit}>Send</button>
      </div>
    </div>
  );
}