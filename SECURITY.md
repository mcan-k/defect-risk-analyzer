# Security Policy

## What this project does with your data

### Credentials

Credentials are the Jira API token, the LLM provider key (Groq or OpenAI) and
the webhook server's own `API_KEY`. Everything else in `.env` is a setting.

**Where they live.** On a desktop install with the `desktop` extra, they
are stored in the operating system's credential store through `keyring`
(`pip install -e ".[desktop]" -c .github/constraints/ci-linux-py311.txt`). Without that extra — and in Docker and in
CI — they stay in `.env` in plain text. The Settings page states which of the
two your install is actually using, and names the resolved backend. It is
reported rather than assumed: `PYTHON_KEYRING_BACKEND` and `keyringrc.cfg` can
both redirect the choice, so no claim made at install time would be reliable.

**When they move.** Opening the dashboard migrates any credential still in
`.env` into the credential store, once, at startup. Nothing is removed from
`.env` until the store has been written AND read back successfully — a store
that accepts a write and returns nothing is the failure this guards against.
If the store cannot take a value, it stays in `.env` and you are told. If the
store took it but `.env` could not be updated, the credential is in both
places and you are told that too.

The API server and the CI analyzer never migrate anything, and neither has
anywhere to report what it did. Both still read credentials the way the
dashboard does — `.env` first, then the credential store — so wherever a store
is available they use it. On a desktop install with the `desktop` extra that
includes the API server: it reads the credentials from the store and keeps the
webhook `API_KEY` there (see below). In Docker and on a CI runner the extra is
not installed, so there is no store, and both read `.env` and the environment
only.

**Which copy wins.** A non-empty value in `.env` takes precedence over the
credential store, and the store is consulted only for values `.env` does not
have. This keeps a hand-edited file meaningful and keeps a half-finished
migration working. It has a consequence worth knowing: if you paste an old key
into `.env`, it silently shadows a newer one in the store. Clear the line to
go back to the stored value.

**Saving from the Settings page** writes credentials to whichever layer is in
use, and clears the `.env` line when the store took the value — otherwise the
file would shadow what you just saved. If the store refuses, the value goes to
`.env` rather than being lost. Clearing a credential field and saving removes
the value from both places; if the store will not delete it, or cannot be read
to confirm it, nothing in that save is kept and the page reports an error. If
the store cannot read a credential when the page opens, its field shows empty
with a warning under it, and saving that field empty leaves the stored value
alone; a value you type there is saved. The webhook `API_KEY` is saved the
same way, whether the Settings page or the API server's first start generates
it, and an existing key — in `.env` or in the store — is reused, not replaced.
A key the store cannot read is not replaced either: the API server starts
without one, logs an ERROR and answers 503 on every authenticated endpoint
until the store can be read and the server is restarted. On the Settings page
a new key over an unreadable one needs an explicit confirmation, and if the
store then cannot confirm the write, the key falls back to `.env` in plain
text and the page says so rather than "saved".

`.env` is excluded from git (`.gitignore`) and from the Docker build context
(`.dockerignore`). Writes go through a temp file and `os.replace`, and POSIX
permission bits are carried over.

Every pull request and every push to `main` is scanned for committed secrets
with gitleaks (`.github/workflows/commit-checks.yml`, job "Secret scan").
The scan reports the rule, the file and line, and the commit — never the
value. If it finds a real credential, revoke and replace it at the provider:
rewriting the commit does not take it back. Details in `CONTRIBUTING.md`,
"Gizli bilgi taraması".

Docker and CI pass credentials as environment variables by definition —
`docker-compose.yml` hands `.env` to both services with `env_file`, and
`python:3.11-slim` has no credential store. The guarantee above is scoped to
the desktop layer, and this is why.

### Masking before an external call

Masking is on unless `ANONYMIZE_DATA` says `False`, `0`, `no` or `off`; an empty
or unknown value leaves it on, and an unknown one is logged. The following are
replaced with reversible tokens before any text is sent to an LLM provider:

| Category | Example |
|---|---|
| E-mail addresses | `[EMAIL_001]` |
| IPv4 addresses | `[IP_001]` |
| `http(s)` URLs | `[URL_001]` |
| Phone numbers, Turkish local formats included | `[PHONE_001]` |
| Turkish identity numbers (check digits verified) | `[TCKN_001]` |
| IBANs (country length and check digits verified) | `[IBAN_001]` |
| Payment cards, 15 or 16 digits (check digit verified) | `[CARD_001]` |
| `Bearer` and `Basic` credentials, JWTs | `[TOKEN_001]` |
| Known API-key prefixes (`gsk_`, `sk-`, `xoxb-`, `xoxa-`, `xoxp-`, `xoxr-`, `ghp_` and its relatives, `github_pat_`, `glpat-`, `ATATT`, `AIza`, `AKIA`, `ASIA`) | `[APIKEY_001]` |
| Values labelled as a password, secret, token, API key or cookie (`password=`, `şifre:`, `"api_key": "…"`), `Authorization` headers, connection strings with a password, private keys | `[SECRET_001]` |

