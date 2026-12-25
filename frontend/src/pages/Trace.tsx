import { Button, Card, download, Empty, Formula, Icon, VERDICT } from "../components/ui";
import type { CheckResult, Config } from "../types/api";

const RULES: [string, string][] = [
  ["R1-conflict", "Both sides have sources and the lighter side carries enough weight: Disputed."],
  ["R2-support", "Enough independent sources for, clearly outweighing those against: Supported."],
  ["R3-refute", "Enough independent sources against, clearly outweighing those for: Contradicted."],
  ["R4-insufficient", "Anything else: Not enough evidence."],
];

const LABEL = {
  supports: "bg-emerald-100 text-emerald-800", refutes: "bg-rose-100 text-rose-800", neutral: "bg-slate-200 text-slate-700",
} as const;

export default function Trace({ result, config, onCheck }: { result: CheckResult | null; config: Config | null; onCheck: () => void }) {
  if (!result) {
    return <Empty title="Nothing to inspect yet">Run a check or an example first. <button className="font-semibold text-indigo-700 underline" onClick={onCheck}>Go to Check</button></Empty>;
  }
  const t = config?.thresholds;
  const v = VERDICT[result.verdict];
  return (
    <div className="space-y-6">
      <div className={`flex flex-wrap items-start justify-between gap-4 rounded-3xl border p-5 ${v.ring} ${v.soft}`}>
        <div className="min-w-0">
          <span className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-sm font-bold ${v.chip}`}><Icon name={v.icon} className="size-4" />{v.label}</span>
          <h3 className="mt-2 max-w-4xl font-serif text-2xl">{result.claim}</h3>
        </div>
        <Button quiet onClick={() => download(`trace-${result.id}.json`, JSON.stringify(result, null, 2), "application/json")}>Download trace</Button>
      </div>
      {t && (
        <div className="flex flex-wrap items-start gap-2">
          <Formula label={`Duplicate if overlap ≥ ${t.duplicate.containment}`}>
            overlap = shared {t.duplicate.shingle_words}-word runs ÷ runs in the shorter passage. Pages from one domain are also merged.
          </Formula>
          <Formula label={`Needs ≥ ${t.verdict.min_independent} independent sources`}>
            Supported or Contradicted needs this many separate source clusters on one side.
          </Formula>
          <Formula label={`Disputed if lighter side ≥ ${t.verdict.conflict_ratio} × heavier`}>
            A strong source weighs {t.verdict.strong_weight}, any other weighs 1. Chosen on synthetic cases, not on real labelled data.
          </Formula>
        </div>
      )}
      {result.timings.length > 0 && (
        <p className="flex flex-wrap gap-2 text-sm">
          {result.timings.map((x) => <span key={x.stage} className="rounded-full bg-white px-3 py-1 ring-1 ring-line">{x.stage.replaceAll("_", " ")} <strong>{x.ms.toFixed(0)} ms</strong></span>)}
          {Object.entries(result.providers).map(([k, val]) => <span key={k} className="rounded-full bg-indigo-50 px-3 py-1 text-indigo-800 ring-1 ring-indigo-100">{k}: {val}</span>)}
        </p>
      )}
      <div className="grid gap-6 2xl:grid-cols-2">
        {result.subclaims.map((part, index) => {
          const pv = VERDICT[part.ruling.verdict];
          return (
            <Card key={index} className="rise min-w-0">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <h3 className="font-serif text-lg">{part.text}</h3>
                <span className={`rounded-full px-3 py-1 text-sm font-semibold ${pv.chip}`}>{pv.label}</span>
              </div>
              <p className="mt-1 text-sm text-mute">Search query: {part.query}</p>
              <div className="mt-3 overflow-x-auto rounded-xl ring-1 ring-line">
                <table className="w-full min-w-[34rem] text-left text-sm">
                  <thead><tr className="bg-indigo-50 text-indigo-900">
                    <th className="px-3 py-2">Passage</th><th className="pr-3">Domain</th><th className="pr-3">Model label</th>
                    <th className="pr-3">Quote check</th><th>Source cluster</th></tr></thead>
                  <tbody>
                    {part.evidence.map((e) => (
                      <tr key={e.passage.id} className="border-t border-line odd:bg-slate-50/60">
                        <td className="px-3 py-2">{e.passage.id}</td><td className="pr-3 break-all">{e.domain}</td>
                        <td className="pr-3"><span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${LABEL[e.stance]}`}>{e.stance}</span></td>
                        <td className="pr-3">{e.quote_rejected ? <span className="font-semibold text-rose-700">Failed, ignored</span> : e.quote ? <span className="text-emerald-700">Found in text</span> : "No quote"}</td>
                        <td>{e.cluster}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <ol className="mt-4 space-y-1.5 text-sm">
                {RULES.map(([id, text]) => (
                  <li key={id} className={`rounded-lg px-3 py-2 ${part.ruling.rule === id ? "bg-yellow-200 font-semibold shadow-sm" : "bg-slate-50 text-mute"}`}>
                    {text}{part.ruling.rule === id && ` Fired with ${part.ruling.support_clusters} for and ${part.ruling.refute_clusters} against.`}
                  </li>
                ))}
              </ol>
              {part.error && <p className="mt-2 text-amber-800">No rule fired: {part.error}</p>}
              {!part.error && (
                <div className="mt-4 rounded-xl bg-indigo-50 p-3">
                  <h4 className="font-semibold text-indigo-900">What if one source were removed?</h4>
                  {part.flips.length === 0
                    ? <p className="text-sm">Removing any single source leaves the verdict at {pv.label}.</p>
                    : <ul className="text-sm">
                        {part.flips.map((f) => (
                          <li key={f.cluster}>Without {part.clusters.find((c) => c.id === f.cluster)?.domains.join(", ")}, it becomes <strong>{VERDICT[f.verdict].label}</strong>.</li>
                        ))}
                      </ul>}
                </div>
              )}
            </Card>
          );
        })}
      </div>
    </div>
  );
}
