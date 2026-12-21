"use client";
import { Save } from "lucide-react";
import { useState } from "react";
import ParamSliders from "./components/ParamSliders";

export default function ParamEditor({ definition, onSave, busy }: {
  definition: any;
  onSave: (definition: any) => void;
  busy: boolean;
}) {
  const [draft, setDraft] = useState<any>(() => structuredClone(definition));
  const changed = JSON.stringify(draft) !== JSON.stringify(definition);
  return (
    <div>
      <ParamSliders definition={draft} onChange={setDraft} />
      <button className="btn small" disabled={!changed || busy} onClick={() => onSave(draft)}>
        <Save size={13} /> Save as new version
      </button>
    </div>
  );
}