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

/** 3,65,888 becomes 3.66L, and 1,20,00,000 becomes 1.2Cr. */
export const compact = (x: number) => {
  const a = Math.abs(x), sign = x < 0 ? "-" : "";
  if (a >= 1e7) return `${sign}${(a / 1e7).toFixed(2)}Cr`;
  if (a >= 1e5) return `${sign}${(a / 1e5).toFixed(2)}L`;
  if (a >= 1e3) return `${sign}${(a / 1e3).toFixed(1)}k`;
  return `${sign}${a.toFixed(0)}`;
};