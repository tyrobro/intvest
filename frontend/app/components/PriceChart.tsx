"use client";
import { useEffect, useRef, useState } from "react";
import { compact, inr, inr2 } from "../format";

const UP = "#35c48f";
const DOWN = "#ef6a6a";
const AMBER = "#e9b350";
const BLUE = "#6c8cff";
const GREY = "#7d869c";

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

  // Built once. The three panels share one time axis, so zoom and crosshair stay in step.
  useEffect(() => {
    let chart: any;
    let dead = false;
    (async () => {
      const lw = await import("lightweight-charts");
      if (dead || !box.current) return;
      chart = lw.createChart(box.current, {
        autoSize: true,
        layout: {
          background: { type: lw.ColorType.Solid, color: "#11141a" },
          textColor: "#7d869c",
          fontSize: 11,
          fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace",
          panes: { separatorColor: "#1f2530", separatorHoverColor: "#6c8cff", enableResize: true },
        },
        grid: { vertLines: { visible: false }, horzLines: { color: "#171c25" } },
        crosshair: {
          mode: lw.CrosshairMode.Normal,
          vertLine: { color: "#3a4356", labelBackgroundColor: "#2a3142", style: lw.LineStyle.Dashed },
          horzLine: { color: "#3a4356", labelBackgroundColor: "#2a3142", style: lw.LineStyle.Dashed },
        },
        rightPriceScale: { borderVisible: false },
        timeScale: { borderVisible: false, rightOffset: 4 },
      });

      const candle = chart.addSeries(lw.CandlestickSeries, {
        upColor: UP, downColor: DOWN, wickUpColor: UP, wickDownColor: DOWN,
        borderVisible: false, priceLineVisible: false,
      }, 0);
      const line = chart.addSeries(lw.LineSeries, {
        color: "#e8eaf0", lineWidth: 2, visible: false, priceLineVisible: false,
      }, 0);
      const volume = chart.addSeries(lw.HistogramSeries, {
        priceFormat: { type: "volume" }, priceScaleId: "volume",
        lastValueVisible: false, priceLineVisible: false,
      }, 0);
      chart.priceScale("volume", 0).applyOptions({ scaleMargins: { top: 0.88, bottom: 0 } });
      candle.priceScale().applyOptions({ scaleMargins: { top: 0.05, bottom: 0.14 } });

      const equity = chart.addSeries(lw.LineSeries, {
        color: BLUE, lineWidth: 2, priceLineVisible: false,
        priceFormat: { type: "custom", minMove: 1, formatter: (p: number) => compact(p) },
      }, 1);
      const hold = chart.addSeries(lw.LineSeries, {
        color: GREY, lineWidth: 1, priceLineVisible: false, lastValueVisible: false,
        priceFormat: { type: "custom", minMove: 1, formatter: (p: number) => compact(p) },
      }, 1);
      const dd = chart.addSeries(lw.AreaSeries, {
        lineColor: DOWN, lineWidth: 1, invertFilledArea: true,
        topColor: "rgba(239,106,106,0.22)", bottomColor: "rgba(239,106,106,0.22)",
        priceLineVisible: false, lastValueVisible: true,
        priceFormat: { type: "custom", minMove: 0.1, formatter: (p: number) => `${p.toFixed(0)}%` },
      }, 2);
      const panes = chart.panes();
      panes[0].setStretchFactor(3.2);
      panes[1].setStretchFactor(1.2);
      panes[2].setStretchFactor(0.8);

      chart.subscribeCrosshairMove((p: any) => {
        setHover(typeof p.time === "string" ? snapshot(lookup.current, p.time) : null);
      });
      ctx.current = {
        chart, candle, line, volume, equity, hold, dd,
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

  // New data replaces the old. The zoom is kept.
  useEffect(() => {
    const c = ctx.current;
    if (!ready || !c) return;
    const curve: any[] = result.equity_curve;
    const candles: any[] = result.candles;

    c.candle.setData(candles);
    c.line.setData(candles.map((k) => ({ time: k.time, value: k.close })));
    c.volume.setData(candles.map((k) => ({
      time: k.time, value: k.volume ?? 0,
      color: k.close >= k.open ? "rgba(53,196,143,0.28)" : "rgba(239,106,106,0.28)",
    })));
    c.equity.setData(curve.map((p) => ({ time: p.date, value: p.strategy })));
    c.hold.setData(curve.map((p) => ({ time: p.date, value: p.buy_and_hold })));
    c.dd.setData(curve.map((p) => ({ time: p.date, value: p.drawdown * 100 })));

    // Arrows only. Details show in the legend when the cursor is on that day.
    const marks: any[] = [];
    const notes = new Map<string, any[]>();
    const note = (d: string, text: string, color: string) =>
      notes.set(d, [...(notes.get(d) ?? []), { text, color }]);
    for (const t of result.trades) {
      const bought = t.entry_date.slice(0, 10);
      marks.push({ time: bought, position: "belowBar", color: UP, shape: "arrowUp", size: 1 });
      note(bought, `Bought ${t.shares} at ${inr2(t.entry_price)}`, UP);
      if (t.exit_date) {
        const sold = t.exit_date.slice(0, 10);
        const stop = t.reason === "stop-loss";
        marks.push({ time: sold, position: "aboveBar", color: stop ? AMBER : DOWN, shape: "arrowDown", size: 1 });
        note(sold, `${stop ? "Stopped out" : "Sold"} ${t.shares} at ${inr2(t.exit_price)}, profit ${inr(t.pnl)}`, stop ? AMBER : DOWN);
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
    <div className="card chartcard">
      <div className="chart-head">
        <div className="seg">
          <button className={kind === "candles" ? "on" : ""} onClick={() => setKind("candles")}>Candles</button>
          <button className={kind === "line" ? "on" : ""} onClick={() => setKind("line")}>Line</button>
        </div>
        <span className="muted small">
          <span className="key"><i style={{ background: UP }} /> buy</span>{" "}
          <span className="key"><i style={{ background: DOWN }} /> sell</span>{" "}
          <span className="key"><i style={{ background: AMBER }} /> stop-loss</span>
          <span className="faint"> · scroll to zoom, drag to pan</span>
        </span>
        <div className="seg">
          {([["1M", 1], ["6M", 6], ["1Y", 12], ["3Y", 36]] as [string, number][]).map(([l, m]) => (
            <button key={l} onClick={() => zoom(m)}>{l}</button>
          ))}
          <button onClick={() => zoom(null)}>All</button>
        </div>
      </div>
      <div className="legend mono">
        {s && (
          <>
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
          </>
        )}
      </div>
      <div className="chartbox">
        <div ref={box} className="chart" />
        {!ready && <div className="chartwait">Loading chart…</div>}
      </div>
    </div>
  );
}