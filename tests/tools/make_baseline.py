"""
Scoring snapshot capture — the tool that produced tests/data/scores-aff55c6-*.json.

Runs the deterministic scoring path only — no LLM call, no ChromaDB access,
no HTTP — and writes a sorted JSON snapshot so a refactor can be proven
behaviour-preserving.

IT DOES WRITE ONE THING, and not through the scoring path. This tool calls
`config.init()`, which since Faz 6B deletes a leftover `data/anon_map.json`
(a pre-6B file holding the anonymisation mapping in plain text). Run by hand
outside pytest there is no `DRA_BASE_DIR`, so `BASE_DIR` resolves to the repo
and the deletion targets the real file. That is the correct behaviour for a
real run — every entry point performs it — but it is not what anyone expects
from "capture a scoring snapshot", so it is written down here rather than
discovered. Under pytest the conftest sandbox redirects the path, and
`_assert_sandboxed` fails the session if it ever does not.

Kept alongside the fixtures it generated. It is NOT a way to rebuild those two
files: they were computed by risk_analyzer.py, which Faz 2 deleted (2a52585),
while this calls core/scoring.py as it is now. Its purpose is to generate a
*new* before/after pair around a *future* refactor, the same way the committed
pair was generated around Faz 2. See tests/data/README.md.

"_mode" is always "B" today. "A" in the committed files means "computed by
RiskAnalyzer"; the branch that did so could not run any more and was removed in
Faz 7a. The two metadata fields stay, so a new snapshot has the same shape.

Usage:
    python tests/tools/make_baseline.py [iso-datetime] [out-dir]

Output defaults to the current working directory, not tests/data/ — generated
snapshots are scratch, and tests/data/ holds only the committed fixtures.
Root-level scores-*.json is gitignored.

Deliberately not named test_*.py so pytest does not collect it.
"""

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# Frozen clock
# ---------------------------------------------------------------------------
# calculate_module_stats derives a 30-day trend window from datetime.now().
# Two runs at different wall-clock times can legitimately move a bug in or out
# of that window, which would look exactly like a scoring regression. Freeze it.

# Two snapshots are captured, because the sample bugs span 2025-12-15..2026-03-20:
#
#   2026-08-11  every bug is older than 30 days -> trend "decreasing" everywhere
#   2026-04-01  window opens 2026-03-02, so March bugs count as recent, which
#               exercises the "increasing"/"stable" branches and the 1.3 / 1.0
#               trend multipliers that the late snapshot never reaches.
DEFAULT_NOW = datetime(2026, 8, 11, 12, 0, 0)

SCORING_MODULE = "defect_risk_analyzer.core.scoring"


def score_modules(bugs: list[dict], now: datetime) -> dict[str, dict]:
    """Every module's statistics, score and level, by the current scoring code."""
    from defect_risk_analyzer.core import scoring

    out = {}
    for module, module_stats in scoring.calculate_module_stats(bugs, now=now).items():
        score = scoring.calculate_risk_score(module_stats)
        out[module] = {
            **module_stats,
            "risk_score": score,
            "risk_level": scoring.get_risk_level(score),
        }
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    now = datetime.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_NOW

    from defect_risk_analyzer import config
    from defect_risk_analyzer.component_classifier import classify_bugs
    from defect_risk_analyzer.jira_client import load_bugs_from_file

    config.init()

    # Always the sample set: committed, deterministic, independent of .env.
    bugs_file = config.SAMPLE_BUGS_FILE
    bugs = load_bugs_from_file(bugs_file)
    if not bugs:
        print(f"ERROR: no bugs loaded from {bugs_file}", file=sys.stderr)
        return 1

    classify_bugs(bugs)

    modules = score_modules(bugs, now)

    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()

    payload = {
        "_baseline_now": now.isoformat(),
        "_mode": "B",
        "_scoring_module": SCORING_MODULE,
        "_bugs_file": bugs_file.name,
        "_bug_count": len(bugs),
        "modules": {name: modules[name] for name in sorted(modules)},
    }

    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path.cwd()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"scores-{commit}-now{now.date().isoformat()}.json"
    out_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    print(f"scoring     : {SCORING_MODULE}")
    print(f"baseline_now: {payload['_baseline_now']}")
    print(f"bugs        : {len(bugs)} from {bugs_file.name}")
    print(f"modules     : {len(modules)}")
    print(f"written     : {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
