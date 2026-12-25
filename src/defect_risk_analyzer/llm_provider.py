"""
BYOK LLM Provider — Strategy Pattern for multi-provider support.

Abstract base class `LLMProvider` with concrete implementations:
  - GroqProvider  (openai/gpt-oss-120b)
  - OpenAIProvider (gpt-4o-mini)

Both enforce JSON output mode. Selection via LLM_PROVIDER env var.
Adding a new provider (e.g., Anthropic, Ollama) = one new class + register in factory.
"""

import json
import logging
import re
from abc import ABC, abstractmethod
from typing import Any

from defect_risk_analyzer import config

logger = logging.getLogger(__name__)


# =============================================================================
# Custom Exceptions
# =============================================================================

class RateLimitError(Exception):
    """Raised when the LLM provider returns a 429 rate limit error."""

    def __init__(self, message: str, retry_after_seconds: float = 0) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class LLMError(Exception):
    """General LLM provider error."""
    pass


class LLMKeyError(LLMError):
    """The provider refused the API key: wrong, revoked or expired."""

    def __init__(self, message: str, provider: str) -> None:
        super().__init__(message)
        self.provider = provider


class LLMModelError(LLMError):
    """The provider does not serve the configured model to this key."""

    def __init__(self, message: str, provider: str, model: str) -> None:
        super().__init__(message)
        self.provider = provider
        self.model = model


# =============================================================================
# Abstract Base Class
# =============================================================================

class LLMProvider(ABC):
    """Abstract LLM provider interface."""

    @abstractmethod
    def analyze(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """
        Send prompts to the LLM and return parsed JSON response.

        Args:
            system_prompt: System-level instructions for the LLM.
            user_prompt: User-level prompt with bug data and statistics.

        Returns:
            Parsed JSON dict with risk analysis results.

        Raises:
            RateLimitError: On 429 responses.
            LLMError: On other provider errors; LLMKeyError and LLMModelError
                are the two the user can act on.
        """
        ...

    @abstractmethod
    def test_connection(self) -> bool:
        """
        Test if the provider answers with this key and this model.

        Returns:
            True if it did, False if the request failed for any other reason
            than the two below.

        Raises:
            LLMKeyError: The key was refused.
            LLMModelError: The model is not served.
        """
        ...


def _refusal(provider: str, model: str, error: Exception) -> LLMError | None:
    """`error` as one of the two causes the user can fix, or None.

    Read from the SDK error's status and code, not from its text. The Groq SDK
    hands over the whole response body, the OpenAI SDK its "error" object.
    """
    message = f"{provider} API error: {error}"
    if getattr(error, "status_code", None) == 401:
        return LLMKeyError(message, provider)
    body = getattr(error, "body", None)
    if isinstance(body, dict):
        detail = body.get("error", body)
        if isinstance(detail, dict) and detail.get("code") == "model_not_found":
            return LLMModelError(message, provider, model)
    return None


#: 15 real answers of gpt-oss-120b took 602 tokens on average, reasoning
#: included (2026-12-23); the limit leaves room for a long one.
MAX_ANSWER_TOKENS = 4000


def _parse_answer(response: Any) -> dict[str, Any]:
    """The answer's JSON. One that is empty or cut off says so.

    Raised inside `analyze`'s try, which turns any error into an LLMError with
    this text; without it the user reads a JSON decoder's complaint.
    """
    choice = response.choices[0]
    try:
        return json.loads(choice.message.content or "")
    except ValueError as e:
        if getattr(choice, "finish_reason", None) == "length":
            raise ValueError("the answer was cut off at the token limit") from e
        if not choice.message.content:
            raise ValueError("the answer was empty") from e
        raise


# =============================================================================
# Groq Provider
# =============================================================================

class GroqProvider(LLMProvider):
    """Groq LLM provider, by default with openai/gpt-oss-120b."""

    def __init__(self, api_key: str | None = None) -> None:
        """
        Args:
            api_key: Use this key instead of the configured one. The Settings
                page passes what the user typed, so "Test Connection" validates
                what is on screen rather than what was last saved. Omitted
                everywhere else, which keeps the configured-global path exactly
                as it was.
        """
        try:
            from groq import Groq
        except ImportError as e:
            raise LLMError("groq package is not installed. Run: pip install groq") from e

        api_key = api_key or config.GROQ_API_KEY
        if not api_key:
            raise LLMError("GROQ_API_KEY is not set in .env")

        self._client = Groq(api_key=api_key)
        self._model = config.get_llm_model("groq")

    def analyze(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """Send analysis request to Groq with JSON mode enforced."""
        # The SDK raises this for HTTP 429 and nothing else, so the type decides
        # rather than the text. Imported here, not in __init__, and before the
        # try so a failed import is not reported as an API error.
        from groq import RateLimitError as GroqRateLimitError
        from groq import omit

        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.3,
                # The model's own reasoning is counted in this limit.
                max_completion_tokens=MAX_ANSWER_TOKENS,
                # Known to these models only; any other answers it with a 400.
                reasoning_effort=(
                    "low" if self._model.startswith("openai/gpt-oss-") else omit
                ),
            )
            return _parse_answer(response)

        except GroqRateLimitError as e:
            error_msg = str(e)
            retry_seconds = self._parse_retry_after(error_msg)
            logger.warning(
                "Groq rate limit hit. Retry after %.1f seconds.", retry_seconds
            )
            raise RateLimitError(
                f"Groq rate limit exceeded: {error_msg}",
                retry_after_seconds=retry_seconds,
            ) from e

        except Exception as e:
            error_msg = str(e)
            logger.error("Groq API error: %s", error_msg)
            if refusal := _refusal("Groq", self._model, e):
                raise refusal from e
            raise LLMError(f"Groq API error: {error_msg}") from e

    def test_connection(self) -> bool:
        """Test Groq connection with a minimal request."""
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[{"role": "user", "content": "Say OK"}],
                max_completion_tokens=200,
            )
            # Any answer will do. A reasoning model can spend the whole limit
            # before its first word, and the key and the model are fine then too.
            return bool(response.choices)
        except Exception as e:
            logger.error("Groq connection test failed: %s", e)
            if refusal := _refusal("Groq", self._model, e):
                raise refusal from e
            return False

    @staticmethod
    def _parse_retry_after(error_message: str) -> float:
        """
        Extract retry duration from Groq error messages.
        Handles formats like: "try again in 1m 30s", "try again in 45s"
        """
        total_seconds = 60.0  # Default fallback

        # Pattern: Xm Ys or Xs
        match = re.search(r"(\d+)m\s*(\d+\.?\d*)s", error_message)
        if match:
            minutes = int(match.group(1))
            seconds = float(match.group(2))
            return minutes * 60 + seconds

        match = re.search(r"(\d+\.?\d*)s", error_message)
        if match:
            return float(match.group(1))

        return total_seconds


