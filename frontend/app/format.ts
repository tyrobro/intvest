export const inr = (x: number | null | undefined) =>
  x == null ? "n/a" : `${x < 0 ? "−" : ""}₹${Math.abs(Math.round(x)).toLocaleString("en-IN")}`;

export const inr2 = (x: number) =>
  `₹${x.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export const pct = (x: number | null | undefined) =>
  x == null ? "n/a" : `${(x * 100).toFixed(1)}%`;

export const num = (x: number | null | undefined) =>
  x == null ? "n/a" : x.toFixed(2);

export const tone = (x: number | null | undefined) =>
  x == null || x === 0 ? "" : x > 0 ? "up" : "down";