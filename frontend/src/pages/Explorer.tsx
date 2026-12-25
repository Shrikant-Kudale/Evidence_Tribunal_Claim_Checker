import { useCallback, useEffect, useState } from "react";
import { Button, download, Empty, Icon, VERDICT } from "../components/ui";
import { api } from "../services/api";
import { browserHistory } from "../services/history";
import type { CheckResult, Health, Verdict } from "../types/api";

// Stops spreadsheet formula injection, matching the server's export.
const cell = (v: string) => `"${(/^[=+\-@\t\r]/.test(v) ? `'${v}` : v).replaceAll('"', '""')}"`;

export default function Explorer({ health, onOpen }: { health: Health | null; onOpen: (r: CheckResult) => void }) {
  const [rows, setRows] = useState<CheckResult[] | null>(null);
  const [verdict, setVerdict] = useState<Verdict | "">("");
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const server = health?.history === "sqlite";

  const load = useCallback(() => {
    const source = server ? api.history().then((p) => p.records) : browserHistory.list();
    source.then((r) => { setRows(r); setError(""); }).catch((e: Error) => { setRows([]); setError(e.message); });
  }, [server]);
  useEffect(load, [load]);

  const shown = (rows ?? []).filter((r) => (!verdict || r.verdict === verdict) && r.claim.toLowerCase().includes(text.toLowerCase()));

  function exportCsv() {
    const lines = shown.map((r) => [r.id, r.checked_at, r.verdict, r.confidence, r.claim].map(cell).join(","));
    download("checks.csv", ["id,checked_at,verdict,confidence,claim", ...lines].join("\n"), "text/csv");
  }

  return (
    <div className="space-y-4">
      <p className="text-mute">Live checks only. {server ? "Stored in the local SQLite database." : "Stored in this browser; nobody else can see them."}</p>
      <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-line bg-white p-3 shadow-sm">
        <input aria-label="Search claims" value={text} onChange={(e) => setText(e.target.value)} placeholder="Search claims" className="min-w-64 flex-1 rounded-xl border border-indigo-200 bg-indigo-50/50 px-3 py-2" />
        <select aria-label="Filter by verdict" value={verdict} onChange={(e) => setVerdict(e.target.value as Verdict | "")} className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-2.5">
          <option value="">All verdicts</option>
          {Object.entries(VERDICT).filter(([k]) => k !== "could_not_check").map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
        </select>
        <Button quiet disabled={!shown.length} onClick={exportCsv}>Export CSV</Button>
        {!server && <Button quiet disabled={!rows?.length} onClick={() => void browserHistory.clear().then(load)}>Clear my history</Button>}
      </div>
      {error && <p role="alert" className="text-rose-700">{error}</p>}
      {rows === null ? <p>Loading history…</p> : shown.length === 0
        ? <Empty title={rows.length ? "No checks match" : "No live checks yet"}>{rows.length ? "Change the search or filter." : "Claims you check appear here. Invented examples are not saved."}</Empty>
        : <ul className="grid gap-3 xl:grid-cols-2">
            {shown.map((r) => {
              const v = VERDICT[r.verdict];
              return (
                <li key={r.id}>
                  <button onClick={() => onOpen(r)} className={`flex h-full w-full items-start gap-3 rounded-2xl border bg-white p-4 text-left shadow-sm transition hover:-translate-y-0.5 hover:shadow-md ${v.ring}`}>
                    <span className={`grid size-10 shrink-0 place-items-center rounded-xl text-white ${v.solid}`}><Icon name={v.icon} /></span>
                    <span className="min-w-0">
                      <span className="block font-serif">{r.claim}</span>
                      <span className={`mt-1 block text-sm font-semibold ${v.color}`}>{v.label} · {r.confidence} confidence</span>
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>}
    </div>
  );
}
