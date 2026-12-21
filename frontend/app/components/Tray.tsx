"use client";
import { ChevronDown, Code2, FileText, ShieldCheck, Table2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import DataQuality from "./DataQuality";
import ExportCode from "./ExportCode";
import Trades from "./Trades";

type Tab = "trades" | "data" | "assumptions" | "export";

export default function Tray({ result, definition, assumptions }: {
  result: any;
  definition: any;
  assumptions: string[];
}) {
  const [tab, setTab] = useState<Tab | null>(null);
  const root = useRef<HTMLDivElement>(null);
  // On a short screen the tray opens below the fold, so bring it into view.
  useEffect(() => {
    if (tab) root.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [tab]);
  const warnings = result.data_quality.issues.filter((i: any) => i.severity === "warning").length
    + (result.warnings?.length ?? 0);
  const pick = (t: Tab) => setTab(tab === t ? null : t);

  return (
    <div ref={root} className={`card tray ${tab ? "open" : ""}`}>
      <div className="tray-tabs">
        <button className={tab === "trades" ? "on" : ""} onClick={() => pick("trades")}>
          <Table2 size={15} /> Trades <span className="chip">{result.trades.length}</span>
        </button>
        <button className={tab === "data" ? "on" : ""} onClick={() => pick("data")}>
          <ShieldCheck size={15} /> Data check {warnings > 0 && <span className="badge">{warnings}</span>}
        </button>
        <button className={tab === "assumptions" ? "on" : ""} onClick={() => pick("assumptions")}>
          <FileText size={15} /> Assumptions
        </button>
        <button className={tab === "export" ? "on" : ""} onClick={() => pick("export")}>
          <Code2 size={15} /> Export code
        </button>
        <span className="spacer" />
        {tab && (
          <button aria-label="Collapse" onClick={() => setTab(null)}><ChevronDown size={16} /></button>
        )}
      </div>
      {tab && (
        <div className="tray-body">
          {tab === "trades" && <Trades trades={result.trades} />}
          {tab === "data" && <DataQuality result={result} />}
          {tab === "assumptions" && (
            <ul className="fine" style={{ paddingLeft: 18, margin: 0 }}>
              {assumptions.map((a) => <li key={a}>{a}</li>)}
            </ul>
          )}
          {tab === "export" && definition && <ExportCode definition={definition} />}
        </div>
      )}
    </div>
  );
}