"use client";
import { BookOpen, Pencil, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { del, get, patch, post } from "../api";
import Compare from "../Compare";
import Disclosure from "../components/Disclosure";
import ExportCode from "../components/ExportCode";
import TopBar from "../components/TopBar";
import ParamEditor from "../ParamEditor";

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
    <div className="shell">
      <TopBar busy={busy} />
      <div className="page">
        <div className="library">
          <div>
            <h1>Saved strategies</h1>
            {!list.length && !error && (
              <p className="muted">Nothing saved yet. Approve a strategy in the workbench.</p>
            )}
            <div className="list">
              {list.map((s) => (
                <button key={s.id} className={open?.id === s.id ? "on" : ""} onClick={() => show(s.id)}>
                  <b>{s.name}</b>
                  <small className="muted">{s.versions} version{s.versions > 1 ? "s" : ""}</small>
                </button>
              ))}
            </div>
          </div>

          <div className="stack">
            {error && <p className="warn">{error}</p>}
            {!open && (
              <div className="card empty">
                <BookOpen size={32} color="#6c8cff" style={{ margin: "0 auto" }} />
                <h2>Pick a strategy</h2>
                <p>Open one to see its versions, tune the numbers, compare versions on unseen data, or export code.</p>
              </div>
            )}
            {open && (
              <>
                <div className="card pad">
                  <div className="titlebar">
                    <input value={name} maxLength={100} aria-label="Strategy name"
                      onChange={(e) => setName(e.target.value)} />
                    <button className="btn secondary" disabled={busy || !name.trim() || name.trim() === open.name}
                      onClick={rename}><Pencil size={14} /> Rename</button>
                    <button className="btn danger" disabled={busy} onClick={remove}>
                      <Trash2 size={14} /> Delete
                    </button>
                  </div>
                  {open.description && <p className="muted" style={{ marginTop: 10 }}><i>“{open.description}”</i></p>}
                </div>

                {[...open.versions].reverse().map((v: any) => (
                  <div className="card pad" key={`${v.id}-${saves}`}>
                    <div className="version-head">
                      <b>Version {v.number}</b>
                      <small className="muted">{v.created_at.slice(0, 10)}</small>
                    </div>
                    <pre className="rules">{v.rules}</pre>
                    <Disclosure title="Tune the numbers">
                      <ParamEditor definition={v.definition} onSave={saveVersion} busy={busy} />
                    </Disclosure>
                    <Disclosure title="Export code">
                      <ExportCode definition={{ ...v.definition, name: open.name }} />
                    </Disclosure>
                  </div>
                ))}
                <Compare versions={open.versions} />
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}