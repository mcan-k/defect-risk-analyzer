# Defect Risk Analyzer

**English** · [Türkçe](README.tr.md)

[![Tests](https://github.com/mcan-k/defect-risk-analyzer/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/mcan-k/defect-risk-analyzer/actions/workflows/tests.yml)
[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Reads the bug history of your Jira project and shows which modules carry the most risk, so that a QA team can decide where to test first.

**[Open the live demo](https://defect-risk-analyzer.streamlit.app)** — nothing to install, sample data only. If nobody has used it for 12 hours it is asleep, and a button on the page wakes it up.

![The Overview page: a risk score for each module, on the sample data](docs/images/en/overview.png)

## Install

You need [Python 3.11](https://www.python.org/downloads/release/python-3119/), [pipx](https://pipx.pypa.io) 1.6 or newer, and Git, on Windows, macOS or Linux. Newer Python versions are not supported yet; 3.11 can be installed next to them.

```bash
pipx install --python 3.11 --pip-args="-c https://raw.githubusercontent.com/mcan-k/defect-risk-analyzer/main/.github/constraints/ci-linux-py311.txt" git+https://github.com/mcan-k/defect-risk-analyzer.git
```

Then start it from any folder; your browser opens by itself:

```bash
dra
```

**Try it without Jira.** The first screen opens in Turkish: choose English in the list at the top. Then choose demo mode, and the program loads 20 made-up bugs. No account or key is needed. Only the AI analysis asks for a key of your own, from Groq or OpenAI.

- `-c ...` installs every package in the version this project is tested with. On a **Mac with an Intel processor**, or with macOS 13 or older, leave out the whole `--pip-args="..."` part: one of those packages has no build for them.
- Settings and data are kept in `.defect-risk-analyzer` in your home folder.
- The first start downloads a small language model for the search (about 80 MB).
- **Company network:** if yours checks traffic with its own root certificate, set `SSL_CERT_FILE` (for OpenAI and Groq) and `REQUESTS_CA_BUNDLE` (for Jira) to a complete certificate file that also contains that root.

There are [other ways to install](#other-ways-to-install), Docker among them.

## What it does

- **Risk score for each module**, from 0 to 100, calculated from your recorded bugs with [a fixed formula](#risk-scoring-formula). The AI does not calculate it and cannot change it.
- **Blind spots:** risky modules nobody has analysed, urgent bugs nobody has touched, bugs that have waited too long, and modules where bugs are increasing.
- **AI analysis** of one bug, a free-text question or a list of bugs: an explanation of the score, test scenarios and suggested actions. It uses your own Groq or OpenAI key.
- **Patterns and duplicates** (experimental): groups bugs that look alike, only within the same module. No AI key needed.
- **Pull request report:** an example GitHub Actions workflow that comments on a pull request with the risk of the modules it touches.
- **Jira webhook** (optional): analyses a bug when it is created or updated in Jira.

The interface is in English and Turkish. The ideas behind the score are ISTQB's defect clustering and risk-based testing, but the business impact of a module is not part of the score.

![The Bugs page: the bugs of one module grouped as a pattern](docs/images/en/bugs.png)

![The Analysis page: the score and the explanation of a free-text question](docs/images/en/analysis.png)

*The pictures show the sample data. On the Analysis page the score is calculated; the explanation, scenarios and actions are example text written for the picture, not the answer of a real AI model.*

Most of the code was written with an AI assistant (Claude). The requirements, the decisions and the acceptance are the project owner's.

### Risk scoring formula

```
base_score = (priority_factor × 60) + (bug_density × 40)
adjusted   = base_score × open_ratio_factor × trend_multiplier × volume_factor
risk_score = clamp(adjusted, 0, 100)
```

- **Priority factor** (0–1): the average weight of the bugs' priorities, divided by 5 (Highest 5, High 4, Medium 3, Low 2, Lowest 1).
- **Bug density** (0–1): the module's share of all bugs. This is not ISTQB's "defect density", which divides by the size of the product.
- **Open ratio factor** (1.0–1.5): more open bugs, higher score.
- **Trend multiplier:** increasing 1.3, stable 1.0, decreasing 0.8. The bugs opened in the last 30 days are compared with all older bugs of the module: more of them is increasing, the same number stable, fewer decreasing.
- **Volume factor:** 0.55, 0.70 and 0.85 for one, two and three bugs, 1.00 from four on. Few bugs are weak evidence, so the score is lowered. It is not a cap: two recent, open Highest bugs still reach CRITICAL (82).

Levels: CRITICAL from 80, HIGH from 60, MEDIUM from 35, LOW below.

## How well it works

The scores follow the formula exactly; that is tested. How good the *other* parts are was measured on 2026-12-24 with 80 made-up bug reports and 20 free-text questions, in English and Turkish. The bug reports were written with the help of AI. The expected answers were checked and approved by a QA specialist, who is the owner of this project, so this is not an independent evaluation. The limits were written down before measuring and were not changed afterwards.

These are the results for the 38 bug reports kept aside for testing, and for all 20 questions. The brackets are 95% confidence intervals: with so few cases, they are wide.

| What was measured | Result | Limit | Met? |
|---|---|---|---|
| Free-text question: the right module is scored | 17 of 20 = 85% [64–95] | 75% | yes, but not certain |
| Patterns: pairs put together that belong together | 31 of 52 = 60% [46–72] | 60% | **no** (59.6%) |
| Patterns: pairs that belong together and were found | 31 of 37 = 84% [69–92] | 50% | yes, *see below* |
| Duplicates: suggestions that are real duplicates | 3 of 34 = 9% [3–23] | 80% | **no** |
| Duplicates: real duplicates that were suggested | 3 of 9 = 33% [12–65] | 50% | **no** |
| Similar bugs: a match in the first place | 3 of 15 = 20% [7–45] | 60% | **no** |
| Similar bugs: a match in the first three | 4 of 15 = 27% [11–52] | 75% | **no** |
| Similar bugs: a match in the first five | 4 of 15 = 27% [11–52] | 85% | **no** |
| Guessing the module of a bug that has none | 21 of 38 = 55% [40–70] | 75% | **no** |
| The same, in the weakest modules (Performance, Security) | 0 of 4 in each | 50% | **no** |

- **Free-text question:** measured with the same 20 questions that led to a fix; before the fix it was 14 of 20.
- **Patterns:** simply grouping all bugs of a module gives exactly the same result. On this set, pattern detection showed nothing beyond that.
- **Duplicates:** about nine out of ten suggestions are wrong. Treat them as a list to look through.
- **Language:** the search model reacts to the language of a text more than to its topic. When the matching bug was only in the other language, it was never found (0 of 13).
- **AI text:** in 15 calls to one model on one day, it invented no bug number and no module, but it did make general claims that the data did not support. Check the explanation before you use it.

The package updates of 2026-12-25 changed none of these results. You can repeat the measurement with `python tests/tools/golden_set_eval.py` from a [development copy](#development), after the dashboard has run once there.

## Limits

- **The score is not a probability.** It sums up bugs that are already recorded. It has not been checked against bugs that appeared later, and 80 does not mean "an 80% chance of a defect". Use it to compare modules of the same project.
- **Trend:** new bugs are compared with [all older ones](#risk-scoring-formula), so a module with a long history can count as decreasing, which lowers its score, even when many new bugs arrive. The blind spot for modules where bugs are increasing follows the same rule and can miss such a module.
- **Priority is an average:** adding a low-priority bug can lower the score.
- It is only as good as the data in Jira: priorities, statuses, dates and the component field. A bug without a component gets a module guessed from keywords, and that guess is weak (see above).
- **Size:** at most 10,000 bugs are loaded. With 1,000 bugs the first load took about half a minute and the Bugs page 26 seconds; with 10,000, six and eight minutes.
- Made for Jira Cloud. Jira Server and Data Center were not tested.
- The dashboard is for one person on one computer. It has no login.
- Eight published vulnerabilities in packages this program needs have no fixed version yet. The affected code is not used here; the [list](.github/pip-audit-ignore.toml) is checked on every pull request.

## Other ways to install

### Windows, from a downloaded copy

```powershell
git clone https://github.com/mcan-k/defect-risk-analyzer.git
cd defect-risk-analyzer
.\START.bat
```

`START.bat` prepares everything the first time, then starts the dashboard and opens your browser. `STOP.bat` stops it.

### Docker

```bash
git clone https://github.com/mcan-k/defect-risk-analyzer.git
cd defect-risk-analyzer
cp .env.example .env
docker compose up --build
```

The dashboard is at http://localhost:8501. To run the [webhook service](#api) as well:

```bash
docker compose --profile webhook up --build
```

This second service listens on port 8000 for your whole network; every request needs the API key, except `/health` and the documentation pages (`/docs`, `/redoc`, `/openapi.json`).

What you save on the Settings page, and an `API_KEY` created in a container, are lost when the container is created again. To keep them, write them into the `.env` file next to `docker-compose.yml`.

### From source

```bash
git clone https://github.com/mcan-k/defect-risk-analyzer.git
cd defect-risk-analyzer
python -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt -c .github/constraints/ci-linux-py311.txt
pip install -e . --no-deps
dra
```

`python` must be 3.11. Instead of `dra` you can also run `streamlit run src/defect_risk_analyzer/ui/app.py`.

## Settings

The Settings page of the dashboard covers the usual ones. All of them can also be written into the `.env` file, in the settings folder or, in a downloaded copy, in the copy itself.

| Variable | Meaning |
|---|---|
| `JIRA_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`, `JIRA_PROJECT_KEY` | Your Jira site, account, [API token](https://id.atlassian.com/manage-profile/security/api-tokens) and project key |
| `USE_MOCK_DATA` | `True`: sample data instead of Jira (default `False`) |
| `LLM_PROVIDER` | `groq` (default) or `openai` |
| `GROQ_API_KEY`, `OPENAI_API_KEY` | The key of the provider you chose |
| `LLM_MODEL` | Another model (default `openai/gpt-oss-120b` on Groq, `gpt-4o-mini` on OpenAI) |
| `MAX_DAILY_REQUESTS` | AI calls allowed in a day (default `50`) |
| `GROQ_SLEEP` | Seconds to wait before each AI call (default `2`). For bulk analysis on Groq's free tier set `13`: the limit is 8,000 tokens a minute and one analysis uses about 1,700 |
| `ANONYMIZE_DATA` | Masking before AI calls (default on; only `False`, `0`, `no` or `off` turns it off) |
| `DRA_LANGUAGE` | `tr` (default) or `en`; the list in the sidebar changes it |
| `STREAMLIT_PORT` | Port of the dashboard (default `8501`) |
| `API_KEY` | Key of the webhook service; created on its first start |

[`.env.example`](.env.example) has the complete list.

**Opening the dashboard to your network.** It accepts connections from this computer only, because whoever can open it can read the stored keys on the Settings page. To open it anyway, set the environment variable `STREAMLIT_SERVER_ADDRESS=0.0.0.0` before you start it; with Docker, write `STREAMLIT_BIND=0.0.0.0` into `.env`.

**Cleaning up old search data.** The search index is in `data/chroma_db`, and the webhook service has its own in `data/chroma_db_api`. Nothing in them is original: with the program stopped you can delete either folder, and it is built again on the next start. A development copy has [a tool that removes only the leftovers](CONTRIBUTING.md#arama-dizininin-temizliği).

## Security and privacy

- **What leaves your computer:** for an AI analysis, the bug's summary, the first 500 characters of its description, the summaries of up to five similar bugs and the statistics of your modules go to the provider you chose. The rest stays with you, apart from the calls to your own Jira site and a few that [SECURITY.md](SECURITY.md#what-leaves-the-machine) lists.
- **Masked first:** e-mail addresses, phone numbers, Turkish identity numbers, IBANs, card numbers, IP addresses, web addresses, passwords and API keys.
- **Not masked:** people's names, user names, module names, host names and file paths. Masking goes by format and cannot catch everything; [the full list](SECURITY.md#masking-before-an-external-call).
- **Your keys** are stored in the `.env` file as plain text. To keep them in the operating system's credential store instead, run `pipx inject defect-risk-analyzer keyring`, or in a copy installed from source `pip install -e ".[desktop]" -c .github/constraints/ci-linux-py311.txt`. The Settings page says which of the two is in use.
- **Found a vulnerability?** Please [report it privately](SECURITY.md#reporting-a-vulnerability), not in an issue.

## API

The dashboard does not need a server. An optional service receives the Jira webhook and answers other programs. In a copy installed from source:

```bash
pip install -e ".[webhook]" -c .github/constraints/ci-linux-py311.txt
uvicorn defect_risk_analyzer.api:app --host 127.0.0.1 --port 8000
```

If Jira reaches it from another machine, use `--host 0.0.0.0`. The first start creates the `API_KEY`; every endpoint in the table except `/health` wants it in the `X-API-Key` header:

```bash
curl -X POST http://localhost:8000/analyze \
  -H "X-API-Key: YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"bug_key": "AP-101"}'
```

| Method and path | What it does |
|---|---|
| `GET /health` | Is the service running |
| `POST /analyze` | Analyse one bug or one question |
| `POST /analyze/bulk` | Analyse several bugs; stops when the provider's limit is reached |
| `POST /webhook/jira` | Receives Jira events and analyses the bug |
| `GET /risks` | Risk of every module, without a new analysis |
| `GET /blind-spots` | Blind spots |
| `GET /patterns` | Groups of similar bugs |
| `GET /patterns/{bug_key}/duplicates` | Similar bugs for one bug |
| `GET /bugs` | Loaded bugs |
| `GET /results`, `GET /results/webhook` | Saved analyses, and those the webhook started |
| `GET /rate-limit` | AI calls used today |
| `POST /refresh` | Load the bugs from Jira again |
| `POST /reload-config` | Read `.env` again without a restart |

To have Jira send its bugs, make an Automation flow whose "Send web request" action posts "Work item data (Jira format)" to `/webhook/jira` with the `X-API-Key` header; the Analysis page of the dashboard has the steps. This has not been tried on a live Jira site.

While it runs, http://localhost:8000/docs describes every field; that page, `/redoc` and `/openapi.json` open without the key.

## Use in CI

[`pr-risk-analysis.yml`](.github/workflows/pr-risk-analysis.yml) comments on each pull request of this repository with the modules it touches and their risk. It is a working example, not a ready-made action: it installs the program from this repository and uses the sample data. It never contacts Jira. For your own project, give it the `data/bugs.json` file that a sync in the dashboard writes, and set `USE_MOCK_DATA` to `False`.

Which folder belongs to which module is written in `module-map.json`, at the root of the repository:

```json
{
  "_comment": "Free text. Ignored by the tool.",
  "modules": {
    "src/auth/**": "Authentication",
    "src/payments/**": "Payment",
    "web/**/*_view.tsx": "Frontend"
  },
  "exclude": ["docs/**", "tests/**", "**/*.md"]
}
```

- `exclude` comes first and is final. Every other file is compared with all patterns; a file that two patterns match counts for both modules.
- `*` matches within one folder name, `?` one character, `**` any number of folders. Patterns start at the root of the repository, use `/` on every system and are case-sensitive. `[abc]`, `{a,b}` and `!` are not supported and are rejected.
- A module name must be the same as the component name in your bug data. If it is not, the report says `Matched, no historical data`; files without a module are `NOT ASSESSED`. Neither is reported as low risk.
- Without a readable `module-map.json` nothing is scored. The file in this repository describes this repository: replace it. With a pipx install, set `DRA_BASE_DIR` to the root of your project.

To see what your map covers before you open a pull request, in a development copy:

```bash
python tests/tools/module_map_report.py
```

## Development

After [installing from source](#from-source):

```bash
pip install -r requirements-dev.txt -c .github/constraints/ci-linux-py311.txt
pip install -e . --no-deps
ruff check .
pytest
```

The tests need no network, key or Jira, and write nothing into the working copy. [CONTRIBUTING.md](CONTRIBUTING.md) has the project structure and the rules, [docs/DECISIONS.md](docs/DECISIONS.md) the decisions, [docs/KNOWN-DEBT.md](docs/KNOWN-DEBT.md) the known problems and [docs/ROADMAP-v2.md](docs/ROADMAP-v2.md) the plan (all in Turkish). Found a bug or have an idea? [Open an issue](https://github.com/mcan-k/defect-risk-analyzer/issues/new/choose).

## License

[MIT](LICENSE)
