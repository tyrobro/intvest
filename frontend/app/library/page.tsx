"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { del, get, patch, post } from "../api";
import Compare from "../Compare";
import ParamEditor from "../ParamEditor";
import ExportCode from "../components/ExportCode";

export default function Library() {
  const [list, setList] = useState<any[]>([]);
  const [open, setOpen] = useState<any>(null);
  const [name, setName] = useState("");
  const [saves, setSaves] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    get("/strategies").then(setList).catch((e) => setError(e.message));
  }, []);

  async function attempt(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  }

  const show = (id: number) => attempt(async () => {
    const strategy = await get(`/strategies/${id}`);
    setOpen(strategy);
    setName(strategy.name);
  });

  const saveVersion = (definition: any) => attempt(async () => {
    await post(`/strategies/${open.id}/versions`, definition);
    setSaves(saves + 1);
    setOpen(await get(`/strategies/${open.id}`));
    setList(await get("/strategies"));
  });

  const rename = () => attempt(async () => {
    const strategy = await patch(`/strategies/${open.id}`, { name });
    setOpen(strategy);
    setName(strategy.name);
    setList(await get("/strategies"));
  });

  const remove = () => {
    const ok = window.confirm(
      `Delete "${open.name}" with all its versions and saved results? This cannot be undone.`);
    if (!ok) return;
    attempt(async () => {
      await del(`/strategies/${open.id}`);
      setOpen(null);
      setList(await get("/strategies"));
    });
  };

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
          <section>
            <label>Name
              <input value={name} maxLength={100} onChange={(e) => setName(e.target.value)} />
            </label>
            <button disabled={busy || !name.trim() || name.trim() === open.name} onClick={rename}>
              Rename
            </button>{" "}
            <button className="danger" disabled={busy} onClick={remove}>Delete strategy</button>
            {open.description && <p><i>“{open.description}”</i></p>}
          </section>
          {[...open.versions].reverse().map((v: any) => (
            <section key={`${v.id}-${saves}`}>
              <b>Version {v.number}</b> <small>{v.created_at.slice(0, 10)}</small>
              <pre>{v.rules}</pre>
              <details>
                <summary>Change numbers</summary>
                <ParamEditor definition={v.definition} onSave={saveVersion} busy={busy} />
              </details>
              <ExportCode bare definition={{ ...v.definition, name: open.name }} />
            </section>
          ))}
          <Compare versions={open.versions} />
        </>
      )}
    </main>
  );
}