import { AlertTriangle, Info } from "lucide-react";

export default function DataQuality({ result }: { result: any }) {
  const notes: string[] = result.warnings ?? [];
  const q = result.data_quality;
  return (
    <div>
      <p className="muted">
        {q.bars} days of prices, {q.first_date} to {q.last_date}.
      </p>
      {notes.map((w) => (
        <div key={w} className="issue warning"><AlertTriangle size={16} /><div>{w}</div></div>
      ))}
      {q.issues.map((i: any) => (
        <div key={i.kind} className={`issue ${i.severity}`}>
          {i.severity === "warning" ? <AlertTriangle size={16} /> : <Info size={16} />}
          <div>
            <div>{i.message}</div>
            {i.dates.length > 0 && (
              <div className="dates">
                {i.dates.map((d: string) => <span key={d} className="chip mono">{d}</span>)}
              </div>
            )}
          </div>
        </div>
      ))}
      <p className="fine">
        Prices come from a free source (Yahoo Finance) that can have gaps and errors. Only
        shares whose prices are still available can be tested. Companies that were delisted,
        merged or renamed are usually missing, and that makes past results look better than
        they were. Treat these results as research, not proof.
      </p>
    </div>
  );
}