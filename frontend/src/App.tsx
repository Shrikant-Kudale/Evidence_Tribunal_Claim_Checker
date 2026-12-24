import { useEffect, useState } from "react";
import AccuracyTest from "./pages/AccuracyTest";
import Benchmarks from "./pages/Benchmarks";
import Check from "./pages/Check";
import Explorer from "./pages/Explorer";
import Sandbox from "./pages/Sandbox";
import Trace from "./pages/Trace";
import { api } from "./services/api";
import { browserHistory } from "./services/history";
import { Icon } from "./components/ui";
import type { CheckResult, Config, Health, Scenario } from "./types/api";

const TABS = [
  ["check", "Check a claim", "search", "Paste a claim and see which independent sources back it or dispute it."],
  ["trace", "How it decided", "trace", "Every label, quote check and rule behind the last verdict."],
  ["sandbox", "Fault sandbox", "flask", "Break the sources on purpose and watch the verdict react."],
  ["explorer", "History", "history", "Claims you have checked before."],
  ["benchmarks", "Benchmarks", "chart", "How the decision rules score against simpler approaches."],
  ["accuracy", "Accuracy test", "target", "Run the live checker on real claims that fact-checkers already judged."],
] as const;
type Tab = (typeof TABS)[number][0];
const fromHash = (): Tab => TABS.find(([id]) => `#${id}` === window.location.hash)?.[0] ?? "check";

function status(health: Health | null | undefined, problem: string) {
  if (health === undefined) return { text: "Connecting…", dot: "bg-slate-400", live: false };
  if (health === null) return { text: `Server not reachable: ${problem}`, dot: "bg-rose-400", live: false };
  return health.live_checks
    ? { text: "Live checks ready", dot: "bg-emerald-400", live: true }
    : { text: `Keys missing: ${[!health.language_model_key && "GROQ_API_KEY", !health.search_key && "EXA_API_KEY"].filter(Boolean).join(" and ")}`, dot: "bg-amber-400", live: false };
}

export default function App() {
  const [tab, setTab] = useState<Tab>(fromHash);
  const [health, setHealth] = useState<Health | null>();
  const [problem, setProblem] = useState("");
  const [config, setConfig] = useState<Config | null>(null);
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [result, setResult] = useState<CheckResult | null>(null);

  useEffect(() => {
    void recheck();
    void api.config().then(setConfig);
    void api.scenarios().then(setScenarios);
    const sync = () => setTab(fromHash());
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);

  async function recheck() {
    setHealth(undefined);
    const { health: found, problem: why } = await api.health();
    setHealth(found);
    setProblem(why);
    return found;
  }

  const go = (next: Tab) => { window.location.hash = next; setTab(next); };

  function receive(next: CheckResult) {
    setResult(next);
    const worthKeeping = !next.illustrative && next.verdict !== "could_not_check";
    if (worthKeeping && health?.history === "browser") void browserHistory.save(next);
  }

  const pill = status(health, problem);
  const current = TABS.find(([id]) => id === tab)!;
  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[17.5rem_1fr]">
      <aside className="relative overflow-hidden bg-gradient-to-b from-navy via-indigo-950 to-indigo-900 text-white lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col">
        <div aria-hidden className="orb -left-10 -top-10 size-48 bg-indigo-500" />
        <div className="relative flex items-center gap-3 px-5 py-4 lg:py-7">
          <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-amber-300 to-orange-400 text-navy shadow-lg shadow-orange-900/30"><Icon name="scale" className="size-6" /></span>
          <div>
            <h1 className="wide text-lg font-extrabold leading-tight">Evidence Tribunal</h1>
            <p className="text-xs text-indigo-200">Counts independent sources, not copies.</p>
          </div>
        </div>
        <nav aria-label="Sections" className="relative flex gap-1 overflow-x-auto px-3 pb-3 lg:flex-1 lg:flex-col lg:gap-1.5 lg:overflow-visible lg:px-4 lg:pb-0">
          {TABS.map(([id, label, icon]) => (
            <button key={id} onClick={() => go(id)} aria-current={tab === id ? "page" : undefined}
              className={`flex shrink-0 items-center gap-3 rounded-xl px-4 py-2.5 text-left text-sm font-semibold transition ${
                tab === id ? "bg-white text-indigo-900 shadow-lg shadow-black/20" : "text-indigo-100 hover:bg-white/10"}`}>
              <Icon name={icon} className={`size-5 ${tab === id ? "text-indigo-600" : "text-indigo-300"}`} />{label}
            </button>
          ))}
        </nav>
        <div className="relative hidden p-4 lg:block">
          <div role="status" className="flex items-start gap-3 rounded-xl bg-white/10 px-4 py-3 text-sm ring-1 ring-white/10">
            <span className={`relative mt-1 size-2.5 shrink-0 rounded-full ${pill.dot} ${pill.live ? "ping-soft" : ""}`} />
            <span className="break-words">{pill.text}</span>
          </div>
        </div>
      </aside>
      <div className="min-w-0">
        <div className="mx-auto w-full max-w-[1800px] px-4 pb-16 pt-6 sm:px-8 lg:pt-8">
          <header className="mb-6 flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="wide text-2xl font-extrabold tracking-tight sm:text-3xl">{current[1]}</h2>
              <p className="mt-1 max-w-2xl text-mute">{current[3]}</p>
            </div>
            <span role="status" className="inline-flex items-center gap-2 rounded-full border border-line bg-white px-3 py-1 text-sm font-medium shadow-sm lg:hidden">
              <span aria-hidden className={`size-2.5 rounded-full ${pill.dot}`} />{pill.text}
            </span>
          </header>
          <main key={tab} className="fade">
            {tab === "check" && <Check health={health ?? null} problem={problem} onRecheck={recheck} config={config} scenarios={scenarios} result={result} onResult={receive} onTrace={() => go("trace")} />}
            {tab === "trace" && <Trace result={result} config={config} onCheck={() => go("check")} />}
            {tab === "sandbox" && <Sandbox scenarios={scenarios} onResult={setResult} onTrace={() => go("trace")} />}
            {tab === "explorer" && <Explorer health={health ?? null} onOpen={(r) => { setResult(r); go("trace"); }} />}
            {tab === "benchmarks" && <Benchmarks />}
            {tab === "accuracy" && <AccuracyTest health={health ?? null} />}
          </main>
        </div>
      </div>
    </div>
  );
}
