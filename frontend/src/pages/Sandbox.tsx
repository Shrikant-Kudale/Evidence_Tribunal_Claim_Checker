import { useEffect, useState } from "react";
import { ResultView } from "../components/Result";
import { Button, Card, VERDICT } from "../components/ui";
import { api } from "../services/api";
import type { CheckResult, Fault, Scenario } from "../types/api";

const FAULTS: [Fault, string, string][] = [
  ["reprints", "Add three reprints", "Copies of one article on new domains should not add weight."],
  ["conflict", "Add a strong dissent", "A strong source takes the other side."],
  ["weak_only", "Remove strong sources", "Confidence should drop."],
  ["fake_quote", "Invent quotes", "The model quotes words the strong source never wrote."],
  ["bad_json", "Break the model reply", "Unreadable output must not become a verdict."],
  ["search_timeout", "Time out the search", "An outage must not read as a result."],
];

export default function Sandbox({ scenarios, onResult, onTrace }: {
  scenarios: Scenario[]; onResult: (r: CheckResult) => void; onTrace: () => void;
}) {
  const [chosen, setChosen] = useState("bridge");
  const [faults, setFaults] = useState<Fault[]>([]);
  const [run, setRun] = useState<{ base: CheckResult; now: CheckResult } | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let stale = false;
    Promise.all([api.sandbox(chosen, []), api.sandbox(chosen, faults)])
      .then(([base, now]) => { if (!stale) { setRun({ base, now }); setError(""); } })
      .catch((e: Error) => { if (!stale) { setRun(null); setError(e.message); } });
    return () => { stale = true; };
  }, [chosen, faults]);

  const toggle = (f: Fault) => setFaults((all) => (all.includes(f) ? all.filter((x) => x !== f) : [...all, f]));
  const scenario = scenarios.find((s) => s.id === chosen);

  return (
    <div className="grid gap-6 lg:grid-cols-[20rem_1fr]">
      <aside className="space-y-4 lg:sticky lg:top-6 lg:self-start">
        <Card>
          <label htmlFor="scenario" className="font-semibold">Case</label>
          <select id="scenario" value={chosen} onChange={(e) => setChosen(e.target.value)} className="mt-1 w-full rounded-xl border border-indigo-200 bg-indigo-50 p-2.5 font-medium">
            {scenarios.map((s) => <option key={s.id} value={s.id}>{s.title}</option>)}
          </select>
          {scenario && <p className="mt-2 text-sm text-mute">{scenario.teaches}</p>}
        </Card>
        <Card>
          <fieldset>
            <legend className="font-semibold">Break something</legend>
            {FAULTS.map(([id, label, help]) => (
              <label key={id} className={`mt-2 flex cursor-pointer gap-2 rounded-xl border p-2.5 transition ${faults.includes(id) ? "border-rose-300 bg-rose-50" : "border-line bg-white hover:bg-slate-50"}`}>
                <input type="checkbox" checked={faults.includes(id)} onChange={() => toggle(id)} className="mt-1 accent-rose-600" />
                <span><span className="block text-sm font-semibold">{label}</span><span className="block text-xs text-mute">{help}</span></span>
              </label>
            ))}
          </fieldset>
          <div className="mt-3"><Button quiet disabled={!faults.length} onClick={() => setFaults([])}>Remove all faults</Button></div>
        </Card>
      </aside>
      <div className="min-w-0">
        {error && <p role="alert" className="rounded-2xl border border-rose-200 bg-rose-50 p-4 text-rose-800">{error} Without the server, only one fault at a time can be shown.</p>}
        {run && (
          <>
            {faults.length > 0 && (
              <p className="rise mb-4 flex flex-wrap items-center gap-2 rounded-2xl border border-line bg-white p-4 shadow-sm">
                <span>Without faults</span>
                <span className={`rounded-full px-3 py-1 text-sm font-bold ${VERDICT[run.base.verdict].chip}`}>{VERDICT[run.base.verdict].label}</span>
                <span className="text-mute">({run.base.confidence})</span>
                <span aria-hidden className="mx-1 text-xl text-indigo-400">→</span>
                <span>With faults</span>
                <span className={`rounded-full px-3 py-1 text-sm font-bold ${VERDICT[run.now.verdict].chip}`}>{VERDICT[run.now.verdict].label}</span>
                <span className="text-mute">({run.now.confidence})</span>
              </p>
            )}
            <ResultView compact result={run.now} onTrace={() => { onResult(run.now); onTrace(); }} />
          </>
        )}
      </div>
    </div>
  );
}
