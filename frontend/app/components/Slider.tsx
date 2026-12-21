"use client";
import { useEffect, useState } from "react";

function NumberBox({ value, min, max, step, onChange }: {
  value: number; min: number; max: number; step: number;
  onChange: (v: number) => void;
}) {
  // Keeps what is being typed, so the box can be cleared and retyped.
  const [text, setText] = useState(String(value));
  useEffect(() => {
    if (Number(text) !== value) setText(String(value));
  }, [value]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <input type="number" value={text} min={min} max={max} step={step}
      onChange={(e) => {
        setText(e.target.value);
        const n = e.target.valueAsNumber;
        if (!Number.isNaN(n)) onChange(n);
      }} />
  );
}

export default function Slider({ label, value, min, max, step, unit = "", hint, onChange }: {
  label: string; value: number; min: number; max: number; step: number;
  unit?: string; hint?: string; onChange: (v: number) => void;
}) {
  const span = max - min || 1;
  const progress = Math.min(100, Math.max(0, ((value - min) / span) * 100));
  return (
    <div className="slider">
      <div className="slider-top">
        <span title={hint}>{label}</span>
        <span className="slider-value">
          <NumberBox value={value} min={min} max={max} step={step} onChange={onChange} />
          <i>{unit}</i>
        </span>
      </div>
      <input type="range" min={min} max={max} step={step} value={value} aria-label={label}
        style={{ "--p": `${progress}%` } as React.CSSProperties}
        onChange={(e) => onChange(Number(e.target.value))} />
    </div>
  );
}