# =============================================================================
# OpenAI Provider
# =============================================================================

class OpenAIProvider(LLMProvider):
    """OpenAI LLM provider, by default with gpt-4o-mini."""

    def __init__(self, api_key: str | None = None) -> None:
        """See `GroqProvider.__init__` for what `api_key` is for."""
        try:
            from openai import OpenAI
        except ImportError as e:
            raise LLMError("openai package is not installed. Run: pip install openai") from e

        api_key = api_key or config.OPENAI_API_KEY
        if not api_key:
            raise LLMError("OPENAI_API_KEY is not set in .env")

        self._client = OpenAI(api_key=api_key)
        self._model = config.get_llm_model("openai")

    def analyze(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """Send analysis request to OpenAI with JSON mode enforced."""
        # See GroqProvider.analyze for why the import sits here.
        from openai import RateLimitError as OpenAIRateLimitError

        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.3,
                max_tokens=2000,
            )
            return _parse_answer(response)

        except OpenAIRateLimitError as e:
            logger.warning("OpenAI rate limit hit.")
            raise RateLimitError(
                f"OpenAI rate limit exceeded: {e}",
                retry_after_seconds=60.0,
            ) from e

        except Exception as e:
            error_msg = str(e)
            logger.error("OpenAI API error: %s", error_msg)
            if refusal := _refusal("OpenAI", self._model, e):
                raise refusal from e
            raise LLMError(f"OpenAI API error: {error_msg}") from e

    def test_connection(self) -> bool:
        """Test OpenAI connection with a minimal request."""
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[{"role": "user", "content": "Say OK"}],
                max_tokens=5,
            )
            # Any answer will do. A reasoning model can spend the whole limit
            # before its first word, and the key and the model are fine then too.
            return bool(response.choices)
        except Exception as e:
            logger.error("OpenAI connection test failed: %s", e)
            if refusal := _refusal("OpenAI", self._model, e):
                raise refusal from e
            return False


# =============================================================================
# Factory Function
# =============================================================================

_PROVIDERS: dict[str, type[LLMProvider]] = {
    "groq": GroqProvider,
    "openai": OpenAIProvider,
}


def create_llm_provider(
    provider_name: str | None = None,
    api_key: str | None = None,
) -> LLMProvider:
    """
    Factory function — creates the appropriate LLM provider.

    Args:
        provider_name: "groq" or "openai". Defaults to LLM_PROVIDER from .env.
        api_key: Use this key instead of the configured one. Optional, and its
            absence is the pre-existing path — of the three callers, only the
            Settings page's "Test Connection" passes one.

    Returns:
        Configured LLMProvider instance.

    Raises:
        LLMError: If the provider name is unknown or initialization fails, and
            always in the public demo, whatever key is passed or configured.
    """
    if config.DEMO:
        raise LLMError("The public demo makes no LLM calls.")

    name = (provider_name or config.LLM_PROVIDER).lower().strip()

    provider_class = _PROVIDERS.get(name)
    if provider_class is None:
        available = ", ".join(_PROVIDERS.keys())
        raise LLMError(
            f"Unknown LLM provider: '{name}'. Available: {available}"
        )

    # The provider name is safe to log; the key is not, and is not logged here
    # or anywhere else in this module.
    logger.info("Initializing LLM provider: %s", name)
    return provider_class(api_key=api_key)