**Not masked:** people's names, user names (`@ahmet`, `[~ahmet]`), Jira account
ids, module and component names, host names, addresses without `https://`,
IPv6, MAC addresses, file paths, and a password of letters only after a colon
(`password: kitten`; the same text is how a sentence continues). No name
recogniser ships with this project.

Pattern-based masking is a reduction, not a guarantee, and it errs in both
directions. An identifier these patterns have never seen passes through. And
some values are masked that should not be: an order reference shaped like a
phone number (`555-1234-5678`), about 1 in 100 random 11-digit numbers and 1 in
10 random 16-digit ones, whose check digits hold by chance. Such a value
disappears from the text the model reads.

The tokens are turned back into the original values in the reasoning only. In
the affected modules, test scenarios and recommended actions the user sees
`[EMAIL_001]` as the model wrote it.

The token mapping exists only for the duration of a single analysis call and is
never written to disk. Versions before this release persisted it to
`data/anon_map.json`; that file is deleted on first start and is no longer
created.

### What leaves the machine

Measured on 2026-12-23 with a Python audit hook on `socket.connect` and the
browser's own network log. A connection opened outside Python would not show in
the first.

| To | When | What |
|---|---|---|
| The LLM provider (`api.groq.com` or `api.openai.com`) | Each analysis | After masking: the bug's key, summary, first 500 characters of the description, priority, status and module; the statistics of every module; up to five similar bugs (key, summary, priority, status, module). SDK, Python and OS version headers. Assignee, reporter, labels, dates and comments are not sent |
| Your Jira site | Sync, connection test | The project query and your credentials |
| `chroma-onnx-models.s3.amazonaws.com` | First use | Download of the embedding model; no bug data |
| `data.streamlit.io` | The dashboard is opened | Streamlit's usage statistics, from the browser |
| `checkip.amazonaws.com` | The dashboard starts without a display (Docker) | Streamlit asks for the external IP address |
| `cdn.jsdelivr.net`, `fastapi.tiangolo.com` | `/docs` is opened | Page assets, from the browser |

chromadb's telemetry made no connection, because its call fails in the installed
version; it is not switched off.

### What is stored on disk

`data/analysis_results.json` holds the analysis history. Two of its fields
carry text rather than derived numbers: `query` is stored **unmasked**, and
`reasoning` is stored **after** the tokens have been replaced with the original
values. If a bug summary or a free-text query contains personal data, it is on
disk in plain text.

The runtime files under `data/` — including `analysis_results.json` — are
excluded from git and from the Docker build context by name. Under Docker they
live in the `app-data` volume, which both services share. The files under
`src/defect_risk_analyzer/sample_data/` are deliberately committed; they are demo
data about a fictional product.

The public demo (`DRA_DEMO=1`) writes none of these files. It reads no `.env` and
no stored key, makes no Jira or LLM call, and does not log what a visitor types.

### Logging

Log files (`data/*.log`) are excluded from git and from the Docker build
context.

**This project's own code never passes a credential value to a logging call.**
That is a property of the source, and it is the only logging guarantee offered
here — it does not extend to text this project did not compose. Specifically,
when an LLM provider returns an error, the provider's message is logged and
shown on the Settings page; what that message contains is the provider's
choice, not ours. See the next section.

### Provider error messages

Both SDKs build their exception text from the HTTP **response** only — its status
code and body; the request headers, which carry the API key, do not reach it.
This was verified in the SDK source and with simulated responses (`openai`
3.74.1, `groq` 1.7.0), not by making a live request.

Whether a provider — or a proxy in front of one — ever echoes a credential back
in a response body has **not** been measured, and this project cannot control
it. If it happened, that body would reach the log file and the Settings page.
Read error text before pasting it into a public issue.

### API authentication

Thirteen of the fourteen endpoints require an `X-API-Key` header; `GET /health`
does not. FastAPI's own pages — `/docs`, `/redoc` and `/openapi.json` — are open
as well: they describe the endpoints and hold no data of yours. A server with no key configured rejects every request
with 503 rather than running unauthenticated. The comparison is constant-time.

## Reporting a vulnerability

Please report security issues privately through GitHub's security advisory
channel for this repository, not by opening a public issue.

This is a single-maintainer open-source project. No response-time commitment is
made, because none could be honoured reliably.
