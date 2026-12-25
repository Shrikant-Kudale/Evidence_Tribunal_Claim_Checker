// Mirrors src/tribunal/schemas. Keep the two in step.
export type Stance = "supports" | "refutes" | "neutral";
export type Verdict = "supported" | "contradicted" | "disputed" | "not_enough_evidence" | "could_not_check";
export type Confidence = "high" | "medium" | "low";
export type Fault = "reprints" | "conflict" | "weak_only" | "fake_quote" | "bad_json" | "search_timeout";

export interface Passage { id: string; url: string; title: string; text: string }
export interface Evidence {
  passage: Passage; domain: string; strong: boolean; stance: Stance; quote: string;
  quote_rejected: boolean; cluster: number;
}
export interface Cluster { id: number; stance: Stance; mixed: boolean; strong: boolean; domains: string[]; passage_ids: string[] }
export interface Ruling {
  verdict: Verdict; confidence: Confidence; rule: string; reason: string;
  support_clusters: number; refute_clusters: number;
}
export interface SubClaim {
  text: string; query: string; ruling: Ruling; evidence: Evidence[]; clusters: Cluster[];
  flips: { cluster: number; verdict: Verdict }[]; error: string | null;
}
export interface CheckResult {
  id: string; claim: string; checked_at: string; verdict: Verdict; confidence: Confidence; reason: string;
  subclaims: SubClaim[]; timings: { stage: string; ms: number }[]; providers: Record<string, string>;
  notes: string[]; illustrative: boolean; cached: boolean;
}
export interface EvalClaim { index: number; claim: string; truth: Verdict }
export interface EvalRun { index: number; truth: Verdict; result: CheckResult }
export interface Scenario { id: string; title: string; claim: string; teaches: string }
export interface Health { language_model_key?: boolean; search_key?: boolean; status: string; runtime: "local" | "vercel"; live_checks: boolean; history: "sqlite" | "browser" }
export interface Config {
  thresholds: {
    duplicate: { shingle_words: number; containment: number };
    verdict: { min_independent: number; strong_weight: number; conflict_ratio: number };
    retrieval: Record<string, number>;
    limits: { claim_min_chars: number; claim_max_chars: number };
  };
  strong_domains: string[];
}
export interface Scores {
  n: number; accuracy: number; accuracy_ci95: [number, number]; macro_f1: number;
  decisive_rate: number; decisive_precision: number;
  per_class: Record<string, { precision: number; recall: number; f1: number; support: number }>;
  delta_vs_full?: { mean: number; ci95: [number, number] };
}
export interface Percentiles { p50_ms: number; p95_ms: number; p99_ms: number }
export interface Benchmarks {
  baselines?: { meta: { cases: number; date: string }; systems: Record<string, Scores> };
  ablations?: { meta: { cases: number }; systems: Record<string, Scores> };
  sensitivity?: { sweeps: Record<string, { value: number; accuracy: number; macro_f1: number }[]> };
  latency?: { meta: { runs: number; excluded: string }; stages: Record<string, Percentiles> };
  averitec_live?: { meta: { scored: number; requested: number; date: string }; systems: Record<string, Scores> };
}
