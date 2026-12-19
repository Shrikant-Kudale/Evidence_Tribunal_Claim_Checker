<div align="center">

# Evidence Tribunal

**Checks a claim against web sources, counting independent sources rather than repeated ones.**

[![Python](https://img.shields.io/badge/Python-3.12-3776AB)](https://docs.python.org/3/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.128-009688)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-2-E92063)](https://docs.pydantic.dev/)
[![React](https://img.shields.io/badge/React-19-61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6)](https://www.typescriptlang.org/docs/)
[![Vite](https://img.shields.io/badge/Vite-7-646CFF)](https://vite.dev/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-4-06B6D4)](https://tailwindcss.com/docs)
[![SQLite](https://img.shields.io/badge/SQLite-WAL-003B57)](https://sqlite.org/wal.html)
[![Groq](https://img.shields.io/badge/Groq-gpt--oss-F55036)](https://console.groq.com/docs)
[![Exa](https://img.shields.io/badge/Exa-search-333333)](https://exa.ai/docs/reference/search)
[![Vercel](https://img.shields.io/badge/Vercel-deploy-000000)](https://vercel.com/docs)

<img src="docs/assets/ui-home.png" alt="Check a claim: paste a claim or try an invented example" width="900">

</div>

## 1. 🎯 Problem, constraints and failure model

"Search, then ask a model" counts five reprints as five witnesses and cannot say why it decided.
This project answers **Supported**, **Contradicted**, **Disputed** or **Not enough evidence**, shows the
sentence each source relies on, and says **Could not check** when something fails.

Constraints: free API tiers only, model output and web text are untrusted, and every verdict must be
traceable. Details: [docs/threat_model.md](docs/threat_model.md).

## 2. 💡 Solution and interface design

The model only labels each passage. Fixed rules in `src/tribunal/core/engine.py` decide.

The interface uses the full width of a laptop screen: a sidebar on the left, the work area on the right.
Verdicts have their own colours (green Supported, red Contradicted, amber Disputed, grey Not enough evidence),
the balance beam tilts toward the heavier side, quotes are typed out and highlighted on the source text, and a
stage loader shows Split, Search, Read, Merge, Weigh while a check runs. Colour and motion never change a verdict.

| Tab | What you do | Principle |
|---|---|---|
| Check a claim | Paste a claim or run an invented example | Progressive disclosure |
| How it decided | See labels, quote checks, clusters, the rule that fired, "what if removed" | Transparency |
| Fault sandbox | Add reprints, a dissent, invented quotes, bad JSON, a timeout | Learning by doing |
| History | Search, filter, export your past checks | Recognition over recall |
| Benchmarks | Baselines, ablations, sensitivity, latency | Calibrated trust |
| Accuracy test | Run the live checker on 20 real fact-checked claims and see where it is wrong | Calibrated trust |

**Workflow:** you type a claim and press **Check claim**. You add no data. The app splits the claim, searches
the live web with Exa (or Tavily), has the model label what each page says, then applies the rules.

### Screenshots

The screenshots below use invented example sources (marked "Illustrative" in the app). They show the real
engine's output.

**Two independent sources agree: Supported**

<img src="docs/assets/ui-supported.png" alt="Supported verdict with two independent sources" width="900">

**Independent sources on both sides disagree: Disputed**

<img src="docs/assets/ui-disputed.png" alt="Disputed verdict with sources on both sides" width="900">

**Four copies of one page count as one source**

<img src="docs/assets/ui-copies.png" alt="Four copied pages collapsed into one source" width="900">

**How it decided: labels, quote checks and the rule that fired**

<img src="docs/assets/ui-trace.png" alt="Trace of how a verdict was decided" width="900">

**Fault sandbox: break the pipeline on purpose**

<img src="docs/assets/ui-sandbox.png" alt="Fault sandbox" width="900">

**Benchmarks**

<img src="docs/assets/ui-benchmarks.png" alt="Benchmarks lab" width="900">

## 3. 📊 Data, validation and storage

![Copied pages collapse into one source](docs/assets/independence.svg)

- **Two validation layers:** Pydantic at the API, then `core/validation.py` (length, content, finite thresholds).
- **Passages:** two web searches per statement (Exa with `highlights` excerpts and an `objective`, or Tavily) (the claim, then the claim plus "fact check"),
  ranked with BM25. Up to 7 pages, different sites and different text first. From each page the most relevant
  sentences are kept, up to 900 characters, with 13,000 characters for all pages together.
- **Storage:** local runs use SQLite in WAL mode, table `checks(id, checked_at, verdict, payload)`. On Vercel,
  history stays in the visitor's browser (IndexedDB). Optional Upstash Redis holds limits and the cache.
  Failed checks are never stored, and a storage error never blocks an answer.

## 4. 🏗️ Architecture

```mermaid
flowchart LR
  UI[React web app] -->|/api/v1| API[FastAPI routers]
  API --> SVC[Services: pipeline and prompts]
  SVC --> CORE[Pure core: ranking, clustering, rules]
  SVC --> AD[Adapters]
  AD --> G[Groq, OpenRouter, Pollinations]
  AD --> T[Exa or Tavily, Wikipedia]
  AD --> KV[Memory or Upstash]
  SVC -.best effort.-> DB[(SQLite, local only)]
```

## 5. 🔄 One check, end to end

```mermaid
sequenceDiagram
  participant U as User
  participant A as API
  participant S as Splitter model
  participant W as Web search
  participant J as Judge model
  participant R as Rules
  U->>A: claim
  A->>A: validate, cache, quota
  A->>S: split into at most 3 statements
  loop each statement
    A->>W: two searches, rank with BM25, keep relevant sentences
  end
  A->>J: one call with all passages
  J-->>A: stance and quote per passage
  A->>R: check quotes, cluster sources, apply rules
  R-->>U: verdict, confidence, trace
```

Two model roles: the splitter (`openai/gpt-oss-20b`) and the stance judge (`openai/gpt-oss-120b`), with Groq
strict JSON schema, Pydantic parsing, one retry, then the next provider. The judge runs at medium reasoning
effort. Calls time out at 15 s.

## 6. 🧮 Rules and cutoffs

**Duplicate:** two passages are one source if they share a registrable domain, or
`|shingles(a) ∩ shingles(b)| / min(|shingles(a)|, |shingles(b)|) ≥ 0.40` using 3-word shingles.

Let `S` and `R` be the independent clusters for and against. A strong cluster weighs 1.5, any other 1;
`w(S)` and `w(R)` are the side totals.

| Order | Condition | Verdict |
|---|---|---|
| R1 | both sides present and `min(w(S), w(R)) ≥ 0.5 × max(w(S), w(R))` | Disputed |
| R2 | `\|S\| ≥ 2` and `w(S) > w(R)` | Supported |
| R3 | `\|R\| ≥ 2` and `w(R) > w(S)` | Contradicted |
| R4 | otherwise | Not enough evidence |

**Confidence:** High needs a strong source and zero opposing clusters; otherwise Medium. Disputed and Not
enough are Low. For several statements the order is Contradicted, Disputed, Could not check, Not enough,
Supported.

The duplicate cutoff, strong weight and dispute ratio were chosen on synthetic development cases
(`python -m eval.select_rules`), **not on real data**. "Strong" is an editable domain list in
`configs/sources.yaml` and reflects an editorial choice.

## 7. 📈 Evaluation

**These numbers come from synthetic cases.** They test the decision rules under the assumptions in
`eval/simulator.py`. They do not measure how well the system checks real claims.

![Baselines](docs/assets/baseline_ladder.png)

Test cases are seeds 201–205, which were not used to choose any rule or cutoff.

| System | Accuracy (95% CI) | Macro-F1 | Takes a side | Right when it does |
|---|---|---|---|---|
| Majority class | 25.0% (23.2–26.9) | 0.100 | 100% | 25.0% |
| Page vote | 47.9% (45.9–50.3) | 0.430 | 84.6% | 45.7% |
| Version 1 rules | 55.6% (53.4–57.8) | 0.526 | 42.7% | 70.4% |
| **Version 2 rules** | **65.5% (63.4–67.6)** | **0.650** | 33.1% | **82.9%** |

### What changed in version 2

Error analysis on development seeds 101–105 found two faults:

1. **Lightly edited copies were counted as separate sources.** Five-word matching at 0.6 merged 40% of copied
   pairs; three-word matching at 0.4 merges 96%, and merged none of the six invented pairs of separately
   written reports in `tests/independent_reports.py`.
2. **One source against one was reported as Not enough evidence, and a single dissent was outvoted.** A
   weighted dispute rule replaced both behaviours.

Recall by class, version 1 → 2: supported 60.6 → 54.8%, contradicted 59.6 → 55.0%, **disputed 14.2 → 54.4%**,
not enough 88.2 → 98.0%. Most of the gain is in disputed claims; supported and contradicted are recognised
slightly **less** often, and the system takes a side less often.

A lookup table that sees only the number of strong and other sources per side, learned from 12,000 separate
cases, scores 68.7% on the same test cases. So there is little left to gain from the counting rule alone here.

### Does it depend on the simulator's assumptions?

| Changed assumption | Page vote | Version 1 | Version 2 |
|---|---|---|---|
| Noisier judge | 45.5% | 53.0% | 61.3% |
| Less reliable sources | 42.8% | 49.7% | 59.1% |
| More silent sources | 45.7% | 47.3% | 55.2% |
| Heavier copying | 48.4% | 57.9% | 66.1% |
| Heavier editing | 48.5% | 55.2% | 65.4% |

![Ablations](docs/assets/ablations.png)

| Variant | Accuracy | Right when it takes a side |
|---|---|---|
| Full rules | 65.5% | 82.9% |
| Without duplicate clustering | 61.2% | 61.5% |
| Without quote check | 60.3% | 75.2% |
| Without strong sources | 65.2% | 87.9% |

Duplicate clustering and the quote check both earn their place. Strong-source weighting barely changes
accuracy (the difference is within its interval) and **lowers** precision, so it is the weakest part.

![Sensitivity](docs/assets/sensitivity.png)
![Latency](docs/assets/latency.png)

### Real-claim accuracy (not measured yet)

The **synthetic numbers above did not change in version 3**: they test only the counting rules. Version 3
changed what the live app reads and how the model judges it, which only a test on real claims can measure.

**In the deployed app:** open **Accuracy test** and press **Start test**. It downloads 20 claims from
[AVeriTeC](https://huggingface.co/chenxwh/AVeriTeC) (CC-BY-NC-4.0, non-commercial, not included here), hides
fact-checking sites and the claim's own source, limits search to before the claim date, and shows accuracy by
verdict. Undated pages can still leak the answer, and 20 claims is a small sample.

**On your computer** (adds two simpler baselines and ablations):

```bash
python -m eval.run_averitec --download
python -m eval.run_averitec --per-class 10   # rerun to resume
```

For context, this benchmark is hard: in the [2024 shared task](https://arxiv.org/html/2410.23850v1) the best
system scored 0.63 and the baseline 0.11, on a stricter measure that also grades the evidence, so those
figures are not comparable with this app's.

### Evaluation card

| Item | Value |
|---|---|
| Task and metric | Four-class verdict; accuracy, macro-F1, precision of decisive verdicts |
| Data | 2,000 synthetic test cases, balanced; labels by construction |
| Split and seeds | Rules chosen on seeds 101–105; tested on 201–205 |
| Baselines | Majority 25.0%, page vote 47.9%, version 1 55.6% |
| Chosen system | 65.5%, 95% bootstrap CI 63.4–67.6; paired gain over version 1 9.9 points (8.1–11.6) |
| Ablations | Table above |
| Latency | Rule stages only, each p95 under 0.4 ms (`eval/results/latency.json`) |
| Leakage | Test seeds differ from development seeds, but both come from one simulator written by the same author as the rules |
| Not proven | Real-world accuracy, model labelling quality, live latency, cost under load |
| Measured | 14 December 2026, sandbox CPU |
| Reproduce | `python -m eval.run_offline && python -m eval.benchmarks.latency && python eval/make_plots.py` |

## 8. 🚀 Quick start

### Keys (both free)

| Variable | Where to get it | Needed |
|---|---|---|
| `GROQ_API_KEY` (covers both gpt-oss models) | [console.groq.com/keys](https://console.groq.com/keys) | Yes, for live checks |
| `EXA_API_KEY` | [dashboard.exa.ai](https://dashboard.exa.ai/) | Yes, for live checks |
| `TAVILY_API_KEY` | [app.tavily.com](https://app.tavily.com/) | No. Alternative to Exa |
| `OPENROUTER_API_KEY`, `POLLINATIONS_API_KEY` | their sites | No. Backups, used only if `..._MODEL` is also set |

Without keys, the examples, sandbox, traces and benchmarks all work.

### Local (VS Code)

Needs Python 3.11+ and Node 20.19+.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows;  macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # then paste your two keys into .env
python dev.py                   # http://localhost:5173
python -m pytest -q
```

### Vercel

1. Push this folder to a GitHub repository (`.env` is ignored, so keys stay private).
2. In Vercel: **Add New → Project**, import the repository, leave the root directory and build settings as they are.
3. Under **Environment Variables** add `GROQ_API_KEY` and `EXA_API_KEY`, then **Deploy**.
4. Open `/api/v1/health`: `"live_checks": true` means both keys were picked up. After changing a key, redeploy.

### If the page says the server is not reachable

1. Open `your-app-address/api/v1/health` in a browser. A working server shows `"status":"ok"` and whether each key was found.
2. A "not found" page means the Python server was not deployed. In Vercel, check **Deployments → the latest one → Functions**, and
   that `api/main.py`, `requirements.txt` and `vercel.json` are in the repository root, not inside a sub-folder.
3. Keys show as missing? Add them under **Settings → Environment Variables** (all environments), then **Redeploy**.
4. The first request after a quiet period can take 10 to 20 seconds. The page now waits and retries by itself.

### Free-tier budget (checked 15 December 2026; limits change)

- Exa: [$10 of free credit each month, no payment method](https://exa.ai/docs/reference/pricing). At the listed
  prices a search with 8 pages of text costs about 1.5 cents, so a check is roughly 3 to 9 cents and the
  accuracy test about $2. These are estimates from the price list, not measured.
- Tavily (alternative): [1,000 credits a month](https://docs.tavily.com/documentation/api-credits). A check
  uses 4 to 12. If both keys are set, Exa is tried first.
- [Groq free plan](https://console.groq.com/docs/rate-limits), for each gpt-oss model: 10 requests a minute,
  100 a day, 8,000 tokens a minute, 200,000 tokens a day. One check uses one request on each model. Its token
  use is estimated, not measured, at about 7,000, so two checks in a minute may use the backup model.
- The app caps itself at 25 checks a day and 6 an hour per address (`DAILY_CHECK_LIMIT`, `IP_CHECKS_PER_HOUR`).
  The accuracy test counts toward the daily cap, not the hourly one.

## 9. 📁 Repository

```
api/          FastAPI app (main.py) and routers; one Vercel function
configs/      settings.py, thresholds.yaml, sources.yaml
src/tribunal/
  core/       pure rules, clustering, ranking, validation
  adapters/   HTTP policy, language models, search, key-value store
  services/   pipeline, prompts, quota, invented scenarios
  schemas/    typed contracts      storage/ SQLite      security/ guards
  observability/  JSON logs, counters
eval/         simulator, baselines, AVeriTeC runner, plots, results
tests/        unit, integration, api, security, regression
frontend/     React app
docs/         threat model, API, images
```

## 10. 🔍 Known limitations and docs-versus-code notes

- **Never run against the real services.** Groq, Exa, Tavily, OpenRouter, Pollinations, Wikipedia, Upstash and
  AVeriTeC calls are written from their documentation and tested with fakes. Not yet deployed to Vercel.
- Keys are required for live checks. There is no zero-key live mode, because the free keyless text APIs are no
  longer dependable.
- Paraphrased copies count as independent sources. The judge reads search excerpts, not whole pages.
- The "fact check" second search can pull in pages that repeat a claim in order to discuss it.
- One source on each side is enough for Disputed, so one bad page can block a verdict.
- Three-word matching could merge independent reports that quote the same long statement.
- English only in practice. No accounts. Rate limits are per instance without Upstash.
- `/ready` checks that keys exist, not that providers accept them.
- No Dockerfile; `dev.py` is the one-command run. No linter or type checker for Python in CI.

## 11. 📄 License and authorship

MIT, see [LICENSE](LICENSE) (put your name in it). The code was written with AI assistance from the
repository owner's idea; read it through before presenting it as your work.
