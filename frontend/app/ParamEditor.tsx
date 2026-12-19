"use client";
import { useState } from "react";
import { collect, describe, Field, Path, setPath } from "./params";

export default function ParamEditor({ definition, onSave, busy }: {
  definition: any;
  onSave: (definition: any) => void;
  busy: boolean;
}) {
  const [draft, setDraft] = useState<any>(() => structuredClone(definition));
  const fields: Field[] = [];
  collect(draft, [], fields);
  const changed = JSON.stringify(draft) !== JSON.stringify(definition);

  const set = (path: Path, value: number) => setDraft(setPath(draft, path, value));

  return (
    <div>
      {fields.map((f) => (
        <label key={f.path.join(".")}>
          {describe(f.path, f.label)}
          <input type="number" step="any" defaultValue={f.value}
            onChange={(e) => e.target.value !== "" && set(f.path, Number(e.target.value))} />
        </label>
      ))}
      <button disabled={!changed || busy} onClick={() => onSave(draft)}>
        Save as new version
      </button>
    </div>
  );
}