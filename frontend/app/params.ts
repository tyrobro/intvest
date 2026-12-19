export type Path = (string | number)[];
export type Field = {
  path: Path;
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
};

const LABELS: Record<string, string> = {
  period: "period",
  fast: "MACD fast",
  slow: "MACD slow",
  signal: "MACD signal",
  value: "Level",
  stop_loss_pct: "Stop-loss (%)",
};

function rangeFor(key: string, value: number, hint: string) {
  if (key === "period") return { min: 2, max: 200, step: 1 };
  if (key === "stop_loss_pct") return { min: 0.5, max: 20, step: 0.5 };
  if (key === "fast" || key === "slow" || key === "signal")
    return { min: 2, max: 60, step: 1 };
  if (hint === "rsi") return { min: 0, max: 100, step: 1 };
  const big = Math.max(10, Math.abs(value) * 2);
  return { min: hint === "price" ? 0 : -big, max: big, step: big > 200 ? 1 : 0.1 };
}

/** Finds every number in a strategy that a person might want to change. */
export function collect(node: any, path: Path, out: Field[], hint = "price") {
  if (Array.isArray(node)) {
    node.forEach((item, i) => collect(item, [...path, i], out, hint));
    return;
  }
  if (!node || typeof node !== "object") return;

  let here = hint;
  if (node.type === "comparison" || node.type === "crossover") {
    const kinds = [node.left?.type, node.right?.type];
    here = kinds.includes("rsi") ? "rsi" : kinds.includes("macd") ? "macd" : "price";
  }
  for (const [key, value] of Object.entries(node)) {
    if (typeof value === "number" && key in LABELS) {
      const label = key === "period"
        ? `${String(node.type).toUpperCase()} period`
        : LABELS[key];
      const r = rangeFor(key, value, here);
      out.push({
        path: [...path, key], label, value,
        min: Math.min(r.min, value), max: Math.max(r.max, value), step: r.step,
      });
    } else {
      collect(value, [...path, key], out, here);
    }
  }
}

export function describe(path: Path, label: string) {
  const parts: string[] = [];
  if (path[0] === "entry") parts.push("Buy");
  else if (path[0] === "exit") parts.push("Sell");
  path.forEach((p, i) => {
    if (path[i - 1] === "conditions") parts.push(`rule ${Number(p) + 1}`);
    else if (p === "left" || p === "right") parts.push(p);
  });
  parts.push(label);
  return parts.join(" › ");
}

export function setPath(obj: any, path: Path, value: number) {
  const next = structuredClone(obj);
  let node = next;
  path.slice(0, -1).forEach((p) => (node = node[p]));
  node[path[path.length - 1]] = value;
  return next;
}