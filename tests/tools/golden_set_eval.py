"""
Golden set evaluation — scores the four quality questions on labelled data.

Reads tests/data/golden-set.json (80 synthetic bugs, 20 free-text queries,
labels approved by the user on 2026-12-24) and measures, through the same
AnalysisService calls the application makes:

  classifier   the module classify_component() picks, component left empty
  similar      a bug's same-issue partner among the first 1/3/5 similar bugs
  duplicates   find_duplicate_bugs() against the same-issue groups, by pair
  patterns     detect_patterns() against the pattern groups, by pair
  query        the module whose score a free-text query gets

Everything but the classifier is measured under two conditions: (i) component
is the approved label, (ii) component is empty and load_bugs() classifies it.
The verdict uses (i). Pattern and same-issue labels never reach the tool.

IT TOUCHES NOTHING REAL. BASE_DIR is resolved once, when config is imported,
so main() points DRA_BASE_DIR at a temporary directory BEFORE that import; run
without it, the index would be written to the real data/chroma_db. keyring is
blocked for the same reason. The embedding model must already be cached:
downloading it is not this tool's call.
On Windows ChromaDB holds its files until
the process exits, so a golden-set-* directory can stay behind in %TEMP%.

THE TEST HALF IS REPORTED IN AGGREGATE ONLY. Single mistakes are printed for
the development half (--errors) and never for the test half, nor for the
queries, which belong to neither: a threshold tuned on mistakes one has read
is no longer measured by them.

Run by hand; CI does not run it (no test may touch ChromaDB, CONTRIBUTING.md).

Usage:
    python tests/tools/golden_set_eval.py [--dev-only] [--errors] [--set PATH]

--dev-only leaves the test half and the queries unmeasured: use it while
changing the tool, and the full run once, at the end.

Deliberately not named test_*.py so pytest does not collect it.
"""

import argparse
import json
import os
import statistics
import sys
import tempfile
from collections import Counter
from itertools import combinations
from math import sqrt
from pathlib import Path

GOLDEN_SET = Path(__file__).resolve().parents[1] / "data" / "golden-set.json"
MODEL = Path.home() / ".cache/chroma/onnx_models/all-MiniLM-L6-v2/onnx/model.onnx"

FALLBACK = "Genel"
MIN_TEST_RECORDS = 3
# A slow payment page is both Payment and Performance: reported, never scored.
EXTRA_QUERY = "Ödeme sayfası çok yavaş"

Pair = frozenset


# ---------------------------------------------------------------------------
# Metrics (pure; tested in tests/test_golden_set.py)
# ---------------------------------------------------------------------------

def wilson(hits: int, n: int) -> tuple[float, float]:
    """95% Wilson interval for hits/n; (0, 1) when nothing was measured."""
    if n == 0:
        return (0.0, 1.0)
    z = 1.959964
    p = hits / n
    centre = p + z * z / (2 * n)
    margin = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    scale = 1 + z * z / n
    return (max(0.0, (centre - margin) / scale), min(1.0, (centre + margin) / scale))


def group_pairs(records: list[dict], field: str) -> set[Pair]:
    """Every unordered pair of records that share a non-empty `field`."""
    return {
        Pair((a["no"], b["no"]))
        for a, b in combinations(records, 2)
        if a[field] and a[field] == b[field]
    }


def pair_counts(found: set[Pair], truth: set[Pair]) -> tuple[int, int, int]:
    """(true positives, false positives, false negatives)."""
    return (len(found & truth), len(found - truth), len(truth - found))


def rate(hits: int, n: int) -> str:
    if n == 0:
        return "n=0"
    low, high = wilson(hits, n)
    return f"{hits}/{n} = {hits / n:.1%} [{low:.0%}–{high:.0%}]"


def pair_report(found: set[Pair], truth: set[Pair]) -> str:
    tp, fp, fn = pair_counts(found, truth)
    # F1 = 2J/(1+J) with J = TP/(TP+FP+FN), a proportion Wilson applies to.
    low, high = (2 * j / (1 + j) for j in wilson(tp, tp + fp + fn))
    f1 = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 0.0
    return (
        f"precision {rate(tp, tp + fp)}; recall {rate(tp, tp + fn)}; "
        f"F1 {f1:.1%} [{low:.0%}–{high:.0%}]"
    )


# ---------------------------------------------------------------------------
# Measurements
# ---------------------------------------------------------------------------

def as_bug(record: dict, labelled: bool) -> dict:
    """The bug the tool sees. One priority and status, so neither can help."""
    return {
        "key": f"GOLD-{record['no']}",
        "summary": record["summary"],
        "description": record["description"],
        "component": record["module"] if labelled else "",
        "priority": "Medium",
        "status": "Open",
        "created": "",
    }


