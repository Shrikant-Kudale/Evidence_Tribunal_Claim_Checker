import { useEffect, useState, type ReactNode } from "react";
import type { Confidence, Verdict } from "../types/api";

// Class names are written out in full so Tailwind can see them.
export const VERDICT: Record<Verdict, {
  label: string; color: string; soft: string; ring: string; solid: string; chip: string; gradient: string; hex: string; icon: IconName; meaning: string;
}> = {
  supported: {
    label: "Supported", color: "text-emerald-700", soft: "bg-emerald-50", ring: "border-emerald-200", solid: "bg-emerald-600",
    chip: "bg-emerald-100 text-emerald-800", gradient: "from-emerald-500 to-teal-500", hex: "#059669", icon: "check",
    meaning: "At least two independent sources agree, and the other side is clearly lighter.",
  },
  contradicted: {
    label: "Contradicted", color: "text-rose-700", soft: "bg-rose-50", ring: "border-rose-200", solid: "bg-rose-600",
    chip: "bg-rose-100 text-rose-800", gradient: "from-rose-500 to-orange-500", hex: "#e11d48", icon: "cross",
    meaning: "At least two independent sources disagree with it, and the other side is clearly lighter.",
  },
  disputed: {
    label: "Disputed", color: "text-amber-700", soft: "bg-amber-50", ring: "border-amber-200", solid: "bg-amber-500",
    chip: "bg-amber-100 text-amber-800", gradient: "from-amber-400 to-orange-500", hex: "#d97706", icon: "split",
    meaning: "Credible sources land on both sides, so the app will not pick one.",
  },
  not_enough_evidence: {
    label: "Not enough evidence", color: "text-slate-600", soft: "bg-slate-100", ring: "border-slate-200", solid: "bg-slate-500",
    chip: "bg-slate-200 text-slate-700", gradient: "from-slate-400 to-slate-500", hex: "#64748b", icon: "dots",
    meaning: "Fewer than two independent sources take a side, so no verdict is given.",
  },
  could_not_check: {
    label: "Could not check", color: "text-slate-600", soft: "bg-slate-100", ring: "border-slate-200", solid: "bg-slate-500",
    chip: "bg-slate-200 text-slate-700", gradient: "from-slate-400 to-slate-500", hex: "#64748b", icon: "dots",
    meaning: "A service failed, so nothing was decided.",
  },
};

export const CONFIDENCE: Record<Confidence, { level: number; color: string }> = {
  high: { level: 3, color: "bg-emerald-500" },
  medium: { level: 2, color: "bg-amber-500" },
  low: { level: 1, color: "bg-rose-400" },
};

export type IconName =
  | "check" | "cross" | "split" | "dots" | "search" | "scale" | "layers" | "bolt" | "trace" | "flask" | "history" | "chart"
  | "target" | "link" | "spark" | "shield";

const PATHS: Record<IconName, ReactNode> = {
  check: <path d="M5 12.5l4.5 4.5L19 7" />,
  cross: <path d="M6 6l12 12M18 6L6 18" />,
  split: <path d="M12 4v16M4 9l4-4 4 4M12 15l4 4 4-4" />,
  dots: <path d="M6 12h.01M12 12h.01M18 12h.01" strokeWidth="3.2" />,
  search: <><circle cx="11" cy="11" r="6.5" /><path d="M16 16l4.5 4.5" /></>,
  scale: <path d="M12 4v16M5 20h14M5 8h14M5 8l-2.5 6a3 3 0 005 0L5 8zM19 8l-2.5 6a3 3 0 005 0L19 8z" />,
  layers: <path d="M12 3l9 5-9 5-9-5 9-5zM3 13l9 5 9-5" />,
  bolt: <path d="M13 3L5 13h6l-1 8 8-10h-6l1-8z" />,
  trace: <path d="M4 6h10M4 12h16M4 18h7M17 4l3 2-3 2M14 16l3 2 3-2" />,
  flask: <path d="M9 3h6M10 3v6l-5 9a2 2 0 002 3h10a2 2 0 002-3l-5-9V3M8 15h8" />,
  history: <path d="M4 12a8 8 0 108-8 8 8 0 00-6 2.7M4 4v4h4M12 8v4l3 2" />,
  chart: <path d="M4 20V10M10 20V4M16 20v-7M22 20H2" />,
  target: <><circle cx="12" cy="12" r="8" /><circle cx="12" cy="12" r="3.5" /></>,
  link: <path d="M10 14a4 4 0 005.7 0l3-3a4 4 0 00-5.7-5.7l-1 1M14 10a4 4 0 00-5.7 0l-3 3a4 4 0 005.7 5.7l1-1" />,
  spark: <path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3zM19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16z" />,
  shield: <path d="M12 3l8 3v6c0 4.5-3.4 7.7-8 9-4.6-1.3-8-4.5-8-9V6l8-3zM8.5 12l2.5 2.5 4.5-5" />,
};

