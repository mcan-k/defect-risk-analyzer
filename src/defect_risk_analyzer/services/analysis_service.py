"""
Analysis Service — orchestrates scoring, the vector store, persistence and the LLM.

This is the single entry point for the dashboard, the FastAPI server and the CI
analyzer. It owns no algorithms of its own: risk scoring lives in `core.scoring`,
ChromaDB in `adapters.vector_store`, JSON persistence in
`adapters.results_repository`.

Key architectural rule: risk scores are calculated in Python, NOT by the LLM.
The LLM interprets pre-calculated statistics and generates reasoning.

Concurrency: every path that reaches the LLM is serialized by `_llm_lock`. The
lock spans the daily-limit check, the provider call and the counter increment,
so two callers cannot both pass the limit check before either has incremented.
Streamlit serves browser sessions on separate threads and FastAPI dispatches
through `asyncio.to_thread`, so a `threading.Lock` is the correct primitive for
both consumers — an `asyncio.Semaphore` would not protect the Streamlit path.
"""

import logging
import threading
import time
from collections import Counter
from collections.abc import Callable
from datetime import datetime
from typing import Any

from defect_risk_analyzer import config
from defect_risk_analyzer.adapters.results_repository import ResultsRepository, json_type
from defect_risk_analyzer.adapters.vector_store import VectorStore
from defect_risk_analyzer.anonymizer import DataAnonymizer
from defect_risk_analyzer.component_classifier import (
    classify_bugs,
    classify_component,
    mentions,
)
from defect_risk_analyzer.core import scoring
from defect_risk_analyzer.llm_provider import (
    LLMError,
    LLMProvider,
    RateLimitError,
    create_llm_provider,
)
from defect_risk_analyzer.prompt_templates import (
    SYSTEM_PROMPT,
    build_user_prompt,
    build_webhook_prompt,
)

logger = logging.getLogger(__name__)

#: The result fields the LLM fills with a list. Together with `reasoning` they
#: are every field a result takes from the answer; the rest is computed here.
_LLM_LIST_FIELDS = ("affected_modules", "test_scenarios", "recommended_actions")


def _llm_fields_are_valid(result: dict[str, Any]) -> bool:
    """Whether the fields the LLM filled have the types a saved result needs.

    A provider only guarantees that the answer is JSON. The types are the ones
    `BugRiskResult` declares, stated again because the core does not import
    api_models (tests/tools/core_boundary_check.py); a test keeps the two equal.

    On a mismatch one WARNING names each wrong field with its expected and
    found type, never a value. Nothing is repaired or coerced, and nothing is
    raised: the caller skips the write and returns the result as it is, so every
    endpoint answers as before and the dashboard shows it with its "not saved"
    warning. (User decision 3a, 2026-12-22.)
    """
    wrong = []
    if not isinstance(result["reasoning"], str):
        wrong.append(f"reasoning expected string, found {json_type(result['reasoning'])}")
    for field in _LLM_LIST_FIELDS:
        value = result[field]
        found = json_type(value)
        if isinstance(value, list):
            others = sorted({json_type(item) for item in value if not isinstance(item, str)})
            if not others:
                continue
            found = f"array containing {', '.join(others)}"
        wrong.append(f"{field} expected array of strings, found {found}")
    if wrong:
        logger.warning("LLM answer not saved: %s.", "; ".join(wrong))
    return not wrong


def _as_synced(bug_data: dict[str, Any]) -> dict[str, Any]:
    """A copy of a webhook's bug, filed under the module a sync would give it.

    A sync classifies a bug that has no component (load_bugs); a webhook's bug
    used to skip that and score 0 under "Unknown".

    Until 6E-3a a webhook's priority, status and date were not read for the
    score, so a payload carrying null there was answered with 200. It still is:
    a value that is not text becomes what normalize_webhook_issue() writes for a
    missing one. A numeric component name is read as text for the same reason.
    """
    bug = dict(bug_data)
    for field, default in (("priority", "Medium"), ("status", "Open"), ("created", "")):
        if not isinstance(bug.get(field), str):
            bug[field] = default
    component = bug.get("component") or "Unknown"
    bug["component"] = str(component) if isinstance(component, (int, float)) else component
    classify_bugs([bug])
    return bug


