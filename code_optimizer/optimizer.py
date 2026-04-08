"""
Core optimisation orchestrator.

Ties together the prompt builder, LLM client, and response parser into a
single :func:`optimize_code` function that returns a structured
:class:`OptimizationResult`.
"""

import re
from dataclasses import dataclass, field

from .llm import LLMClient
from .prompts import SYSTEM_PROMPT, build_cot_optimization_prompt

# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------


@dataclass
class OptimizationResult:
    """Structured output of a single code optimisation run.

    Attributes:
        analysis: The model's Step-1 analysis (code quality, SOLID assessment).
        improvement_plan: The model's Step-2 improvement plan.
        optimized_code: Extracted, ready-to-use optimised source code.
        summary: Bullet-list summary of changes and the principles they satisfy.
        raw_response: Full, unmodified LLM response for debugging or ``--full``
                      output mode.
    """

    analysis: str
    improvement_plan: str
    optimized_code: str
    summary: str
    raw_response: str = field(repr=False)


# ---------------------------------------------------------------------------
# Response parsing helpers
# ---------------------------------------------------------------------------


def _extract_section(text: str, header: str) -> str:
    """Extract the body of a ``### <header>`` section from *text*.

    Sections are delimited by the next ``###`` heading or end-of-string.

    Args:
        text: Full LLM response text.
        header: Exact section header (e.g. ``"ANALYSIS"``).

    Returns:
        Trimmed section body, or an empty string if the section is absent.
    """
    pattern = rf"###\s+{re.escape(header)}\s*\n(.*?)(?=\n###\s+|\Z)"
    match = re.search(pattern, text, re.DOTALL)
    return match.group(1).strip() if match else ""


def _extract_code_block(text: str, language: str) -> str:
    """Extract source code from the first fenced code block in *text*.

    Tries a language-tagged block first (`` ```python … ``` ``), then falls
    back to a generic block (`` ``` … ``` ``), and finally returns *text*
    verbatim if neither is found.

    Args:
        text: Text that may contain a fenced code block.
        language: Language tag to look for (e.g. ``"python"``).

    Returns:
        Extracted source code string without the fence delimiters.
    """
    for pattern in (
        rf"```{re.escape(language)}\n(.*?)```",
        r"```\w*\n(.*?)```",
        r"```(.*?)```",
    ):
        match = re.search(pattern, text, re.DOTALL)
        if match:
            return match.group(1).strip()

    return text.strip()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def optimize_code(
    code: str,
    language: str,
    llm_client: LLMClient,
) -> OptimizationResult:
    """Run the full CoT optimisation pipeline on *code*.

    Builds the Chain-of-Thought prompt, calls the LLM, and parses the
    structured response into an :class:`OptimizationResult`.

    Args:
        code: Sanitised source code to optimise.
        language: Programming language identifier (e.g. ``"python"``).
        llm_client: Configured LLM backend to use for generation.

    Returns:
        A populated :class:`OptimizationResult` instance.

    Raises:
        Any exception raised by *llm_client.complete* propagates unchanged so
        the CLI layer can handle and surface it appropriately.
    """
    prompt = build_cot_optimization_prompt(code, language)
    raw_response = llm_client.complete(system=SYSTEM_PROMPT, prompt=prompt)

    analysis = _extract_section(raw_response, "ANALYSIS")
    improvement_plan = _extract_section(raw_response, "IMPROVEMENT PLAN")
    optimized_code_section = _extract_section(raw_response, "OPTIMIZED CODE")
    summary = _extract_section(raw_response, "SUMMARY OF CHANGES")

    # The OPTIMIZED CODE section contains a fenced block — extract just the code.
    optimized_code = _extract_code_block(optimized_code_section, language)

    return OptimizationResult(
        analysis=analysis,
        improvement_plan=improvement_plan,
        optimized_code=optimized_code,
        summary=summary,
        raw_response=raw_response,
    )
