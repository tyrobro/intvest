"use client";
import { Check, Copy, Download } from "lucide-react";
import { useEffect, useState } from "react";
import { post } from "../api";

const LANGUAGES = [
  ["python", "Python"],
  ["rust", "Rust"],
  ["javascript", "JavaScript"],
  ["cpp", "C++"],
  ["go", "Go"],
  ["java", "Java"],
];

export default function ExportCode({ definition, active = true }: {
  definition: any;
  active?: boolean;
}) {
  const [language, setLanguage] = useState("python");
  const [out, setOut] = useState<any>(null);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const key = JSON.stringify(definition);

  // Regenerates while visible, so the code follows the sliders.
  useEffect(() => {
    if (!active || !definition) return;
    let stale = false;
    const timer = setTimeout(() => {
      post("/export", { strategy: definition, language })
        .then((r) => { if (!stale) { setOut(r); setError(""); } })
        .catch((e) => { if (!stale) setError(e.message); });
    }, 300);
    return () => { stale = true; clearTimeout(timer); };
  }, [active, key, language]); // eslint-disable-line react-hooks/exhaustive-deps

  async function copy() {
    await navigator.clipboard.writeText(out.code);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }

  function download() {
    const url = URL.createObjectURL(new Blob([out.code], { type: "text/plain" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = out.filename;
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div>
      <div className="codebar">
        <div className="seg">
          {LANGUAGES.map(([id, label]) => (
            <button key={id} className={language === id ? "on" : ""}
              onClick={() => setLanguage(id)}>{label}</button>
          ))}
        </div>
        <button className="btn secondary small" disabled={!out} onClick={copy}>
          {copied ? <Check size={13} /> : <Copy size={13} />} {copied ? "Copied" : "Copy"}
        </button>
        <button className="btn secondary small" disabled={!out} onClick={download}>
          <Download size={13} /> {out?.filename ?? "Download"}
        </button>
      </div>
      <p className="muted small" style={{ marginBottom: 10 }}>
        Generated from these exact rules by fixed templates, not by AI. It gives the buy and sell
        signals and the stop-loss. Your engine handles orders, fees and position size. Act on the
        next bar&apos;s open, as the backtest does.
      </p>
      {error && <p className="warn">{error}</p>}
      {out && <pre className="code">{out.code}</pre>}
    </div>
  );
}