export function Icon({ name, className = "size-5" }: { name: IconName; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"
      className={className} aria-hidden>
      {PATHS[name]}
    </svg>
  );
}

const reduced = () => typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/** Types text out letter by letter. The full text is always in the page for screen readers. */
export function Typewriter({ text, speed = 14, delay = 0, className = "" }: { text: string; speed?: number; delay?: number; className?: string }) {
  const [shown, setShown] = useState(reduced() ? text.length : 0);
  useEffect(() => {
    if (reduced()) { setShown(text.length); return; }
    setShown(0);
    let timer = 0;
    const start = window.setTimeout(() => {
      timer = window.setInterval(() => setShown((n) => (n >= text.length ? (window.clearInterval(timer), n) : n + 1)), speed);
    }, delay);
    return () => { window.clearTimeout(start); window.clearInterval(timer); };
  }, [text, speed, delay]);
  const typing = shown < text.length;
  return (
    <span className={className}>
      <span className="sr-only">{text}</span>
      <span aria-hidden className={typing ? "caret" : ""}>
        {text.slice(0, shown)}<span className="invisible">{text.slice(shown)}</span>
      </span>
    </span>
  );
}

/** A threshold or formula, shown where it is applied. Opens to explain it. */
export function Formula({ label, children }: { label: string; children: ReactNode }) {
  return (
    <details className="group inline-block align-top text-sm">
      <summary className="cursor-pointer list-none rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 font-medium text-indigo-800 transition hover:bg-indigo-100">
        {label}
      </summary>
      <div className="fade mt-2 max-w-sm rounded-xl border border-indigo-200 bg-white p-3 leading-relaxed shadow-lg shadow-indigo-100">{children}</div>
    </details>
  );
}

export function Button({ children, onClick, disabled, quiet, type = "button", pressed }: {
  children: ReactNode; onClick?: () => void; disabled?: boolean; quiet?: boolean;
  type?: "button" | "submit"; pressed?: boolean;
}) {
  const tone = quiet && !pressed
    ? "border border-slate-200 bg-white text-slate-800 hover:border-indigo-300 hover:bg-indigo-50"
    : "bg-gradient-to-r from-indigo-600 to-violet-600 text-white shadow-md shadow-indigo-300/50 hover:from-indigo-500 hover:to-violet-500";
  return (
    <button type={type} onClick={onClick} disabled={disabled} aria-pressed={pressed}
      className={`rounded-xl px-4 py-2 text-sm font-semibold transition active:translate-y-px disabled:cursor-not-allowed disabled:opacity-40 disabled:shadow-none ${tone}`}>
      {children}
    </button>
  );
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`rounded-2xl border border-line bg-white p-5 shadow-sm shadow-indigo-100/60 ${className}`}>{children}</div>;
}

export function Empty({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="rise rounded-2xl border-2 border-dashed border-indigo-200 bg-white/60 p-10 text-center">
      <span className="mx-auto grid size-12 place-items-center rounded-2xl bg-indigo-100 text-indigo-600"><Icon name="spark" /></span>
      <h2 className="mt-3 text-lg font-semibold">{title}</h2>
      <div className="mx-auto mt-1 max-w-prose text-mute">{children}</div>
    </div>
  );
}

export function download(name: string, text: string, type: string) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([text], { type }));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 0);
}
