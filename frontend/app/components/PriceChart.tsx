"use client";
import { useEffect, useRef, useState } from "react";
import { inr, inr2 } from "../format";

const UP = "#26a69a";
const DOWN = "#ef5350";
const BLUE = "#2f81f7";
const GREY = "#7d869c";
const AMBER = "#f0b429";

type Kind = "candles" | "line";

function snapshot(l: any, t: string) {
  return {
    t,
    c: l.candles?.get(t),
    eq: l.equity?.get(t),
    hold: l.hold?.get(t),
    dd: l.dd?.get(t),
    notes: l.notes?.get(t) ?? [],
  };
}

export default function PriceChart({ result }: { result: any }) {
  const box = useRef<HTMLDivElement>(null);
  const ctx = useRef<any>(null);
  const lookup = useRef<any>({});
  const lastSymbol = useRef("");
  const [kind, setKind] = useState<Kind>("candles");
  const [ready, setReady] = useState(false);
  const [hover, setHover] = useState<any>(null);
  const [latest, setLatest] = useState<any>(null);

  // Build the chart once. Its three panes share one time axis, so zooming and
  // the crosshair stay in step.
  useEffect(() => {
    let chart: any;
    let dead = false;
    (async () => {
      const lw = await import("lightweight-charts");
      if (dead || !box.current) return;
      chart = lw.createChart(box.current, {
        autoSize: true,
        layout: {
          background: { type: lw.ColorType.Solid, color: "#0b0e14" },
          textColor: "#8b93a7",
          fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace",
          panes: { separatorColor: "#222a38", separatorHoverColor: "#2f81f7", enableResize: true },
        },
        grid: { vertLines: { color: "#141a24" }, horzLines: { color: "#141a24" } },
        crosshair: { mode: lw.CrosshairMode.Normal },
        rightPriceScale: { borderColor: "#222a38" },
        timeScale: { borderColor: "#222a38" },
      });
      const candle = chart.addSeries(lw.CandlestickSeries, {
        upColor: UP, downColor: DOWN, wickUpColor: UP, wickDownColor: DOWN,
        borderVisible: false, priceLineVisible: false,
      }, 0);
      const line = chart.addSeries(lw.LineSeries, {
        color: "#e6edf3", lineWidth: 2, visible: false, priceLineVisible: false,
      }, 0);
      const equity = chart.addSeries(lw.LineSeries, {
        color: BLUE, lineWidth: 2, priceLineVisible: false,
        priceFormat: { type: "price", precision: 0, minMove: 1 },
      }, 1);
      const hold = chart.addSeries(lw.LineSeries, {
        color: GREY, lineWidth: 1, priceLineVisible: false, lastValueVisible: false,
        priceFormat: { type: "price", precision: 0, minMove: 1 },
      }, 1);
      const dd = chart.addSeries(lw.AreaSeries, {
        lineColor: DOWN, lineWidth: 1, invertFilledArea: true,
        topColor: "rgba(239,83,80,0.3)", bottomColor: "rgba(239,83,80,0.3)",
        priceLineVisible: false,
        priceFormat: { type: "custom", minMove: 0.1, formatter: (p: number) => `${p.toFixed(1)}%` },
      }, 2);
      const panes = chart.panes();
      panes[0].setStretchFactor(3);
      panes[1].setStretchFactor(1.2);
      panes[2].setStretchFactor(0.8);

      chart.subscribeCrosshairMove((p: any) => {
        setHover(typeof p.time === "string" ? snapshot(lookup.current, p.time) : null);
      });
      ctx.current = {
        chart, candle, line, equity, hold, dd,
        candleMarks: lw.createSeriesMarkers(candle, []),
        lineMarks: lw.createSeriesMarkers(line, []),
      };
      setReady(true);
    })();
    return () => {
      dead = true;
      chart?.remove();
      ctx.current = null;
      setReady(false);
    };
  }, []);

  // Replace the data whenever a new result arrives. The zoom is kept.
  useEffect(() => {
    const c = ctx.current;
    if (!ready || !c) return;
    const curve: any[] = result.equity_curve;
    const candles: any[] = result.candles;

    c.candle.setData(candles);
    c.line.setData(candles.map((k) => ({ time: k.time, value: k.close })));
    c.equity.setData(curve.map((p) => ({ time: p.date, value: p.strategy })));
    c.hold.setData(curve.map((p) => ({ time: p.date, value: p.buy_and_hold })));
    c.dd.setData(curve.map((p) => ({ time: p.date, value: p.drawdown * 100 })));

    const marks: any[] = [];
    const notes = new Map<string, any[]>();
    const note = (d: string, text: string, color: string) =>
      notes.set(d, [...(notes.get(d) ?? []), { text, color }]);
    for (const t of result.trades) {
      const bought = t.entry_date.slice(0, 10);
      marks.push({ time: bought, position: "belowBar", color: UP, shape: "arrowUp", text: "BUY" });
      note(bought, `BUY ${t.shares} @ ${inr2(t.entry_price)}`, UP);
      if (t.exit_date) {
        const sold = t.exit_date.slice(0, 10);
        const stop = t.reason === "stop-loss";
        marks.push({ time: sold, position: "aboveBar", color: stop ? AMBER : DOWN, shape: "arrowDown", text: stop ? "STOP" : "SELL" });
        note(sold, `${stop ? "STOP-LOSS" : "SELL"} ${t.shares} @ ${inr2(t.exit_price)}  profit ${inr(t.pnl)}`, stop ? AMBER : DOWN);
      }
    }
    marks.sort((a, b) => (a.time < b.time ? -1 : a.time > b.time ? 1 : 0));
    c.candleMarks.setMarkers(marks);
    c.lineMarks.setMarkers(marks);

    const by = (rows: any[], key: string, value: (r: any) => number) =>
      new Map<string, number>(rows.map((r) => [r[key], value(r)]));
    lookup.current = {
      candles: new Map(candles.map((k) => [k.time, k])),
      equity: by(curve, "date", (p) => p.strategy),
      hold: by(curve, "date", (p) => p.buy_and_hold),
      dd: by(curve, "date", (p) => p.drawdown * 100),
      notes,
    };
    setLatest(snapshot(lookup.current, candles[candles.length - 1].time));

    if (lastSymbol.current !== result.symbol) {
      c.chart.timeScale().fitContent();
      lastSymbol.current = result.symbol;
    }
  }, [ready, result]);

  useEffect(() => {
    const c = ctx.current;
    if (!ready || !c) return;
    c.candle.applyOptions({ visible: kind === "candles" });
    c.line.applyOptions({ visible: kind === "line" });
  }, [ready, kind]);

  function zoom(months: number | null) {
    const c = ctx.current;
    if (!c) return;
    const candles: any[] = result.candles;
    if (months === null) return c.chart.timeScale().fitContent();
    const to = candles[candles.length - 1].time;
    const from = new Date(to);
    from.setMonth(from.getMonth() - months);
    try {
      c.chart.timeScale().setVisibleRange({ from: from.toISOString().slice(0, 10), to });
    } catch {
      c.chart.timeScale().fitContent();
    }
  }

  const s = hover ?? latest;
  const up = s?.c && s.c.close >= s.c.open;

  return (
    <div className="panel chartpanel">
      <div className="toolbar">
        <div className="seg">
          <button className={kind === "candles" ? "on" : ""} onClick={() => setKind("candles")}>Candles</button>
          <button className={kind === "line" ? "on" : ""} onClick={() => setKind("line")}>Line</button>
        </div>
        <div className="seg">
          {([["1M", 1], ["6M", 6], ["1Y", 12], ["3Y", 36]] as [string, number][]).map(([l, m]) => (
            <button key={l} onClick={() => zoom(m)}>{l}</button>
          ))}
          <button onClick={() => zoom(null)}>All</button>
        </div>
        <small className="muted">Scroll to zoom, drag to pan. Drag the lines between panels to resize.</small>
      </div>
      <div className="chartbox">
        <div ref={box} className="chart" />
        {s && (
          <div className="legend mono">
            <b>{s.t}</b>
            {s.c && kind === "candles" && (
              <span className={up ? "up" : "down"}>
                O {s.c.open.toFixed(2)}  H {s.c.high.toFixed(2)}  L {s.c.low.toFixed(2)}  C {s.c.close.toFixed(2)}
              </span>
            )}
            {s.c && kind === "line" && <span>Close {s.c.close.toFixed(2)}</span>}
            {s.eq != null && <span style={{ color: BLUE }}>Strategy {inr(s.eq)}</span>}
            {s.hold != null && <span style={{ color: GREY }}>Buy &amp; hold {inr(s.hold)}</span>}
            {s.dd != null && <span className="down">Drawdown {s.dd.toFixed(1)}%</span>}
            {s.notes.map((n: any, i: number) => (
              <span key={i} style={{ color: n.color }}>{n.text}</span>
            ))}
          </div>
        )}
        {!ready && <div className="chartwait muted">Loading chart…</div>}
      </div>
    </div>
  );
}