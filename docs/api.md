# API

Interactive docs: `/api/docs`. Errors use `{"error": {"code", "message", "request_id"}}`.

| Method and path | Purpose | Errors |
|---|---|---|
| `POST /api/v1/check` `{claim}` | Live check | 413, 422, 429 (Retry-After), 503 not configured |
| `GET /api/v1/eval/claims` | 20 real test claims with their fact-checked verdicts | 502 download failed |
| `POST /api/v1/eval/run` `{index}` | Live check of one test claim (daily cap only) | 404, 429, 502, 503 |
| `GET /api/v1/scenarios` | Invented example cases | |
| `POST /api/v1/sandbox` `{scenario, faults[]}` | Run an example with injected faults | 404, 422 |
| `GET /api/v1/history?limit&offset` | Local history | 404 on Vercel |
| `GET /api/v1/export` | Local history as CSV | 404 on Vercel |
| `GET /api/v1/benchmarks` | Files in `eval/results/` | |
| `GET /api/v1/health` | Liveness, runtime, live availability | |
| `GET /api/v1/ready` | Whether keys are configured (does not call providers) | 503 |
| `GET /api/v1/config` | Thresholds and strong domains | |
| `GET /api/v1/metrics` | Prometheus text, per instance | |

A provider failure during a live check returns HTTP 200 with verdict `could_not_check`; it is never
cached or stored.
