import { useEffect, useState } from "react";
import type { Cluster, CheckResult, Evidence, SubClaim } from "../types/api";
import { CONFIDENCE, Icon, Typewriter, VERDICT } from "./ui";

const reduced = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/** The sentence the source relies on: the highlighter runs across it while it types in. */
function Quoted({ item, order }: { item: Evidence; order: number }) {
  const { text } = item.passage;
  const at = item.quote ? text.toLowerCase().indexOf(item.quote.toLowerCase()) : -1;
  const quote = at < 0 ? "" : text.slice(at, at + item.quote.length);
  const [shown, setShown] = useState(reduced() ? quote.length : 0);
  useEffect(() => {
    if (!quote || reduced()) { setShown(quote.length); return; }
    setShown(0);
    let timer = 0;
    const start = window.setTimeout(() => {
      timer = window.setInterval(() => setShown((n) => (n >= quote.length ? (window.clearInterval(timer), n) : n + 2)), 16);
    }, 500 + order * 380);
    return () => { window.clearTimeout(start); window.clearInterval(timer); };
  }, [quote, order]);
  if (!quote) return <>{text}</>;
  return (
    <>
      {text.slice(0, at)}
      <mark className="hl" style={{ ["--d" as string]: `${0.5 + order * 0.38}s` }}>
        <span className="sr-only">{quote}</span>
        <span aria-hidden>{quote.slice(0, shown)}<span className="invisible">{quote.slice(shown)}</span></span>
      </mark>
      {text.slice(at + quote.length)}
    </>
  );
}

function safeUrl(url: string) {
  return /^https?:\/\//i.test(url) ? url : undefined;
}

const STANCE = {
  supports: { edge: "border-l-emerald-500", tint: "bg-emerald-50/60", chip: "bg-emerald-100 text-emerald-800", word: "Backs the claim", dot: "bg-emerald-500" },
  refutes: { edge: "border-l-rose-500", tint: "bg-rose-50/60", chip: "bg-rose-100 text-rose-800", word: "Disputes the claim", dot: "bg-rose-500" },
  neutral: { edge: "border-l-slate-300", tint: "bg-slate-50", chip: "bg-slate-200 text-slate-700", word: "Takes no side", dot: "bg-slate-400" },
} as const;

