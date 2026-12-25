import { useEffect, useRef, useState, type FormEvent } from "react";
import { ResultView } from "../components/Result";
import { Icon, VERDICT, type IconName } from "../components/ui";
import { api } from "../services/api";
import type { CheckResult, Config, Health, Scenario } from "../types/api";

const SHORT = ["Split", "Search", "Read", "Merge", "Weigh"];
const PHASES = [
  "Splitting the claim into checkable statements",
  "Searching the web for different sources",
  "Reading each page and picking out the key sentence",
  "Merging copies so each source counts once",
  "Weighing the independent sources",
];

function Working() {
  const [phase, setPhase] = useState(0);
  useEffect(() => {
    const timer = window.setInterval(() => setPhase((n) => Math.min(n + 1, PHASES.length - 1)), 4500);
    return () => window.clearInterval(timer);
  }, []);
  return (
    <div role="status" className="rise overflow-hidden rounded-3xl border border-indigo-200 bg-white p-6 shadow-lg shadow-indigo-100">
      <div className="flex items-center gap-3">
        <span className="size-5 animate-spin rounded-full border-[3px] border-indigo-200 border-t-indigo-600" />
        <p className="text-lg font-semibold">{PHASES[phase]}…</p>
      </div>
      <div className="relative mt-4 h-2 overflow-hidden rounded-full bg-indigo-100">
        <div className="bar-run relative h-full overflow-hidden rounded-full bg-gradient-to-r from-indigo-500 to-violet-500 transition-all duration-1000" style={{ width: `${20 + phase * 20}%` }} />
      </div>
      <ol className="mt-4 flex flex-wrap gap-2 text-sm">
        {PHASES.map((p, i) => (
          <li key={p} className={`rounded-full px-3 py-1 transition ${i < phase ? "bg-emerald-100 text-emerald-800" : i === phase ? "bg-indigo-100 font-semibold text-indigo-800" : "bg-slate-100 text-slate-500"}`}>
            {i < phase ? "✓ " : ""}{SHORT[i]}
          </li>
        ))}
      </ol>
      <div className="mt-6 grid gap-4 md:grid-cols-2">
        <div className="skeleton h-40 rounded-2xl" /><div className="skeleton h-40 rounded-2xl" />
      </div>
    </div>
  );
}

const STEPS: [IconName, string, string, string][] = [
  ["split", "Split", "A long claim is cut into up to 3 statements that can each be checked.", "from-indigo-500 to-violet-500"],
  ["search", "Search", "The live web is searched for pages from different sites.", "from-sky-500 to-cyan-500"],
  ["spark", "Read", "An AI labels each page for or against and must quote the exact sentence. A made-up quote is thrown out.", "from-fuchsia-500 to-pink-500"],
  ["layers", "Count", "Copies of the same text count once. It takes two independent sources to decide.", "from-amber-500 to-orange-500"],
];

