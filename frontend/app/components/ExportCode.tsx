"use client";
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

export default function ExportCode({ definition, bare = false }: {
  definition: any;
  bare?: boolean;
}) {
  const [language, setLanguage] = useState("python");
  const [open, setOpen] = useState(false);
  const [out, setOut] = useState<any>(null);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const key = JSON.stringify(definition);

  // Regenerates while open, so the code follows the sliders.
  useEffect(() => {
    if (!open || !definition) return;
    let stale = false;
    const timer = setTimeout(() => {
      post("/export", { strategy: definition, language })
        .then((r) => { if (!stale) { setOut(r); setError(""); } })
        .catch((e) => { if (!stale) setError(e.message); });
    }, 300);
    return () => { stale = true; clearTimeout(timer); };
  }, [open, key, language]); // eslint-disable-line react-hooks/exhaustive-deps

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
    <details className={bare ? "" : "panel"} onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>Export code for your own trading engine</summary>
      <p className="note">
        Generated from these exact rules by fixed templates, not by AI. It gives the buy
        and sell signals and the stop-loss. Your engine handles orders, fees and position
        size. Act on the next bar&apos;s open, as the backtest does.
      </p>
      <div className="toolbar">
        <div className="seg">
          {LANGUAGES.map(([id, label]) => (
            <button key={id} className={language === id ? "on" : ""}
              onClick={() => setLanguage(id)}>{label}</button>
          ))}
        </div>
        <button disabled={!out} onClick={copy}>{copied ? "Copied" : "Copy"}</button>
        <button disabled={!out} onClick={download}>Download {out?.filename}</button>
      </div>
      {error && <p className="warn">{error}</p>}
      {out && <pre className="code">{out.code}</pre>}
    </details>
  );
}