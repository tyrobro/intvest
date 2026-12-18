"use client";
import { useState } from "react";

type Path = (string | number)[];
type Field = { path: Path; label: string; value: number };

const LABELS: Record<string, string> = {
  period: "period",
  fast: "MACD fast",
  slow: "MACD slow",
  signal: "MACD signal",
  value: "Comparison level",
  stop_loss_pct: "Stop-loss (%)",
};

function collect(node: any, path: Path, out: Field[]) {
  if (Array.isArray(node)) {
    node.forEach((item, i) => collect(item, [...path, i], out));
  } else if (node && typeof node === "object") {
    for (const [key, value] of Object.entries(node)) {
      if (typeof value === "number" && key in LABELS) {
        const label = key === "period"
          ? `${String(node.type).toUpperCase()} period`
          : LABELS[key];
        out.push({ path: [...path, key], label, value });
      } else {
        collect(value, [...path, key], out);
      }
    }
  }
}

function describe(path: Path, label: string) {
  const parts: string[] = [];
  if (path[0] === "entry") parts.push("Buy rule");
  else if (path[0] === "exit") parts.push("Sell rule");
  path.forEach((p, i) => {
    if (path[i - 1] === "conditions") parts.push(`condition ${Number(p) + 1}`);
    else if (p === "left" || p === "right") parts.push(p);
  });
  parts.push(label);
  return parts.join(" › ");
}

export default function ParamEditor({ definition, onSave, busy }: {
  definition: any;
  onSave: (definition: any) => void;
  busy: boolean;
}) {
  const [draft, setDraft] = useState<any>(() => structuredClone(definition));
  const fields: Field[] = [];
  collect(draft, [], fields);
  const changed = JSON.stringify(draft) !== JSON.stringify(definition);

  function set(path: Path, value: number) {
    const next = structuredClone(draft);
    let node = next;
    path.slice(0, -1).forEach((p) => (node = node[p]));
    node[path[path.length - 1]] = value;
    setDraft(next);
  }

  return (
    <div>
      {fields.map((f) => (
        <label key={f.path.join(".")}>
          {describe(f.path, f.label)}
          <input type="number" step="any" defaultValue={f.value}
            onChange={(e) => e.target.value !== "" && set(f.path, Number(e.target.value))} />
        </label>
      ))}
      <button disabled={!changed || busy} onClick={() => onSave(draft)}>
        Save as new version
      </button>
    </div>
  );
}