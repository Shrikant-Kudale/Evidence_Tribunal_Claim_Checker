import { useEffect, useRef, useState } from "react";
import { Card, download, Icon, VERDICT } from "../components/ui";
import { api } from "../services/api";
import type { EvalClaim, EvalRun, Health, Verdict } from "../types/api";

const STORE = "tribunal.eval.v3";
const PAUSE_MS = 30000; // Groq's free plan allows 8,000 tokens a minute
const CLASSES: Verdict[] = ["supported", "contradicted", "disputed", "not_enough_evidence"];
const TOTAL = 20;

function saved(): Record<number, EvalRun> {
  try { return JSON.parse(localStorage.getItem(STORE) ?? "{}"); } catch { return {}; }
}

export default function AccuracyTest({ health }: { health: Health | null }) {
  const [runs, setRuns] = useState<Record<number, EvalRun>>(saved);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const stop = useRef(false);
  useEffect(() => () => { stop.current = true; }, []);
  const live = health?.live_checks === true;  // the test needs working keys

  const done = Object.values(runs);
  const right = done.filter((r) => r.result.verdict === r.truth).length;
  const sided = done.filter((r) => r.result.verdict !== "not_enough_evidence");
  const sidedRight = sided.filter((r) => r.result.verdict === r.truth).length;

  async function start() {
    stop.current = false;
    setBusy(true);
    let failures = 0;
    try {
      setMessage("Downloading the test claims…");
      const claims: EvalClaim[] = (await api.evalClaims()).claims;
      const kept = saved();
      const todo = claims.filter((c) => kept[c.index]?.result.claim !== c.claim);
      for (const [position, claim] of todo.entries()) {
        if (stop.current) break;
        setMessage(`Checking claim ${claims.length - todo.length + position + 1} of ${claims.length}: ${claim.claim}`);
        const run = await api.evalRun(claim.index);
        if (run.result.verdict === "could_not_check") {
          if (++failures >= 3) throw new Error(`Three checks failed in a row. ${run.result.reason} Press Start later to resume.`);
        } else {
          failures = 0;
          kept[claim.index] = run;
          try { localStorage.setItem(STORE, JSON.stringify(kept)); } catch { /* private window */ }
          setRuns({ ...kept });
        }
        if (position + 1 < todo.length && !run.result.cached) {
          await new Promise((resolve) => setTimeout(resolve, PAUSE_MS));
        }
      }
      setMessage(stop.current ? "Stopped. Press Start to resume." : "Finished.");
    } catch (e) {
      setMessage((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function reset() {
    try { localStorage.removeItem(STORE); } catch { /* private window */ }
    setRuns({});
    setMessage("");
  }

  const percent = (a: number, b: number) => (b ? `${Math.round((100 * a) / b)}%` : "–");

  return (
    <div className="space-y-6">
      <div className="grid gap-6 xl:grid-cols-[1.4fr_1fr]">
        <div className="rounded-3xl bg-gradient-to-br from-indigo-600 to-violet-700 p-6 text-white shadow-lg shadow-indigo-300/40">
          <h3 className="wide text-xl font-extrabold">How accurate is it on real claims?</h3>
          <p className="mt-2 max-w-2xl leading-relaxed text-indigo-100">
            This runs your live checker on 20 claims that professional fact-checkers have already judged (the AVeriTeC
            set, 5 of each verdict). Fact-checking sites are hidden from the search, so it cannot copy the answer.
          </p>
          <p className="mt-2 text-sm text-indigo-200">
            Takes about 12 minutes with this tab open. Uses about $2 of Exa's monthly credit (or 80 to 240 Tavily credits) and 20 to 40 Groq requests.
            Progress is saved in this browser.
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            <button onClick={() => void start()} disabled={!live || busy}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-amber-300 to-orange-400 px-5 py-2.5 font-bold text-navy shadow-lg shadow-black/20 transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50">
              <Icon name="bolt" className="size-5" />{busy ? "Testing…" : "Start test"}
            </button>
            {busy && <button onClick={() => { stop.current = true; setMessage("Stopping after this claim…"); }} className="rounded-xl bg-white/15 px-4 py-2.5 font-semibold ring-1 ring-white/25 hover:bg-white/25">Stop</button>}
            {!busy && done.length > 0 && (
              <>
                <button onClick={() => download("accuracy-test.json", JSON.stringify(done, null, 2), "application/json")} className="rounded-xl bg-white/15 px-4 py-2.5 font-semibold ring-1 ring-white/25 hover:bg-white/25">Download results</button>
                <button onClick={reset} className="rounded-xl bg-white/15 px-4 py-2.5 font-semibold ring-1 ring-white/25 hover:bg-white/25">Clear results</button>
              </>
            )}
          </div>
          {health && !live && <p className="mt-3 rounded-xl bg-amber-100 px-3 py-2 text-sm text-amber-900">The test needs GROQ_API_KEY and EXA_API_KEY on this deployment.</p>}
        </div>
        <Card>
          <h3 className="font-semibold">Progress</h3>
          <div className="mt-3 h-3 overflow-hidden rounded-full bg-slate-100">
            <div className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-emerald-500 transition-all duration-700" style={{ width: `${(done.length / TOTAL) * 100}%` }} />
          </div>
          <p className="mt-2 text-sm text-mute">{done.length} of {TOTAL} claims checked</p>
          {message && <p role="status" className="mt-3 rounded-xl bg-indigo-50 p-3 text-sm text-indigo-900">{message}</p>}
        </Card>
      </div>
      {done.length > 0 && (
        <>
          <dl className="grid gap-3 sm:grid-cols-2 xl:grid-cols-6">
            <div className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-line"><dt className="text-sm text-mute">Correct</dt><dd className="text-3xl font-extrabold text-indigo-700">{percent(right, done.length)}</dd><dd className="text-sm">{right} of {done.length}</dd></div>
            <div className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-line"><dt className="text-sm text-mute">Correct when it takes a side</dt><dd className="text-3xl font-extrabold text-indigo-700">{percent(sidedRight, sided.length)}</dd><dd className="text-sm">{sidedRight} of {sided.length}</dd></div>
            {CLASSES.map((c) => {
              const rows = done.filter((r) => r.truth === c);
              const v = VERDICT[c];
              return (
                <div key={c} className={`rounded-2xl border p-4 ${v.ring} ${v.soft}`}><dt className="text-sm text-mute">{v.label}</dt>
                  <dd className={`text-3xl font-extrabold ${v.color}`}>{percent(rows.filter((r) => r.result.verdict === c).length, rows.length)}</dd>
                  <dd className="text-sm">of {rows.length}</dd></div>
              );
            })}
          </dl>
          <p className="max-w-prose text-sm text-mute">20 claims is a small sample: the true accuracy could easily be 20 points higher or lower.</p>
          <ul className="grid gap-3 xl:grid-cols-2">
            {done.map((r) => {
              const ok = r.result.verdict === r.truth;
              return (
                <li key={r.index} className={`rise rounded-2xl border border-l-4 bg-white p-4 shadow-sm ${ok ? "border-l-emerald-500" : "border-l-rose-500"}`}>
                  <p className="font-serif">{r.result.claim}</p>
                  <p className="mt-2 flex flex-wrap items-center gap-2 text-sm">
                    <span className={`rounded-full px-2.5 py-0.5 font-bold ${ok ? "bg-emerald-100 text-emerald-800" : "bg-rose-100 text-rose-800"}`}>{ok ? "Right" : "Wrong"}</span>
                    <span>Fact-checkers: <strong>{VERDICT[r.truth].label}</strong></span>
                    <span>This app: <strong>{VERDICT[r.result.verdict].label}</strong></span>
                  </p>
                  <p className="mt-1 text-sm text-mute">{r.result.reason}</p>
                </li>
              );
            })}
          </ul>
        </>
      )}
    </div>
  );
}
