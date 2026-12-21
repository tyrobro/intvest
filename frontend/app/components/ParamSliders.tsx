"use client";
import { fieldsOf, setPath } from "../params";
import Slider from "./Slider";

const TITLES = { Buy: "Buy when", Sell: "Sell when", "Stop-loss": "Stop-loss" } as const;

export default function ParamSliders({ definition, onChange }: {
  definition: any;
  onChange: (definition: any) => void;
}) {
  const fields = fieldsOf(definition);
  return (
    <>
      {(["Buy", "Sell", "Stop-loss"] as const).map((group) => {
        const mine = fields.filter((f) => f.group === group);
        if (!mine.length) return null;
        const rules = [...new Set(mine.map((f) => f.ruleKey))];
        return (
          <section className="sgroup" key={group}>
            <h4>{TITLES[group]}</h4>
            {rules.map((key) => {
              const inRule = mine.filter((f) => f.ruleKey === key);
              return (
                <div className="rule" key={key}>
                  <div className="rule-text mono">{inRule[0].rule}</div>
                  {inRule.map((f) => (
                    <Slider key={f.path.join(".")} label={f.label} unit={f.unit}
                      min={f.min} max={f.max} step={f.step} value={f.value}
                      onChange={(v) => onChange(setPath(definition, f.path,
                        Number.isInteger(f.step) ? Math.round(v) : v))} />
                  ))}
                </div>
              );
            })}
          </section>
        );
      })}
    </>
  );
}