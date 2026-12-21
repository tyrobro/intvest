export type Path = (string | number)[];
export type Field = {
  path: Path;
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  unit: string;
  group: "Buy" | "Sell" | "Stop-loss";
  ruleKey: string;
  rule: string;
};

const LABELS: Record<string, string> = {
  period: "length",
  fast: "MACD fast length",
  slow: "MACD slow length",
  signal: "MACD signal length",
  value: "Level",
  stop_loss_pct: "Stop-loss",
};

const num = (x: number) => String(Number(x.toFixed(4)));

function operandText(o: any): string {
  if (!o) return "?";
  if (o.type === "price") return o.field[0].toUpperCase() + o.field.slice(1);
  if (o.type === "value") return num(o.value);
  if (o.type === "macd") return `MACD(${o.fast},${o.slow},${o.signal}) ${o.output}`;
  return `${String(o.type).toUpperCase()}(${o.period})`;
}

/** Plain-English text for one rule, such as "SMA(20) crosses above SMA(50)". */
export function conditionText(c: any): string {
  if (c.type === "group") {
    return "(" + c.conditions.map(conditionText).join(` ${c.operator} `) + ")";
  }
  if (c.type === "crossover") {
    return `${operandText(c.left)} crosses ${c.direction} ${operandText(c.right)}`;
  }
  return `${operandText(c.left)} ${c.operator} ${operandText(c.right)}`;
}

function rangeFor(key: string, value: number, hint: string) {
  if (key === "period") return { min: 2, max: 200, step: 1 };
  if (key === "stop_loss_pct") return { min: 0.5, max: 20, step: 0.5 };
  if (key === "fast" || key === "slow" || key === "signal")
    return { min: 2, max: 60, step: 1 };
  if (hint === "rsi") return { min: 0, max: 100, step: 1 };
  const big = Math.max(10, Math.abs(value) * 2);
  return { min: hint === "price" ? 0 : -big, max: big, step: big > 200 ? 1 : 0.1 };
}

/** Every number in a strategy that a person might want to change. */
export function fieldsOf(definition: any): Field[] {
  const out: Field[] = [];

  const walk = (node: any, path: Path, rule: any, hint: string) => {
    if (Array.isArray(node)) {
      node.forEach((item, i) => walk(item, [...path, i], rule, hint));
      return;
    }
    if (!node || typeof node !== "object") return;

    let here = hint;
    let current = rule;
    if (node.type === "comparison" || node.type === "crossover") {
      const kinds = [node.left?.type, node.right?.type];
      here = kinds.includes("rsi") ? "rsi" : kinds.includes("macd") ? "macd" : "price";
      current = {
        key: path.join("."),
        text: conditionText(node),
        twins: node.left?.type === node.right?.type,
      };
    }
    for (const [key, value] of Object.entries(node)) {
      if (typeof value === "number" && key in LABELS && current) {
        const side = path[path.length - 1];
        const which = current.twins ? (side === "left" ? " (first)" : " (second)") : "";
        const label = key === "period"
          ? `${String(node.type).toUpperCase()} length${which}`
          : LABELS[key];
        const r = rangeFor(key, value, here);
        out.push({
          path: [...path, key], label, value, unit: "",
          min: Math.min(r.min, value), max: Math.max(r.max, value), step: r.step,
          group: path[0] === "entry" ? "Buy" : "Sell",
          ruleKey: current.key, rule: current.text,
        });
      } else {
        walk(value, [...path, key], current, here);
      }
    }
  };

  if (definition?.entry) walk(definition.entry, ["entry"], null, "price");
  if (definition?.exit) walk(definition.exit, ["exit"], null, "price");
  if (typeof definition?.stop_loss_pct === "number") {
    const r = rangeFor("stop_loss_pct", definition.stop_loss_pct, "price");
    out.push({
      path: ["stop_loss_pct"], label: "Sell if the price falls", value: definition.stop_loss_pct,
      unit: "%", min: Math.min(r.min, definition.stop_loss_pct),
      max: Math.max(r.max, definition.stop_loss_pct), step: r.step,
      group: "Stop-loss", ruleKey: "stop", rule: "below your buy price",
    });
  }
  return out;
}

export function setPath(obj: any, path: Path, value: number) {
  const next = structuredClone(obj);
  let node = next;
  path.slice(0, -1).forEach((p) => (node = node[p]));
  node[path[path.length - 1]] = value;
  return next;
}