function HowItWorks() {
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {STEPS.map(([icon, title, text, gradient], i) => (
          <div key={title} className="rise rounded-2xl border border-line bg-white p-5 shadow-sm shadow-indigo-100/60" style={{ animationDelay: `${i * 90}ms` }}>
            <span className={`grid size-11 place-items-center rounded-xl bg-gradient-to-br text-white shadow-md ${gradient}`}><Icon name={icon} /></span>
            <h3 className="mt-3 text-lg font-bold">{title}</h3>
            <p className="mt-1 text-sm leading-relaxed text-mute">{text}</p>
          </div>
        ))}
      </div>
      <div>
        <h3 className="mb-3 font-semibold">The four possible answers</h3>
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {(["supported", "contradicted", "disputed", "not_enough_evidence"] as const).map((k, i) => {
            const v = VERDICT[k];
            return (
              <div key={k} className={`rise rounded-2xl border p-4 ${v.ring} ${v.soft}`} style={{ animationDelay: `${300 + i * 90}ms` }}>
                <span className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-sm font-bold ${v.chip}`}><Icon name={v.icon} className="size-4" />{v.label}</span>
                <p className="mt-2 text-sm leading-relaxed text-slate-700">{v.meaning}</p>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

export default function Check({ health, problem, onRecheck, config, scenarios, result, onResult, onTrace }: {
  health: Health | null; problem: string; onRecheck: () => Promise<Health | null>;
  config: Config | null; scenarios: Scenario[]; result: CheckResult | null;
  onResult: (r: CheckResult) => void; onTrace: () => void;
}) {
  const [claim, setClaim] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const limits = config?.thresholds.limits ?? { claim_min_chars: 12, claim_max_chars: 1000 };

  async function act(work: () => Promise<CheckResult>) {
    setBusy(true);
    setError("");
    try {
      onResult(await work());
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void act(async () => {
      // Never trust an old "offline" reading: ask the server again, then send the claim.
      if (health?.live_checks !== true) await onRecheck();
      return api.check(claim);
    });
  }

  const compact = busy || result !== null;
  const resultTop = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (result) window.setTimeout(() => resultTop.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 120);
  }, [result?.id]);
  const ready = claim.trim().length >= limits.claim_min_chars;
  return (
    <div className="space-y-8">
      <section className={`relative overflow-hidden rounded-3xl bg-gradient-to-br from-navy via-indigo-900 to-violet-800 text-white shadow-xl shadow-indigo-300/40 transition-all duration-500 ${compact ? "p-5" : "p-6 sm:p-8"}`}>
        <div aria-hidden className="orb -right-10 -top-16 size-72 bg-fuchsia-500" />
        <div aria-hidden className="orb -bottom-24 left-1/3 size-72 bg-cyan-500" style={{ animationDelay: "-6s" }} />
        <div className={`relative grid ${compact ? "gap-4 xl:grid-cols-[1.6fr_1fr]" : "gap-8 2xl:grid-cols-[1.7fr_1fr]"}`}>
          <form onSubmit={submit}>
            <label htmlFor="claim" className={`wide block font-extrabold ${compact ? "text-lg" : "text-2xl sm:text-3xl"}`}>Is it true? Check any claim.</label>
            {!compact && <p className="mt-1 text-indigo-200">Paste a claim or a short news snippet. You will see who agrees, who does not, and which sources are really independent.</p>}
            <textarea id="claim" value={claim} onChange={(e) => setClaim(e.target.value)} rows={compact ? 2 : 4}
              maxLength={limits.claim_max_chars} placeholder="For example: The Great Wall of China is visible from space with the naked eye."
              className="mt-3 w-full resize-y rounded-2xl border-2 border-transparent bg-white/95 p-4 font-serif text-xl leading-relaxed text-ink shadow-inner placeholder:text-slate-400 focus:border-amber-300 focus:outline-none sm:text-2xl" />
            <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
              <p className="text-sm text-indigo-200">
                <span className={claim.length > limits.claim_max_chars * 0.9 ? "font-bold text-amber-300" : ""}>{claim.length}</span> of {limits.claim_max_chars} characters. Best with one claim; long text is cut into at most 3 statements. Do not paste private information.
              </p>
              <button type="submit" disabled={busy || !ready}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-amber-300 to-orange-400 px-6 py-3 font-bold text-navy shadow-lg shadow-orange-900/30 transition hover:brightness-110 active:translate-y-px disabled:cursor-not-allowed disabled:opacity-50">
                <Icon name="search" className="size-5" />{busy ? "Checking sources…" : "Check claim"}
              </button>
            </div>
            {health === null && (
              <p role="status" className="mt-3 rounded-xl bg-amber-100 px-4 py-2 text-sm text-amber-900">
                Could not reach the checker: {problem}. The examples still work. Press Check claim to try again.
              </p>
            )}
            {health && !health.live_checks && (
              <p role="status" className="mt-3 rounded-xl bg-amber-100 px-4 py-2 text-sm text-amber-900">
                This deployment is missing {[!health.language_model_key && "GROQ_API_KEY", !health.search_key && "EXA_API_KEY"].filter(Boolean).join(" and ")}. Add it in Vercel, then redeploy.
              </p>
            )}
          </form>
          <div className={compact ? "xl:pt-7" : ""}>
            <h2 className="flex items-center gap-2 font-semibold"><Icon name="flask" className="size-5 text-amber-300" />Or try an invented example <span className="text-sm font-normal text-indigo-200">(uses no quota)</span></h2>
            <div className={`mt-3 grid gap-2 sm:grid-cols-2 ${compact ? "" : "2xl:grid-cols-1"}`}>
              {scenarios.map((s) => (
                <button key={s.id} disabled={busy} onClick={() => { setClaim(""); void act(() => api.sandbox(s.id, [])); }}
                  className="group rounded-xl bg-white/10 p-3 text-left ring-1 ring-white/15 transition hover:-translate-y-0.5 hover:bg-white/20 disabled:opacity-50">
                  <span className="block text-sm font-bold">{s.title}</span>
                  {!compact && <span className="mt-0.5 block text-xs leading-snug text-indigo-200">{s.claim}</span>}
                </button>
              ))}
            </div>
          </div>
        </div>
      </section>
      {error && <p role="alert" className="rounded-2xl border border-rose-200 bg-rose-50 p-4 font-medium text-rose-800">{error}</p>}
      <div ref={resultTop} className="scroll-mt-4" />
      {busy
        ? <Working />
        : result
          ? <ResultView result={result} onTrace={onTrace} />
          : <HowItWorks />}
    </div>
  );
}
