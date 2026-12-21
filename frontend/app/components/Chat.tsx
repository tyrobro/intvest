"use client";
import { AlertTriangle, ArrowUp, Check, Info, SlidersHorizontal, Sparkles } from "lucide-react";
import { useEffect, useRef, useState } from "react";

export type Turn = { role: "user" | "assistant"; content: string; view?: any };

const EXAMPLES = [
  "Buy when the 20-day SMA crosses above the 50-day SMA and RSI is above 50. Sell when it crosses back below or on a 5% loss.",
  "Buy when RSI(14) crosses above 30. Sell when RSI(14) is above 70.",
  "Buy when the MACD line crosses above its signal line. Sell when it crosses below. Stop-loss 4%.",
];

export default function Chat({ thread, busy, error, approvedIndex, saving, onSend, onApprove, onTune }: {
  thread: Turn[];
  busy: boolean;
  error: string;
  approvedIndex: number | null;
  saving: boolean;
  onSend: (text: string) => void;
  onApprove: (index: number) => void;
  onTune: () => void;
}) {
  const [text, setText] = useState("");
  const end = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);

  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [thread, busy]);
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 140)}px`;
  }, [text]);

  function submit() {
    if (!text.trim() || busy) return;
    onSend(text.trim());
    setText("");
  }

  return (
    <div className="chat">
      <div className="thread">
        {!thread.length && (
          <div className="hello">
            <h3>What&apos;s your trading idea?</h3>
            <p>Describe when to buy and when to sell. I turn it into exact rules for you to
              approve, then you can test it on real history. I never pick stocks or predict prices.</p>
            {EXAMPLES.map((e) => (
              <button key={e} className="example" onClick={() => setText(e)}>
                <Sparkles size={15} /> <span>{e}</span>
              </button>
            ))}
          </div>
        )}

        {thread.map((t, i) => t.role === "user" ? (
          <div key={i} className="msg-user">{t.content}</div>
        ) : (
          <div key={i} className="msg-ai">
            <span className="avatar"><Sparkles size={14} /></span>
            <div className="ai-card">
              {t.view.status !== "ready" && (
                <>
                  <div className="label">{t.view.status === "unsupported" ? "Not supported yet" : "One more detail"}</div>
                  {t.view.questions.map((q: string) => <p key={q}>{q}</p>)}
                </>
              )}
              {t.view.status === "ready" && (
                <>
                  <div className="label">Interpreted rules</div>
                  <pre className="rules">{t.view.rules}</pre>
                  {t.view.assumptions.map((a: string) => (
                    <div key={a} className="callout"><Info size={14} /> Assumed: {a}</div>
                  ))}
                  {t.view.unstated.map((u: string) => (
                    <div key={u} className="callout warn">
                      <AlertTriangle size={14} /> You did not type this, please check: {u}
                    </div>
                  ))}
                  {approvedIndex === i ? (
                    <>
                      <div className="approved"><Check size={16} /> Approved and saved</div>
                      <button className="btn secondary small" style={{ marginTop: 10 }} onClick={onTune}>
                        <SlidersHorizontal size={13} /> Tune the numbers
                      </button>
                    </>
                  ) : i === thread.length - 1 && (
                    <button className="btn" style={{ marginTop: 6 }} disabled={saving} onClick={() => onApprove(i)}>
                      <Check size={15} /> {saving ? "Saving…" : "Approve these rules"}
                    </button>
                  )}
                </>
              )}
            </div>
          </div>
        ))}

        {busy && (
          <div className="msg-ai">
            <span className="avatar"><Sparkles size={14} /></span>
            <div className="ai-card"><span className="typing"><i /><i /><i /></span></div>
          </div>
        )}
        {error && <div className="callout warn"><AlertTriangle size={14} /> {error}</div>}
        <div ref={end} />
      </div>

      <div className="composer">
        <div className="composer-box">
          <textarea ref={box} rows={1} value={text}
            placeholder={thread.length ? "Answer, or describe a change" : "Describe your strategy"}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }} />
          <button className="btn icon" aria-label="Send" disabled={busy || !text.trim()} onClick={submit}>
            <ArrowUp size={17} />
          </button>
        </div>
      </div>
    </div>
  );
}