def number(key: str) -> int:
    return int(key.removeprefix("GOLD-"))


def measure_classifier(
    records: list[dict], halves: list[str], modules: list[str], errors: bool
) -> None:
    from defect_risk_analyzer.component_classifier import classify_component

    picked = {r["no"]: classify_component(as_bug(r, labelled=False)) for r in records}
    for half in halves:
        rows = [r for r in records if r["split"] == half]
        right = [r for r in rows if picked[r["no"]] == r["module"]]
        print(f"\n## Classifier, {half}: {rate(len(right), len(rows))}")
        for name, value in (("lang", "TR"), ("lang", "EN"), ("confidence", "high")):
            part = [r for r in rows if r[name] == value]
            print(f"   {value}: {rate(sum(r in right for r in part), len(part))}")
        common = max(Counter(r["module"] for r in rows).values())
        print(f"   baseline, always the commonest module: {rate(common, len(rows))}")
        for module in modules:
            own = [r for r in rows if r["module"] == module]
            hits = sum(r in right for r in own)
            wrong = sum(picked[r["no"]] == module and r not in right for r in rows)
            few = half == "test" and len(own) < MIN_TEST_RECORDS
            shown = "not measurable" if few else rate(hits, len(own))
            print(f"   {module}: {shown}; missed {len(own) - hits}; wrongly given {wrong}")
        if errors and half == "dev":
            for r in rows:
                if r not in right:
                    print(f"   ! {r['no']} {r['module']} -> {picked[r['no']]}: {r['summary']}")


def measure_similar(service, records: list[dict], half: str, errors: bool) -> None:
    rows = [r for r in records if r["split"] == half and r["same_issue"]]
    truth = group_pairs(records, "same_issue")
    lang = {r["no"]: r["lang"] for r in records}
    ranks = {}
    for r in rows:
        found = [number(b["key"]) for b in service.find_similar_bugs(r["summary"], n_results=6)]
        others = [n for n in found if n != r["no"]][:5]
        ranks[r["no"]] = next(
            (i for i, n in enumerate(others, 1) if Pair((r["no"], n)) in truth), None
        )
    crossed = {
        r["no"]: all(lang[n] != r["lang"] for p in truth if r["no"] in p for n in p - {r["no"]})
        for r in rows
    }
    for name, part in (
        ("all", rows),
        ("TR", [r for r in rows if r["lang"] == "TR"]),
        ("EN", [r for r in rows if r["lang"] == "EN"]),
        ("partner in the same language", [r for r in rows if not crossed[r["no"]]]),
        ("partner only in the other language", [r for r in rows if crossed[r["no"]]]),
    ):
        hits = [
            rate(sum(bool(ranks[r["no"]]) and ranks[r["no"]] <= k for r in part), len(part))
            for k in (1, 3, 5)
        ]
        print(f"   similar, {name}: @1 {hits[0]}; @3 {hits[1]}; @5 {hits[2]}")
    if errors and half == "dev":
        for r in rows:
            if ranks[r["no"]] != 1:
                print(f"   ! similar {r['no']} partner at {ranks[r['no']]}: {r['summary']}")


def measure_duplicates(service, records: list[dict], half: str, errors: bool) -> None:
    rows = [r for r in records if r["split"] == half]
    found = {
        Pair((r["no"], number(d["key"])))
        for r in rows
        for d in service.find_duplicate_bugs(service.get_bug(f"GOLD-{r['no']}"))
    }
    truth = group_pairs(rows, "same_issue")
    traps = {Pair((r["no"], n)) for r in rows for n in r["lookalikes"]}
    print(f"   duplicates: {pair_report(found, truth)}")
    print(f"   look-alikes called duplicates: {rate(len(found & traps), len(traps))}")
    if errors and half == "dev":
        for name, pairs in (("wrong", found - truth), ("missed", truth - found)):
            print(f"   ! duplicates {name}: {sorted(sorted(p) for p in pairs)}")


def measure_patterns(service, rows: list[dict], name: str, errors: bool) -> None:
    clusters = [[number(k) for k in p["bug_keys"]] for p in service.detect_patterns()]
    found = {Pair(p) for c in clusters for p in combinations(c, 2)}
    truth = group_pairs(rows, "pattern")
    sizes = sorted((len(c) for c in clusters), reverse=True)
    print(f"   patterns, {name}: {pair_report(found, truth)}")
    print(f"      cluster sizes {sizes}; records in no cluster {len(rows) - sum(sizes)}")
    print(f"      baseline, same module: {pair_report(group_pairs(rows, 'module'), truth)}")
    if errors:
        for c in clusters:
            print(f"   ! cluster {c}")


