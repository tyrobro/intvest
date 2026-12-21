"use client";
import { BookOpen, FlaskConical, LineChart } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

export default function TopBar({ busy = false }: { busy?: boolean }) {
  const path = usePathname();
  return (
    <>
      <header className="topbar">
        <Link href="/" className="brand">
          <span className="brand-mark"><LineChart size={14} strokeWidth={2.6} /></span>
          intvest
        </Link>
        <nav className="nav">
          <Link href="/" className={path === "/" ? "on" : ""}><FlaskConical size={15} /> Workbench</Link>
          <Link href="/library" className={path === "/library" ? "on" : ""}><BookOpen size={15} /> Library</Link>
        </nav>
        <span className="tagline">From trading ideas to quantitative evidence</span>
      </header>
      <div className={`progress ${busy ? "on" : ""}`} />
    </>
  );
}