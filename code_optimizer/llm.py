"""
LLM client abstraction layer.

Provides a thin, swappable interface over the Anthropic Claude API.
The :class:`LLMClient` protocol defines the contract so alternative
providers can be added without touching the optimiser logic.
"""

import os
from typing import Protocol, runtime_checkable

import anthropic

# ---------------------------------------------------------------------------
# Protocol (interface)
# ---------------------------------------------------------------------------


@runtime_checkable
class LLMClient(Protocol):
    """Minimal interface that every LLM backend must satisfy."""

    def complete(self, system: str, prompt: str) -> str:
        """Send *prompt* with a *system* instruction and return the response text.

        Args:
            system: System-level instruction that frames the model's behaviour.
            prompt: User-turn message containing the task.

        Returns:
            The model's text response.
        """
        ...


# ---------------------------------------------------------------------------
# Anthropic implementation
# ---------------------------------------------------------------------------

_AVAILABLE_MODELS = {
    "opus": "claude-opus-4-6",
    "sonnet": "claude-sonnet-4-6",
    "haiku": "claude-haiku-4-5-20251001",
}

DEFAULT_MODEL = "claude-sonnet-4-6"
MAX_TOKENS = 8_192


class AnthropicClient:
    """Claude API client.

    Reads the API key from the ``ANTHROPIC_API_KEY`` environment variable
    (or a ``.env`` file loaded by the CLI entry-point).

    Args:
        api_key: Optional explicit key; falls back to the environment variable.
        model: Model identifier or shorthand alias (``opus``, ``sonnet``,
               ``haiku``). Defaults to :data:`DEFAULT_MODEL`.

    Raises:
        ValueError: If no API key can be found.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
    ) -> None:
        resolved_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not resolved_key:
            raise ValueError(
                "Anthropic API key not found. "
                "Set the ANTHROPIC_API_KEY environment variable "
                "or add it to a .env file in the project root."
            )

        raw_model = model or DEFAULT_MODEL
        self.model: str = _AVAILABLE_MODELS.get(raw_model, raw_model)
        self._client = anthropic.Anthropic(api_key=resolved_key)

    def complete(self, system: str, prompt: str) -> str:
        """Send a completion request to Claude.

        Args:
            system: System prompt defining the assistant's role and constraints.
            prompt: User message containing the CoT optimisation task.

        Returns:
            The assistant's full text response.

        Raises:
            anthropic.APIError: On network or API-level failures.
        """
        message = self._client.messages.create(
            model=self.model,
            max_tokens=MAX_TOKENS,
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
        return message.content[0].text


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------


def create_llm_client(
    provider: str = "anthropic",
    model: str | None = None,
) -> LLMClient:
    """Instantiate the appropriate LLM client for *provider*.

    Args:
        provider: Backend identifier. Currently only ``"anthropic"`` is
                  supported.
        model: Optional model override forwarded to the client constructor.

    Returns:
        A configured :class:`LLMClient` instance.

    Raises:
        ValueError: If *provider* is not recognised.
    """
    if provider == "anthropic":
        return AnthropicClient(model=model)

    raise ValueError(
        f"Unsupported LLM provider: '{provider}'. "
        "Currently supported providers: anthropic."
    )
