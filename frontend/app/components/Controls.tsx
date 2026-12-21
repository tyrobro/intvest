"use client";
import { ChevronDown, RotateCcw, Save } from "lucide-react";
import { useState } from "react";
import ParamSliders from "./ParamSliders";
import Slider from "./Slider";

export const DEFAULT_COSTS = {
  brokerage_pct: 0,
  stt_pct: 0.1,
  other_charges_pct: 0.011,
  dp_charge: 15.34,
  slippage_pct: 0.05,
  fraction: 100,
  stcg_pct: 20,
  ltcg_pct: 12.5,
  ltcg_exemption: 125000,
  cess_pct: 4,
  dividend_tax_pct: 30,
};
export type Costs = typeof DEFAULT_COSTS;

type Item = [keyof Costs, string, number, number, number, string, string];

const GROUPS: { title: string; items: Item[] }[] = [
  {
    title: "Trading costs, each side",
    items: [
      ["brokerage_pct", "Brokerage", 0, 2, 0.01, "%", "Charged by your broker. Many discount brokers charge nothing on delivery trades."],
      ["stt_pct", "Securities transaction tax", 0, 0.5, 0.005, "%", "Government tax on delivery trades: 0.1% on both buying and selling."],
      ["other_charges_pct", "Exchange, SEBI, stamp duty, GST", 0, 0.2, 0.001, "%", "Small statutory charges. Stamp duty is only on buying, so this is an average."],
      ["dp_charge", "Depository charge per sale", 0, 50, 0.01, "₹", "A flat fee each time you sell shares held in your demat account."],
      ["slippage_pct", "Slippage", 0, 1, 0.01, "%", "How much worse than the open price your order is filled."],
    ],
  },
  {
    title: "Position size",
    items: [
      ["fraction", "Cash used per trade", 10, 100, 5, "%", "The share of your available cash put into each buy."],
    ],
  },
  {
    title: "Tax on profits",
    items: [
      ["stcg_pct", "Short-term rate (up to 12 months)", 0, 40, 0.5, "%", "Tax on gains from shares sold within a year of buying."],
      ["ltcg_pct", "Long-term rate (over 12 months)", 0, 40, 0.5, "%", "Tax on gains from shares held longer than a year."],
      ["ltcg_exemption", "Long-term gains tax-free each year", 0, 500000, 5000, "₹", "The first part of long-term gains in a financial year that is not taxed."],
      ["dividend_tax_pct", "Dividend tax (your slab rate)", 0, 40, 0.5, "%", "Dividends are taxed as ordinary income at your income-tax slab rate."],
      ["cess_pct", "Cess on tax", 0, 10, 0.5, "%", "Added on top of the tax."],
    ],
  },
];

export function CostPanel({ costs, onChange }: {
  costs: Costs;
  onChange: (costs: Costs) => void;
}) {
  const [closed, setClosed] = useState<Record<string, boolean>>({});
  return (
    <>
      <div className="panel-head">
        <h3>Charges &amp; taxes</h3>
        <button className="btn ghost small" onClick={() => onChange(DEFAULT_COSTS)}>
          <RotateCcw size={13} /> Reset
        </button>
      </div>
      <div className="scroll-y">
        {GROUPS.map((g) => (
          <div key={g.title} className={`accordion ${closed[g.title] ? "closed" : ""}`}>
            <button onClick={() => setClosed({ ...closed, [g.title]: !closed[g.title] })}>
              {g.title} <ChevronDown size={16} />
            </button>
            {!closed[g.title] && (
              <div className="inner">
                {g.items.map(([key, label, min, max, step, unit, hint]) => (
                  <Slider key={key} label={label} hint={hint} unit={unit}
                    min={min} max={Math.max(max, costs[key])} step={step} value={costs[key]}
                    onChange={(v) => onChange({ ...costs, [key]: v })} />
                ))}
              </div>
            )}
          </div>
        ))}
        <p className="fine">
          Tax is an estimate for listed equity in FY 2026-27. It ignores surcharge and loss
          carry-forward. Check with a tax professional.
        </p>
      </div>
    </>
  );
}

export function StrategyPanel({ definition, onChange, dirty, onSave, saving }: {
  definition: any;
  onChange: (definition: any) => void;
  dirty: boolean;
  onSave: () => void;
  saving: boolean;
}) {
  if (!definition) {
    return <div className="hint-box">Approve the rules in the chat, then tune their numbers here.</div>;
  }
  return (
    <>
      <div className="panel-head">
        <div>
          <h3>{definition.name}</h3>
          <small className="muted">
            <span className={`dot ${dirty ? "amber" : ""}`} /> {dirty ? "Unsaved changes" : "Saved to your library"}
          </small>
        </div>
        <button className="btn small" disabled={!dirty || saving} onClick={onSave}>
          <Save size={13} /> {saving ? "Saving…" : "Save version"}
        </button>
      </div>
      <div className="scroll-y">
        <ParamSliders definition={definition} onChange={onChange} />
        <p className="fine">Moving a slider re-runs the backtest, so you can watch the result change.</p>
      </div>
    </>
  );
}