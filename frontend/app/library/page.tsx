"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { get, post } from "../api";
import Compare from "../Compare";
import ParamEditor from "../ParamEditor";

export default function Library() {
  const [list, setList] = useState<any[]>([]);
  const [open, setOpen] = useState<any>(null);
  const [saves, setSaves] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    get("/strategies").then(setList).catch((e) => setError(e.message));
  }, []);

  async function show(id: number) {
    try {
      setError("");
      setOpen(await get(`/strategies/${id}`));
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function saveVersion(definition: any) {
    setBusy(true);
    setError("");
    try {
      await post(`/strategies/${open.id}/versions`, definition);
      setSaves(saves + 1);
      setOpen(await get(`/strategies/${open.id}`));
      setList(await get("/strategies"));
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  }

  return (
    <main>
      <h1>Saved strategies</h1>
      <p><Link href="/">← New strategy</Link></p>
      {error && <p className="warn">{error}</p>}
      {!list.length && !error && <p>Nothing saved yet. Approve a strategy on the first page.</p>}

      <section>
        {list.map((s) => (
          <p key={s.id}>
            <button onClick={() => show(s.id)}>{s.name}</button>{" "}
            <small>{s.versions} version{s.versions > 1 ? "s" : ""}</small>
          </p>
        ))}
      </section>

      {open && (
        <>
          <h2>{open.name}</h2>
          {open.description && <p><i>“{open.description}”</i></p>}
          {[...open.versions].reverse().map((v: any) => (
            <section key={`${v.id}-${saves}`}>
              <b>Version {v.number}</b> <small>{v.created_at.slice(0, 10)}</small>
              <pre>{v.rules}</pre>
              <details>
                <summary>Change numbers</summary>
                <ParamEditor definition={v.definition} onSave={saveVersion} busy={busy} />
              </details>
            </section>
          ))}
          <Compare versions={open.versions} />
        </>
      )}
    </main>
  );
}