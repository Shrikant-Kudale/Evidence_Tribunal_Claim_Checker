import { useEffect, useState } from "react";
import { Formula } from "../components/ui";
import { api } from "../services/api";
import type { Benchmarks as Data, Scores } from "../types/api";

const pct = (v: number) => `${(v * 100).toFixed(1)}%`;

function Bars({ title, note, systems, metric, highlight }: {
  title: string; note: string; systems: Record<string, Scores>; metric: "accuracy" | "decisive_precision"; highlight: string;
}) {
  return (
    <figure className="rise rounded-2xl border border-line bg-white p-5 shadow-sm shadow-indigo-100/60">
      <figcaption><h3 className="font-semibold">{title}</h3><p className="text-sm text-mute">{note}</p></figcaption>
      <ul className="mt-3 space-y-3">
        {Object.entries(systems).map(([name, s]) => (
          <li key={name} title={metric === "accuracy" ? `95% interval ${pct(s.accuracy_ci95[0])} to ${pct(s.accuracy_ci95[1])}` : `Decisive on ${pct(s.decisive_rate)} of cases`}>
            <div className="flex justify-between gap-2 text-sm"><span>{name}</span><strong>{pct(s[metric])}</strong></div>
            <div className="mt-1 h-3.5 overflow-hidden rounded-full bg-slate-100"><div className={`h-3.5 rounded-full transition-all duration-1000 ${name === highlight ? "bg-gradient-to-r from-indigo-500 to-emerald-500" : "bg-slate-300"}`} style={{ width: pct(s[metric]) }} /></div>
          </li>
        ))}
      </ul>
    </figure>
  );
}

function Table({ systems }: { systems: Record<string, Scores> }) {
  return (
    <div className="overflow-x-auto rounded-2xl border border-line bg-white p-4 shadow-sm shadow-indigo-100/60">
      <table className="w-full min-w-[36rem] text-left text-sm">
        <thead><tr className="bg-indigo-50 text-indigo-900"><th className="rounded-l-lg px-2 py-2">System</th><th>Accuracy</th><th>Macro-F1</th><th>Takes a side</th><th>Right when it does</th>
          <th>Recall: supported</th><th>contradicted</th><th>disputed</th><th className="rounded-r-lg">not enough</th></tr></thead>
        <tbody>
          {Object.entries(systems).map(([name, s]) => (
            <tr key={name} className="border-b border-line odd:bg-slate-50/60">
              <th className="px-2 py-2 pr-2 font-medium">{name}</th><td>{pct(s.accuracy)}</td><td>{s.macro_f1.toFixed(3)}</td>
              <td>{pct(s.decisive_rate)}</td><td>{pct(s.decisive_precision)}</td>
              {["supported", "contradicted", "disputed", "not_enough_evidence"].map((k) => <td key={k}>{pct(s.per_class[k].recall)}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Benchmarks() {
  const [data, setData] = useState<Data | null>(null);
  useEffect(() => { void api.benchmarks().then(setData); }, []);
  if (!data) return <p>Loading results…</p>;
  const { baselines, ablations, latency, sensitivity, averitec_live: live } = data;
  return (
    <div className="space-y-8">
      <section className="rounded-2xl border border-amber-200 bg-amber-50 p-5">
        <h2 className="font-semibold">Real-world accuracy (AVeriTeC)</h2>
        {live
          ? <p className="text-sm">Scored {live.meta.scored} of {live.meta.requested} sampled claims on {live.meta.date}.</p>
          : <p className="max-w-prose text-sm">Not measured yet. To measure it, open the Accuracy test tab on a deployment with your keys.</p>}
        {live && <div className="mt-3"><Table systems={live.systems} /></div>}
      </section>
      <p className="max-w-prose">
        Everything below uses <strong>synthetic cases</strong>. It tests the decision rules under stated assumptions, not how well the
        system checks real claims.
      </p>
      <Formula label="How the scores are computed">
        Accuracy = correct ÷ all. Macro-F1 = mean F1 over the four classes. Takes a side = share answered Supported or Contradicted.
        Intervals are 1,000-round bootstraps.
      </Formula>
      {baselines && (
        <>
          <div className="grid gap-4 lg:grid-cols-2">
            <Bars title="Accuracy" note={`${baselines.meta.cases} cases, four balanced classes`} systems={baselines.systems} metric="accuracy" highlight="Tribunal rules" />
            <Bars title="Right when it takes a side" note="Majority class always takes a side" systems={baselines.systems} metric="decisive_precision" highlight="Tribunal rules" />
          </div>
          <Table systems={baselines.systems} />
        </>
      )}
      {ablations && (
        <div>
          <h2 className="mb-2 text-lg font-bold text-indigo-900">Remove one part at a time</h2>
          <Table systems={ablations.systems} />
          <p className="mt-2 max-w-prose text-sm">
            The rules and cutoffs were chosen on separate synthetic development cases; these scores are on cases not used to choose them.
          </p>
        </div>
      )}
      {sensitivity && (
        <div className="grid gap-4 lg:grid-cols-3">
          {Object.entries(sensitivity.sweeps).map(([name, rows]) => (
            <div key={name} className="rounded-2xl border border-line bg-white p-4 shadow-sm shadow-indigo-100/60">
              <h3 className="font-semibold">{({ containment: "Duplicate overlap cutoff", conflict_ratio: "Dispute cutoff", min_independent: "Sources needed per side" } as Record<string, string>)[name]}</h3>
              <table className="mt-2 w-full text-left text-sm">
                <thead><tr className="border-b border-indigo-200 text-indigo-900"><th>Value</th><th>Accuracy</th><th>Macro-F1</th></tr></thead>
                <tbody>{rows.map((r) => <tr key={r.value}><td>{r.value}</td><td>{pct(r.accuracy)}</td><td>{r.macro_f1.toFixed(3)}</td></tr>)}</tbody>
              </table>
            </div>
          ))}
        </div>
      )}
      {latency && (
        <div className="rounded-2xl border border-line bg-white p-4 shadow-sm shadow-indigo-100/60">
          <h2 className="font-semibold">Rule-stage latency over {latency.meta.runs} runs</h2>
          <p className="text-sm text-mute">Excludes {latency.meta.excluded}, which dominate a live check.</p>
          <table className="mt-2 w-full text-left text-sm">
            <thead><tr className="border-b border-indigo-200 text-indigo-900"><th>Stage</th><th>p50</th><th>p95</th><th>p99</th></tr></thead>
            <tbody>{Object.entries(latency.stages).map(([n, p]) => <tr key={n}><td>{n}</td><td>{p.p50_ms} ms</td><td>{p.p95_ms} ms</td><td>{p.p99_ms} ms</td></tr>)}</tbody>
          </table>
        </div>
      )}
    </div>
  );
}
