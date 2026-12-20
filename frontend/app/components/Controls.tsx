"use client";
import { collect, describe, Field, setPath } from "../params";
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
  return (
    <div className="panel">
      <div className="panel-title">
        <span>Charges &amp; taxes</span>
        <button className="ghost" onClick={() => onChange(DEFAULT_COSTS)}>Reset</button>
      </div>
      {GROUPS.map((g) => (
        <div key={g.title}>
          <div className="group">{g.title}</div>
          {g.items.map(([key, label, min, max, step, unit, hint]) => (
            <Slider key={key} label={label} hint={hint} unit={unit}
              min={min} max={Math.max(max, costs[key])} step={step} value={costs[key]}
              onChange={(v) => onChange({ ...costs, [key]: v })} />
          ))}
        </div>
      ))}
      <p className="note">
        Tax is an estimate for listed equity in FY 2026-27. It ignores surcharge and
        loss carry-forward. Check with a tax professional.
      </p>
    </div>
  );
}

export function StrategyPanel({ definition, onChange, dirty, onSave, saving }: {
  definition: any;
  onChange: (definition: any) => void;
  dirty: boolean;
  onSave: () => void;
  saving: boolean;
}) {
  const fields: Field[] = [];
  if (definition) collect(definition, [], fields);

  return (
    <div className="panel">
      <div className="panel-title">
        <span>Strategy numbers</span>
        <button disabled={!dirty || saving} onClick={onSave}>
          {saving ? "Saving…" : dirty ? "Save as new version" : "Saved"}
        </button>
      </div>
      {!definition && <p className="note">Approve rules in the chat to tune their numbers here.</p>}
      {definition && <pre className="rules">{definition.name}</pre>}
      {fields.map((f) => (
        <Slider key={f.path.join(".")} label={describe(f.path, f.label)}
          min={f.min} max={f.max} step={f.step} value={f.value}
          unit={f.label.includes("(%)") ? "%" : ""}
          onChange={(v) => onChange(setPath(definition, f.path,
            Number.isInteger(f.step) ? Math.round(v) : v))} />
      ))}
    </div>
  );
}