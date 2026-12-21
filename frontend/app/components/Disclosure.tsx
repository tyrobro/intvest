"use client";
import { ChevronDown } from "lucide-react";
import { useState } from "react";

/** A collapsible section. Its content only exists while it is open. */
export default function Disclosure({ title, children }: {
  title: string;
  children: React.ReactNode;
}) {
  const [open, setOpen] = useState(false);
  return (
    <div className={`accordion ${open ? "" : "closed"}`} style={{ marginTop: 10, marginBottom: 0 }}>
      <button onClick={() => setOpen(!open)}>{title} <ChevronDown size={16} /></button>
      {open && <div className="inner" style={{ paddingTop: 4, paddingBottom: 12 }}>{children}</div>}
    </div>
  );
}