/** One independent source. Copies of the same text are stacked behind it. */
function Slip({ cluster, evidence, order, illustrative }: {
  cluster: Cluster; evidence: Evidence[]; order: number; illustrative: boolean;
}) {
  const lead = evidence.find((e) => e.stance !== "neutral") ?? evidence[0];
  const copies = evidence.length - 1;
  const look = STANCE[cluster.stance];
  return (
    <li className="settle relative" style={{ animationDelay: `${order * 220}ms`, marginBottom: copies ? 18 : 0 }}>
      {copies > 1 && <span aria-hidden className="absolute inset-0 translate-x-3 translate-y-3 rounded-2xl border border-line bg-white" />}
      {copies > 0 && <span aria-hidden className="absolute inset-0 translate-x-1.5 translate-y-1.5 rounded-2xl border border-line bg-white" />}
      <article className={`relative rounded-2xl border border-line border-l-4 p-4 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md ${look.edge} ${look.tint}`}>
        <header className="flex flex-wrap items-center justify-between gap-2 text-sm">
          <div className="flex min-w-0 items-center gap-2">
            <span aria-hidden className="grid size-7 shrink-0 place-items-center rounded-lg bg-white text-xs font-bold uppercase text-indigo-700 shadow-sm ring-1 ring-line">
              {lead.domain.replace(/^www\./, "")[0]}
            </span>
            {illustrative
              ? <span className="truncate font-semibold">{lead.domain}</span>
              : <a className="truncate font-semibold text-indigo-800 underline decoration-indigo-300 underline-offset-2 hover:decoration-indigo-600" href={safeUrl(lead.passage.url)} target="_blank" rel="noopener noreferrer">{lead.domain}</a>}
          </div>
          <div className="flex shrink-0 items-center gap-1.5">
            {cluster.strong && <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-800"><Icon name="shield" className="size-3.5" />Strong source</span>}
            <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${look.chip}`}>{look.word}</span>
          </div>
        </header>
        <p className="mt-2 text-sm font-semibold">{lead.passage.title}</p>
        <p className="mt-2 break-words font-serif text-[15px] leading-relaxed text-slate-800"><Quoted item={lead} order={order} /></p>
        {lead.quote_rejected && <p className="mt-2 rounded-lg bg-amber-100 px-2 py-1 text-sm text-amber-900">The model's quote was not in this text, so its label was ignored.</p>}
        {cluster.mixed && <p className="mt-2 rounded-lg bg-amber-100 px-2 py-1 text-sm text-amber-900">This source says both things, so it counts for neither side.</p>}
        {copies > 0 && (
          <details className="mt-3 rounded-lg bg-white/80 px-3 py-2 text-sm ring-1 ring-line">
            <summary className="flex cursor-pointer items-center gap-2 font-medium text-indigo-800">
              <Icon name="layers" className="size-4" />Counted once: {copies} more {copies === 1 ? "page" : "pages"} from the same source
            </summary>
            <ul className="mt-2 space-y-1 text-mute">
              {evidence.filter((e) => e !== lead).map((e) => <li key={e.passage.id} className="break-all">{e.domain}: {e.passage.title}</li>)}
            </ul>
          </details>
        )}
      </article>
    </li>
  );
}

/** The balance: independent sources against on the left, for on the right. */
export function Balance({ part, illustrative }: { part: SubClaim; illustrative: boolean }) {
  const members = (c: Cluster) => part.evidence.filter((e) => e.cluster === c.id);
  const side = (stance: Cluster["stance"]) => part.clusters.filter((c) => c.stance === stance);
  const against = side("refutes"), forIt = side("supports"), neither = side("neutral");
  const tilt = Math.max(-5, Math.min(5, (forIt.length - against.length) * 2.5));
  const column = (title: string, tone: string, head: string, list: Cluster[]) => (
    <div className={`rounded-2xl p-3 ${head}`}>
      <h4 className={`mb-3 flex items-center justify-between rounded-xl bg-white px-3 py-2 font-semibold shadow-sm ${tone}`}>
        <span>{title}</span>
        <span className="text-sm">{list.length} independent {list.length === 1 ? "source" : "sources"}</span>
      </h4>
      <ul className="flex flex-col gap-3">
        {list.map((c, i) => <Slip key={c.id} cluster={c} evidence={members(c)} order={i} illustrative={illustrative} />)}
      </ul>
      {!list.length && <p className="rounded-xl border border-dashed border-slate-300 bg-white/70 p-4 text-sm text-mute">Nothing on this side.</p>}
    </div>
  );
  return (
    <div>
      <svg viewBox="0 -30 600 104" className="mx-auto my-1 h-24 w-full max-w-3xl" role="img"
        aria-label={`${against.length} independent sources against, ${forIt.length} for`}>
        <defs>
          <linearGradient id="beam" x1="0" x2="1"><stop offset="0" stopColor="#e11d48" /><stop offset=".5" stopColor="#6366f1" /><stop offset="1" stopColor="#059669" /></linearGradient>
        </defs>
        <path d="M300 22 L282 66 H318 Z" fill="#312e81" />
        <g style={{ transform: `rotate(${tilt}deg)`, transformOrigin: "300px 20px", transition: "transform .9s cubic-bezier(.3,1.4,.5,1)" }}>
          <rect x="60" y="17" width="480" height="6" rx="3" fill="url(#beam)" />
          <circle cx="66" cy="20" r="15" fill="#e11d48" /><text x="66" y="25.5" textAnchor="middle" fontSize="16" fontWeight="800" fill="#fff">{against.length}</text>
          <circle cx="534" cy="20" r="15" fill="#059669" /><text x="534" y="25.5" textAnchor="middle" fontSize="16" fontWeight="800" fill="#fff">{forIt.length}</text>
        </g>
      </svg>
      <div className="grid gap-4 lg:grid-cols-2">
        {column("Against", "text-rose-700", "bg-rose-50/70", against)}
        {column("For", "text-emerald-700", "bg-emerald-50/70", forIt)}
      </div>
      {neither.length > 0 && (
        <details className="mt-4 rounded-2xl bg-slate-100 p-3">
          <summary className="cursor-pointer text-sm font-semibold text-slate-700">{neither.length} {neither.length === 1 ? "source takes" : "sources take"} no side</summary>
          <ul className="mt-3 grid gap-3 xl:grid-cols-2">
            {neither.map((c, i) => <Slip key={c.id} cluster={c} evidence={members(c)} order={i} illustrative={illustrative} />)}
          </ul>
        </details>
      )}
    </div>
  );
}

function Stat({ value, label, tone }: { value: number; label: string; tone: string }) {
  return (
    <div className="rounded-xl bg-white/80 p-3 text-center ring-1 ring-black/5">
      <div className={`text-2xl font-extrabold ${tone}`}>{value}</div>
      <div className="text-xs leading-tight text-mute">{label}</div>
    </div>
  );
}

export function ResultView({ result, onTrace, compact = false }: { result: CheckResult; onTrace?: () => void; compact?: boolean }) {
  const v = VERDICT[result.verdict];
  const parts = result.subclaims.filter((p) => !p.error);
  const count = (stance: Cluster["stance"]) => parts.reduce((n, p) => n + p.clusters.filter((c) => c.stance === stance).length, 0);
  const merged = parts.reduce((n, p) => n + Math.max(0, p.evidence.length - p.clusters.length), 0);
  const level = result.verdict === "could_not_check" ? 0 : CONFIDENCE[result.confidence].level;
  return (
    <section key={result.id} className="fade" aria-live="polite">
      {result.illustrative && (
        <p className="mb-4 flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2 text-sm font-medium text-amber-900">
          <Icon name="flask" className="size-4" />Illustrative example. The sources, places and people are invented.
        </p>
      )}
      <div className={compact ? "space-y-6" : "grid items-start gap-6 xl:grid-cols-[25rem_1fr]"}>
        <aside className={`pop overflow-hidden rounded-3xl border ${v.ring} ${v.soft} shadow-lg shadow-indigo-100 ${compact ? "" : "xl:sticky xl:top-6"}`}>
          <div className={`h-2 bg-gradient-to-r ${v.gradient}`} />
          <div className="p-6">
            <div className="flex items-center gap-3">
              <span className={`grid size-12 place-items-center rounded-2xl text-white shadow-md ${v.solid}`}><Icon name={v.icon} className="size-6" /></span>
              <span className="text-sm font-semibold text-mute">Verdict</span>
            </div>
            <h2 className={`wide mt-3 text-4xl font-extrabold tracking-tight 2xl:text-5xl ${v.color}`}>{v.label}</h2>
            {result.verdict !== "could_not_check" && (
              <div className="mt-4">
                <div className="flex items-center justify-between text-sm font-semibold">
                  <span>{result.confidence[0].toUpperCase() + result.confidence.slice(1)} confidence</span>
                </div>
                <div className="mt-1.5 grid grid-cols-3 gap-1.5" role="img" aria-label={`${result.confidence} confidence`}>
                  {[1, 2, 3].map((i) => (
                    <span key={i} className={`h-2.5 rounded-full transition-all duration-700 ${i <= level ? CONFIDENCE[result.confidence].color : "bg-slate-200"}`}
                      style={{ transitionDelay: `${i * 160}ms` }} />
                  ))}
                </div>
              </div>
            )}
            <p className="mt-4 leading-relaxed text-slate-800"><Typewriter key={result.id} text={result.reason} delay={250} /></p>
            {result.cached && <p className="mt-2 text-sm text-mute">Served from the 6-hour cache, so it used no quota.</p>}
            {result.notes.map((n) => <p key={n} className="mt-2 rounded-lg bg-amber-100 px-3 py-1.5 text-sm text-amber-900">{n}</p>)}
            <div className="mt-5 grid grid-cols-2 gap-2 sm:grid-cols-4 xl:grid-cols-2 2xl:grid-cols-4">
              <Stat value={count("supports")} label="independent sources for" tone="text-emerald-700" />
              <Stat value={count("refutes")} label="independent sources against" tone="text-rose-700" />
              <Stat value={merged} label="copies counted once" tone="text-indigo-700" />
              <Stat value={result.subclaims.length} label={result.subclaims.length === 1 ? "statement checked" : "statements checked"} tone="text-slate-700" />
            </div>
            {onTrace && (
              <button onClick={onTrace} className="mt-5 inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2 text-sm font-semibold text-indigo-700 shadow-sm ring-1 ring-indigo-200 transition hover:bg-indigo-50">
                <Icon name="trace" className="size-4" />Show how this was decided
              </button>
            )}
          </div>
        </aside>
        <div className="space-y-6">
          {result.subclaims.map((part, i) => {
            const pv = VERDICT[part.ruling.verdict];
            return (
              <article key={i} className="rise rounded-3xl border border-line bg-white p-5 shadow-sm shadow-indigo-100/60 sm:p-6" style={{ animationDelay: `${i * 120}ms` }}>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    {result.subclaims.length > 1 && <p className="text-sm font-semibold text-indigo-700">Statement {i + 1} of {result.subclaims.length}</p>}
                    <h3 className="max-w-3xl font-serif text-xl leading-snug">{part.text}</h3>
                  </div>
                  <span className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-sm font-semibold ${pv.chip}`}>
                    <Icon name={pv.icon} className="size-4" />{pv.label}
                  </span>
                </div>
                {part.error
                  ? <p className="mt-3 rounded-xl bg-amber-100 px-3 py-2 text-amber-900">{part.error}</p>
                  : <Balance part={part} illustrative={result.illustrative} />}
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
}