class BugNotFoundError(LookupError):
    """Raised when a bug key is not present in the loaded data."""

    def __init__(self, bug_key: str) -> None:
        super().__init__(f"Bug '{bug_key}' not found in loaded data.")
        self.bug_key = bug_key


class AnalysisService:
    """Main analysis engine: statistics, similarity search and LLM interpretation."""

    def __init__(
        self,
        vector_store: VectorStore | None = None,
        repository: ResultsRepository | None = None,
        anonymizer: DataAnonymizer | None = None,
        llm: LLMProvider | None = None,
    ) -> None:
        self._vector_store = vector_store or VectorStore()
        self._repository = repository or ResultsRepository()
        self._anonymizer = anonymizer or DataAnonymizer()
        self._bugs: list[dict[str, Any]] = []

        # An injected provider is used as-is; otherwise one is created lazily on
        # first use so that constructing the service never needs credentials.
        self._llm: LLMProvider | None = llm

        self._llm_lock = threading.Lock()
        self._daily_request_count: int = 0
        self._daily_reset_date: str = datetime.now().strftime("%Y-%m-%d")

    # ------------------------------------------------------------------
    # Bug data
    # ------------------------------------------------------------------

    def load_bugs(self, bugs: list[dict[str, Any]], index: bool = True) -> int:
        """
        Load bugs into memory and, by default, sync them to the vector store.

        Args:
            bugs: Bugs to load.
            index: Whether to sync them to the vector store. Callers that only
                use the deterministic scoring path pass False and skip the cost
                of embedding entirely — ci_analyzer is the one that does. The
                default keeps every other caller as it was.

        Returns:
            Number of bugs indexed; 0 when `index` is False.
        """
        self._bugs = bugs

        # Auto-classify bugs with missing components. Runs whether or not the
        # bugs are indexed: core/scoring.py groups by `component`, so skipping
        # this would file every unclassified bug under "Unknown".
        classify_bugs(self._bugs)

        if not index:
            return 0

        return self._vector_store.upsert_bugs(bugs)

    def get_bugs(self) -> list[dict[str, Any]]:
        """Return currently loaded bugs."""
        return list(self._bugs)

    def get_bug(self, bug_key: str) -> dict[str, Any] | None:
        """Return one loaded bug by key, or None if it is not present."""
        for bug in self._bugs:
            if bug.get("key") == bug_key:
                return bug
        return None

    def refresh(self) -> dict[str, Any]:
        """Fetch fresh data from Jira (or mock data) and reindex it.

        A fetch that comes back empty changes nothing: not the index, not the
        bugs already in memory. refresh_data() returns no bugs for a missing
        bugs.json, an unreadable one and an unconfigured Jira alike
        (load_bugs_from_file), so an empty result is far more often a broken
        setup than an empty backlog, and this layer cannot tell which. It takes
        the conservative reading and reports which one it took, rather than
        guessing — `bugs_loaded` is 0 either way, so `reindexed` is what
        separates "skipped" from "there was genuinely nothing".

        A failed fetch is not an empty one: JiraFetchError (a page failed) and
        OSError (bugs.json could not be written) propagate, and nothing in
        memory or in the index has changed by then.

        Returns:
            Dict with `bugs_fetched`, `bugs_loaded`, `reindexed`, `mock_mode`
            and `truncated` (the Jira page cap cut the fetch short).
        """
        from defect_risk_analyzer.jira_client import refresh_data

        bugs, truncated = refresh_data()

        if not bugs:
            # The same guard api.py and ui/service.py's get_service() have
            # always had before calling load_bugs().
            logger.warning("Refresh returned no bugs. Keeping the existing data and index.")
            return {
                "bugs_fetched": 0,
                "bugs_loaded": 0,
                "reindexed": False,
                "mock_mode": config.USE_MOCK_DATA,
                "truncated": truncated,
            }

        loaded = self.load_bugs(bugs)
        return {
            "bugs_fetched": len(bugs),
            "bugs_loaded": loaded,
            "reindexed": True,
            "mock_mode": config.USE_MOCK_DATA,
            "truncated": truncated,
        }

    def get_risk_summary(self) -> dict[str, Any]:
        """
        Current risk overview. Reads saved data; runs no new analysis.

        Returns:
            RiskSummary-compatible dict.
        """
        module_stats = self.calculate_module_stats()
        defect_density = self.get_defect_density()
        all_results = self.get_all_results()

        module_risks = {}
        for module_name, stats in module_stats.items():
            score = self.calculate_risk_score(module_name, stats)
            module_risks[module_name] = {
                "score": score,
                "level": scoring.get_risk_level(score),
                "bug_count": stats.get("total_bugs", 0),
                "open_count": stats.get("open_bugs", 0),
            }

        last_updated = None
        if all_results:
            last_updated = max(r.get("analyzed_at", "") for r in all_results)

        return {
            "total_bugs": len(self.get_bugs()),
            "analyzed_count": len(all_results),
            "module_risks": module_risks,
            "defect_density": {
                m: d.get("bug_density", 0) for m, d in defect_density.items()
            },
            "last_updated": last_updated,
        }

    def find_similar_bugs(self, query: str, n_results: int = 5) -> list[dict[str, Any]]:
        """Find similar bugs via the vector store."""
        return self._vector_store.query_similar(query, n_results)

    # ------------------------------------------------------------------
    # Deterministic risk scoring
    # ------------------------------------------------------------------

    def calculate_module_stats(self) -> dict[str, dict[str, Any]]:
        """Per-module statistics for the currently loaded bugs."""
        return scoring.calculate_module_stats(self._bugs)

    def calculate_risk_score(self, module_name: str, module_stats: dict[str, Any]) -> int:
        """Deterministic risk score for one module."""
        return scoring.calculate_risk_score(module_name, module_stats)

    def calculate_risk_for_query(self, query: str) -> tuple[int, str, str]:
        """
        Calculate risk score for a free-text query by finding the best matching module.

        Returns:
            Tuple of (risk_score, risk_level, matched_module).
        """
        module_stats = self.calculate_module_stats()

        if not module_stats:
            return (0, "LOW", "Unknown")

        # Find the module most relevant to the query
        best_module = None
        best_score = 0

        for module_name, stats in module_stats.items():
            # Matched as a word — enhanced by vector similarity below
            if mentions(query, module_name):
                score = self.calculate_risk_score(module_name, stats)
                # "Was one named yet" is asked apart from the score: a named
                # module that scores 0 is an answer, not a missing match.
                if best_module is None or score > best_score:
                    best_score = score
                    best_module = module_name

        # No module named: ask the classifier, the rule that files a bug with no
        # component. Its names are ours, not the user's: a Jira that calls the
        # module something else has no stats under that name, and answering it
        # anyway would score 0. "Genel" is the classifier's "no idea".
        if best_module is None:
            guess = classify_component({"summary": query})
            if guess != "Genel" and guess in module_stats:
                best_module = guess
                best_score = self.calculate_risk_score(guess, module_stats[guess])

        # Still none: use the most common module among similar bugs
        if best_module is None:
            similar = self.find_similar_bugs(query, n_results=3)
            if similar:
                module_counter = Counter(
                    b.get("component", "Unknown") for b in similar
                )
                best_module = module_counter.most_common(1)[0][0]
                if best_module in module_stats:
                    best_score = self.calculate_risk_score(
                        best_module, module_stats[best_module]
                    )

        if best_module is None:
            best_module = "Unknown"

        return (best_score, scoring.get_risk_level(best_score), best_module)

    # ------------------------------------------------------------------
    # LLM plumbing
    # ------------------------------------------------------------------

    def _check_daily_limit(self) -> None:
        """Check and enforce the daily request limit. Resets at midnight.

        Caller must hold `_llm_lock`.
        """
        today = datetime.now().strftime("%Y-%m-%d")
        if today != self._daily_reset_date:
            self._daily_request_count = 0
            self._daily_reset_date = today

        if self._daily_request_count >= config.MAX_DAILY_REQUESTS:
            raise RateLimitError(
                f"Daily LLM request limit reached ({config.MAX_DAILY_REQUESTS}). "
                f"Resets at midnight.",
                retry_after_seconds=0,
            )

    def _get_llm(self) -> LLMProvider:
        """Lazy-initialize the LLM provider."""
        if self._llm is None:
            self._llm = create_llm_provider()
        return self._llm

    def reset_llm(self) -> None:
        """Drop the provider so the next call picks up new configuration.

        Deliberately does NOT take `_llm_lock`: that lock is held for the whole
        duration of an analysis, so waiting for it would make /reload-config
        hang behind an in-flight LLM call. The assignment is atomic, and an
        analysis already holding a provider reference finishes with it.
        """
        self._llm = None
        logger.info("LLM provider reset. Will reinitialize on next analysis.")

    def get_daily_request_count(self) -> int:
        """Current daily LLM request count.

        Lock-free for the same reason as reset_llm: /health must stay responsive
        while an analysis is running. A concurrent increment only means the
        caller sees a count one request stale.
        """
        today = datetime.now().strftime("%Y-%m-%d")
        if today != self._daily_reset_date:
            self._daily_request_count = 0
            self._daily_reset_date = today
        return self._daily_request_count

    def _call_llm(self, user_prompt: str) -> dict[str, Any]:
        """Sleep for rate limiting, call the provider, count the request.

        Caller must hold `_llm_lock`, and must have called `_check_daily_limit`
        first: the check happens before the call, the increment after it, so a
        failed call does not consume quota.
        """
        llm = self._get_llm()

        # Respect rate limiting sleep
        if config.GROQ_SLEEP > 0:
            time.sleep(config.GROQ_SLEEP)

        response = llm.analyze(SYSTEM_PROMPT, user_prompt)
        self._daily_request_count += 1
        return response

    # ------------------------------------------------------------------
    # Analysis
    # ------------------------------------------------------------------

    def analyze_bug(
        self,
        query: str,
        bug_data: dict[str, Any] | None = None,
        source: str = "live_analysis",
    ) -> dict[str, Any]:
        """
        Full analysis pipeline for a single bug or query.

        Args:
            query: Bug summary or area to analyze.
            bug_data: Full bug record (optional).
            source: Origin tag — "live_analysis", "bulk_analysis", "webhook".

        Returns:
            BugRiskResult-compatible dict.
        """
        with self._llm_lock:
            self._check_daily_limit()

            module_stats = self.calculate_module_stats()

            # Determine risk score
            scored_module = None
            if bug_data:
                module = bug_data.get("component", "Unknown") or "Unknown"
                stats_for_module = module_stats.get(module, {})
                risk_score = self.calculate_risk_score(module, stats_for_module)
            else:
                risk_score, _, matched = self.calculate_risk_for_query(query)
                # The LLM explains the score, and without the name it had to
                # guess whose it is. No loaded module, no score to attribute.
                if matched in module_stats:
                    scored_module = matched

            risk_level = scoring.get_risk_level(risk_score)

            similar_bugs = self.find_similar_bugs(query, n_results=5)

            # One anonymization scope per call. It has to span the whole
            # masking → LLM → unmasking round trip, because the tokens the
            # prompt carries are only meaningful to the mapping that issued
            # them. It must not span more than that: a mapping that outlives
            # the call can write this bug's addresses into the next one's
            # reasoning. Opened inside `_llm_lock`, so no other caller is ever
            # mid-round-trip against a different scope.
            with self._anonymizer.session() as anon:
                if config.ANONYMIZE_DATA:
                    anon_query = anon.anonymize_query(query)
                    anon_bug_data = None
                    if bug_data:
                        anon_bugs = anon.anonymize_bugs([bug_data])
                        anon_bug_data = anon_bugs[0] if anon_bugs else None
                    anon_similar = anon.anonymize_bugs(similar_bugs) if similar_bugs else []
                else:
                    anon_query = query
                    anon_bug_data = bug_data
                    anon_similar = similar_bugs

                user_prompt = build_user_prompt(
                    query=anon_query,
                    risk_score=risk_score,
                    risk_level=risk_level,
                    module_stats=module_stats,
                    similar_bugs=anon_similar,
                    bug_data=anon_bug_data,
                    scored_module=scored_module,
                )

                llm_response = self._call_llm(user_prompt)

                # De-anonymize LLM output (if anonymization was used)
                reasoning = llm_response.get("reasoning", "")
                if config.ANONYMIZE_DATA:
                    reasoning = anon.deanonymize_text(reasoning)

            result = {
                "bug_key": bug_data.get("key") if bug_data else None,
                "query": query,
                "risk_score": risk_score,
                "risk_level": risk_level,
                "reasoning": reasoning,
                "affected_modules": llm_response.get("affected_modules", []),
                "test_scenarios": llm_response.get("test_scenarios", []),
                "recommended_actions": llm_response.get("recommended_actions", []),
                "analyzed_at": datetime.now().isoformat(),
                "source": source,
            }

            # An answer with a field of the wrong type is not saved. The flag is
            # added after the write, so it is never on disk itself.
            result["persisted"] = _llm_fields_are_valid(result) and self._persist(
                result, module_stats
            )

        return result

    def analyze_bug_for_webhook(self, bug_data: dict[str, Any]) -> dict[str, Any]:
        """
        Simplified analysis for webhook-triggered events (no similar bug search).

        The bug is scored as if a sync had just brought it: classified, and
        counted among the loaded bugs in place of its older copy when it has one.
        The count lives in this call only — the loaded bugs, bugs.json and the
        density map keep what the last sync gave them.

        Args:
            bug_data: Bug record from a Jira webhook.

        Returns:
            BugRiskResult-compatible dict.
        """
        with self._llm_lock:
            self._check_daily_limit()

            bug = _as_synced(bug_data)
            others = [b for b in self._bugs if b.get("key") != bug.get("key")]
            module_stats = scoring.calculate_module_stats([*others, bug])
            module = bug["component"]
            risk_score = self.calculate_risk_score(module, module_stats[module])
            risk_level = scoring.get_risk_level(risk_score)

            # One scope per call — same rule as analyze_bug_risk above.
            with self._anonymizer.session() as anon:
                if config.ANONYMIZE_DATA:
                    anon_bugs = anon.anonymize_bugs([bug])
                    anon_bug_data = anon_bugs[0] if anon_bugs else bug
                else:
                    anon_bug_data = bug

                # Webhook prompt skips similar bugs for speed
                user_prompt = build_webhook_prompt(
                    bug_data=anon_bug_data,
                    risk_score=risk_score,
                    risk_level=risk_level,
                    module_stats=module_stats,
                )

                llm_response = self._call_llm(user_prompt)

                reasoning = llm_response.get("reasoning", "")
                if config.ANONYMIZE_DATA:
                    reasoning = anon.deanonymize_text(reasoning)

            result = {
                "bug_key": bug_data.get("key"),
                "query": bug_data.get("summary", ""),
                "risk_score": risk_score,
                "risk_level": risk_level,
                "reasoning": reasoning,
                "affected_modules": llm_response.get("affected_modules", []),
                "test_scenarios": llm_response.get("test_scenarios", []),
                "recommended_actions": llm_response.get("recommended_actions", []),
                "analyzed_at": datetime.now().isoformat(),
                "source": "webhook",
            }

            if not _llm_fields_are_valid(result):
                result["persisted"] = False
                return result

            saved = self._persist(result, self.calculate_module_stats())
            saved_to_webhook_history = self._repository.append_webhook_result(result)
            if not saved_to_webhook_history:
                logger.warning("Webhook result for %s was not persisted.", result["bug_key"])
            # Both files or it does not count: the analysis history feeds the
            # overview and the blind spots, the webhook history the Webhook tab.
            result["persisted"] = saved and saved_to_webhook_history

        return result

    def analyze(
        self,
        bug_key: str | None = None,
        query: str | None = None,
        source: str = "live_analysis",
    ) -> dict[str, Any]:
        """
        Analyze one bug by key, or a free-text area.

        Resolves `bug_key` against the loaded bugs so every caller gets the same
        lookup and the same errors.

        Raises:
            ValueError: if neither bug_key nor query is given.
            BugNotFoundError: if bug_key is not in the loaded data.
        """
        if not bug_key and not query:
            raise ValueError("Provide either 'bug_key' or 'query'.")

        bug_data = None
        resolved_query = query or ""

        if bug_key:
            bug_data = self.get_bug(bug_key)
            if bug_data is None:
                raise BugNotFoundError(bug_key)
            resolved_query = bug_data.get("summary", bug_key)

        return self.analyze_bug(query=resolved_query, bug_data=bug_data, source=source)

    def analyze_bulk(
        self,
        bug_keys: list[str],
        on_progress: Callable[[int, int, str], None] | None = None,
    ) -> dict[str, Any]:
        """
        Analyze several bugs in sequence, with a circuit breaker.

        On the first RateLimitError the run stops immediately and every
        remaining key is reported as skipped — one 429 means the quota is gone,
        so continuing would only burn time and produce more 429s.

        Unknown keys and per-bug failures are skipped without tripping the
        breaker.

        Args:
            bug_keys: Keys to analyze, in order.
            on_progress: Optional callback invoked after each key with
                (index, total, bug_key). Index is 1-based. Exceptions raised by
                the callback are not caught.

        Returns:
            BulkAnalyzeResponse-compatible dict. `results` holds plain result
            dicts; the API layer wraps them in its response model.
        """
        results: list[dict[str, Any]] = []
        skipped_keys: list[str] = []
        circuit_breaker_triggered = False

        # Build lookup map
        bug_map = {bug.get("key"): bug for bug in self.get_bugs()}
        total = len(bug_keys)

        for index, bug_key in enumerate(bug_keys, start=1):
            # Circuit breaker: skip all remaining if triggered
            if circuit_breaker_triggered:
                skipped_keys.append(bug_key)
                if on_progress:
                    on_progress(index, total, bug_key)
                continue

            bug_data = bug_map.get(bug_key)
            if bug_data is None:
                skipped_keys.append(bug_key)
                if on_progress:
                    on_progress(index, total, bug_key)
                continue

            try:
                results.append(
                    self.analyze_bug(
                        query=bug_data.get("summary", bug_key),
                        bug_data=bug_data,
                        source="bulk_analysis",
                    )
                )

            except RateLimitError:
                # CIRCUIT BREAKER: stop immediately on 429
                circuit_breaker_triggered = True
                skipped_keys.append(bug_key)
                logger.warning(
                    "Circuit breaker triggered at bug '%s'. "
                    "Remaining bugs will be skipped.",
                    bug_key,
                )

            except LLMError as e:
                logger.error("LLM error analyzing bug '%s': %s", bug_key, e)
                skipped_keys.append(bug_key)

            except Exception as e:
                logger.exception("Unexpected error analyzing bug '%s': %s", bug_key, e)
                skipped_keys.append(bug_key)

            if on_progress:
                on_progress(index, total, bug_key)

        return {
            "total": total,
            "analyzed": len(results),
            "skipped": len(skipped_keys),
            "results": results,
            "skipped_keys": skipped_keys,
            "circuit_breaker_triggered": circuit_breaker_triggered,
            # False when any result above was not saved; `analyzed` still
            # counts it. Vacuously True when nothing was analyzed.
            "persisted": all(r.get("persisted") for r in results),
        }

    # ------------------------------------------------------------------
    # Detection helpers (no LLM)
    # ------------------------------------------------------------------

    def detect_patterns(
        self,
        similarity_threshold: float = 0.35,
        include_bugs: bool = True,
    ) -> list[dict[str, Any]]:
        """
        Detect bug patterns — groups of similar bugs that may share a root cause.

        Args:
            similarity_threshold: Minimum similarity to group bugs (0-1).
            include_bugs: Keep the full bug objects in each pattern. Callers
                that only render keys pass False to avoid large payloads.

        Returns:
            List of pattern dicts with bug clusters and common keywords.
        """
        from defect_risk_analyzer.pattern_detector import detect_patterns

        patterns = detect_patterns(
            self._bugs, self._vector_store.collection, similarity_threshold
        )
        if not include_bugs:
            for pattern in patterns:
                pattern.pop("bugs", None)
        return patterns

    def find_duplicate_bugs(self, bug: dict[str, Any]) -> list[dict[str, Any]]:
        """Find potential duplicate bugs for a given bug."""
        from defect_risk_analyzer.pattern_detector import find_duplicates

        return find_duplicates(bug, self._vector_store.collection)

    def detect_blind_spots(self) -> dict[str, Any]:
        """Detect blind spots — untested risky areas and neglected bugs."""
        from defect_risk_analyzer.blind_spot_detector import detect_blind_spots

        module_stats = self.calculate_module_stats()
        risk_scores = {
            module_name: self.calculate_risk_score(module_name, stats)
            for module_name, stats in module_stats.items()
        }

        return detect_blind_spots(
            bugs=self._bugs,
            module_stats=module_stats,
            analysis_results=self.get_all_results(),
            risk_scores=risk_scores,
        )

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _persist(self, result: dict[str, Any], module_stats: dict[str, dict]) -> bool:
        """Save an analysis result and refresh the defect density map.

        Returns whether the result was saved. The density map is derived data,
        recomputed on every analysis, so its own failure is only logged.
        """
        saved = self._repository.upsert_result(result)
        if not saved:
            logger.warning(
                "Analysis result for %s was not persisted.", result.get("bug_key") or "query"
            )
        self._update_defect_density(module_stats)
        return saved

    def _update_defect_density(self, module_stats: dict[str, dict]) -> None:
        """Recalculate and save the defect density map."""
        density = {}
        for module_name, stats in module_stats.items():
            score = self.calculate_risk_score(module_name, stats)
            density[module_name] = {
                "bug_density": stats.get("bug_density", 0),
                "total_bugs": stats.get("total_bugs", 0),
                "risk_score": score,
                "risk_level": scoring.get_risk_level(score),
            }
        if not self._repository.save_defect_density(density):
            logger.warning("Defect density map was not persisted.")

    def get_all_results(self) -> list[dict[str, Any]]:
        """All analysis results from disk."""
        return self._repository.load_results()

    def get_webhook_results(self) -> list[dict[str, Any]]:
        """Webhook analysis results from disk."""
        return self._repository.load_webhook_results()

    def get_defect_density(self) -> dict[str, Any]:
        """Defect density map from disk."""
        return self._repository.load_defect_density()
