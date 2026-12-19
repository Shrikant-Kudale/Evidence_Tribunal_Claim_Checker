# Threat and failure model

| Asset | Threat | Mitigation | What remains |
|---|---|---|---|
| API keys | Leak to visitors or git | Server-side only; hidden from `repr`; `.env` ignored; a test scans for key patterns | Your Vercel account security |
| Free quota | Strangers spend it on a public link | Per-address hourly limit, daily budget, 6-hour cache | Without Upstash the counters are per serverless instance and reset on restart |
| Free quota | The accuracy test skips the hourly limit | Only the 20 fixed claims can be run, results are cached, the daily budget applies | A stranger can use up a day's budget |
| Verdict | Prompt injection in a web page | Page text is delimited; output is a fixed schema; quotes must exist in the passage; code, not the model, decides | A page can still talk the model into a wrong label with a real quote |
| Verdict | Many copies of one false story | Same-domain and near-duplicate clustering | Paraphrased rewrites are not detected |
| Verdict | A model invents evidence | Quote check: the same words in the same order (punctuation ignored) | A real quote can be misread |
| Browser | Script or unsafe links from search results | React escaping; only http and https links | Visiting a linked site is the user's risk |
| Spreadsheet | Formula injection in CSV export | Leading formula characters are quoted | none known |
| Server | Oversized or malformed input | 8 KB body cap, schema and domain validation, one error envelope | No web application firewall |
| Privacy | Claims are sent to third parties | The UI says not to paste private data; addresses are hashed for limits | Groq and the search service (Exa or Tavily) receive the claim text |

There are no accounts, so there is no authentication. Server history (local SQLite only) is readable
by anyone who can reach the local API: do not expose `dev.py` to a network.
