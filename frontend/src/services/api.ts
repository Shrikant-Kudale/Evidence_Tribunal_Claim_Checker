import recorded from "../data/recorded.json";
import type { Benchmarks, CheckResult, Config, EvalClaim, EvalRun, Fault, Health, Scenario } from "../types/api";

const BASE = `${import.meta.env.VITE_API_URL ?? ""}/api/v1`;
const offline = recorded as unknown as {
  scenarios: Scenario[]; runs: Record<string, CheckResult>; config: Config; benchmarks: Benchmarks;
};

export class ApiError extends Error {}

/** Asks the server if it is alive. A cold start on Vercel can take 10 to 20 s, so wait and retry. */
async function checkHealth(): Promise<{ health: Health | null; problem: string }> {
  let problem = "";
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      const response = await fetch(`${BASE}/health`, { signal: AbortSignal.timeout(30000) });
      const body = await response.json().catch(() => null);
      if (response.ok && body && typeof body.live_checks === "boolean") return { health: body as Health, problem: "" };
      problem = response.ok
        ? "the address answered, but not with the checker's data (the Python server may not be deployed)"
        : `the server answered with error ${response.status}${response.status === 404 ? " (the /api route was not found, so the Python server is not deployed)" : ""}`;
    } catch {
      problem = "the server did not answer in time";
    }
    await new Promise((resolve) => setTimeout(resolve, 2000));
  }
  return { health: null, problem };
}

async function call<T>(path: string, init?: RequestInit, timeoutMs = 15000): Promise<T> {
  let response: Response;
  try {
    response = await fetch(BASE + path, { ...init, signal: AbortSignal.timeout(timeoutMs) });
  } catch {
    throw new ApiError("The server did not answer. Check your connection, or that the local API is running.");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok || body === null) {
    throw new ApiError(body?.error?.message ?? `The server returned an error (${response.status}).`);
  }
  return body as T;
}

const post = (body: unknown): RequestInit => ({
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
});

export const api = {
  health: checkHealth,
  check: (claim: string) => call<CheckResult>("/check", post({ claim }), 110000),
  evalClaims: () => call<{ claims: EvalClaim[] }>("/eval/claims", undefined, 45000),
  evalRun: (index: number) => call<EvalRun>("/eval/run", post({ index }), 110000),
  history: () => call<{ total: number; records: CheckResult[] }>("/history?limit=200"),
  // Read-only and illustrative calls fall back to recordings so no tab is ever empty.
  scenarios: () => call<Scenario[]>("/scenarios").catch(() => offline.scenarios),
  config: () => call<Config>("/config").catch(() => offline.config),
  benchmarks: () => call<Benchmarks>("/benchmarks").catch(() => offline.benchmarks),
  async sandbox(scenario: string, faults: Fault[]): Promise<CheckResult> {
    try {
      return await call<CheckResult>("/sandbox", post({ scenario, faults }));
    } catch (error) {
      const saved = faults.length <= 1 ? offline.runs[`${scenario}|${faults[0] ?? ""}`] : undefined;
      if (saved) return saved;
      throw error;
    }
  },
};