def measure_threshold(service, rows: list[dict]) -> None:
    """How many pairs the pattern threshold lets through (development half)."""
    collection = service._vector_store.collection
    truth = group_pairs(rows, "pattern")
    same, other = {}, {}
    for r in rows:
        result = collection.query(
            query_texts=[f"{r['summary']} {r['description']}"],
            n_results=len(rows),
            include=["metadatas", "distances"],
        )
        for meta, distance in zip(
            result["metadatas"][0], result["distances"][0], strict=True
        ):
            pair = Pair((r["no"], number(meta["key"])))
            if len(pair) == 2:
                side = same if pair in truth else other
                side[pair] = max(side.get(pair, 0.0), 1.0 - distance / 2.0)
    for name, side in (("same pattern", same), ("different pattern", other)):
        v = sorted(side.values())
        if v:
            print(
                f"   similarity, {name}: n={len(v)} min {v[0]:.2f} "
                f"median {statistics.median(v):.2f} max {v[-1]:.2f}; "
                f"pass 0.35: {sum(x >= 0.35 for x in v)}; pass 0.75: {sum(x >= 0.75 for x in v)}"
            )


def measure_queries(service, queries: list[dict]) -> None:
    def right(q: dict) -> bool:
        module = service.calculate_risk_for_query(q["query"])[2]
        return module == q["module"] or (q["module"] == FALLBACK and module == "Unknown")

    ok = {q["no"] for q in queries if right(q)}
    for name, part in (
        ("all", queries),
        ("module named", [q for q in queries if q["names_module"]]),
        ("module not named", [q for q in queries if not q["names_module"]]),
        ("not named, TR", [q for q in queries if not q["names_module"] and q["lang"] == "TR"]),
        ("not named, EN", [q for q in queries if not q["names_module"] and q["lang"] == "EN"]),
    ):
        print(f"   query, {name}: {rate(sum(q['no'] in ok for q in part), len(part))}")


def show_extra_query(service) -> None:
    print(f"   not scored: {EXTRA_QUERY!r} -> {service.calculate_risk_for_query(EXTRA_QUERY)[2]}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--set", type=Path, default=GOLDEN_SET)
    parser.add_argument("--dev-only", action="store_true", help="leave the test half unmeasured")
    parser.add_argument("--errors", action="store_true", help="list development-half mistakes")
    args = parser.parse_args()

    if "defect_risk_analyzer.config" in sys.modules:
        raise RuntimeError("config is already imported; its paths may be the real ones")
    if not MODEL.exists():
        print(f"The embedding model is not cached ({MODEL}); not downloading it.", file=sys.stderr)
        return 2

    data = json.loads(args.set.read_text(encoding="utf-8"))
    records = data["records"]
    names = ["dev"] if args.dev_only else ["dev", "test"]
    halves = {h: [r for r in records if r["split"] == h] for h in names}

    # ignore_cleanup_errors: ChromaDB keeps its files open until exit on Windows.
    with tempfile.TemporaryDirectory(prefix="golden-set-", ignore_cleanup_errors=True) as tmp:
        os.environ["DRA_BASE_DIR"] = tmp
        sys.modules["keyring"] = None  # type: ignore[assignment]

        from defect_risk_analyzer.adapters.vector_store import VectorStore
        from defect_risk_analyzer.services.analysis_service import AnalysisService

        # Read off the store, not off config: a tool that imports config directly
        # is an entry point and owes it an init() (tests/test_entry_points.py).
        default_path = Path(VectorStore()._db_path).resolve()
        if not default_path.is_relative_to(Path(tmp).resolve()):
            raise RuntimeError(f"not sandboxed: {default_path}")

        def load(rows: list[dict], name: str, labelled: bool) -> AnalysisService:
            store = VectorStore(db_path=Path(tmp) / f"chroma-{name}-{labelled}")
            service = AnalysisService(vector_store=store)
            indexed = service.load_bugs([as_bug(r, labelled) for r in rows])
            if indexed != len(rows):
                raise RuntimeError(f"{name}: indexed {indexed} of {len(rows)}")
            return service

        sizes = ", ".join(f"{len(rows)} {half}" for half, rows in halves.items())
        print(f"# Golden set v{data['version']}: {sizes}")
        measure_classifier(records, names, data["modules"], args.errors)
        for labelled in (True, False):
            title = "(i) component = label" if labelled else "(ii) component = classifier"
            whole = load(records, "all", labelled)
            for half, rows in halves.items():
                print(f"\n## {title}, {half}")
                measure_similar(whole, records, half, args.errors)
                measure_duplicates(whole, records, half, args.errors)
                part = load(rows, half, labelled)
                measure_patterns(part, rows, half, args.errors and half == "dev")
                if half == "dev":
                    measure_threshold(part, rows)
            print(f"\n## {title}, whole set")
            if not args.dev_only:
                measure_patterns(whole, records, "whole", False)
                measure_queries(whole, data["queries"])
            show_extra_query(whole)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
