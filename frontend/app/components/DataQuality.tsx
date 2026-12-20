export default function DataQuality({ result }: { result: any }) {
  const q = result.data_quality;
  const warnings = q.issues.filter((i: any) => i.severity === "warning").length;

  return (
    <details className="panel" open={warnings > 0}>
      <summary>
        Data check: {warnings ? `${warnings} warning${warnings > 1 ? "s" : ""}` : "no problems found"}
        {" "}· {q.bars} days · {q.first_date} to {q.last_date}
      </summary>
      {q.issues.map((i: any) => (
        <div key={i.kind} className={`issue ${i.severity}`}>
          <b>{i.severity === "warning" ? "Check" : "Note"}</b> {i.message}
          {i.dates.length > 0 && <small className="mono"> {i.dates.join(", ")}</small>}
        </div>
      ))}
      <p className="note">
        Prices come from a free source (Yahoo Finance) that can have gaps and errors. Only
        shares whose prices are still available can be tested. Companies that were delisted,
        merged or renamed are usually missing, and that makes past results look better than
        they were. Treat these results as research, not proof.
      </p>
    </details>
  );
}