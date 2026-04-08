"""
CLI entry point.

Exposes the ``code-optimizer`` command via Click. All flags are optional;
the only required argument is the path to the source file.

Usage examples
--------------
  code-optimizer messy.py
  code-optimizer service.js -o service_clean.js --verbose
  code-optimizer legacy.py -o refactored.py --model opus --full-response
"""

import hashlib
import sys
from pathlib import Path

import click
from dotenv import load_dotenv

from .llm import create_llm_client, _AVAILABLE_MODELS
from .optimizer import OptimizationResult, optimize_code
from .validator import SUPPORTED_EXTENSIONS, ValidationError, read_and_validate_file

# Load .env from the current working directory (or any parent) at import time.
load_dotenv()

_SUPPORTED_LANGS = sorted(set(SUPPORTED_EXTENSIONS.values()))
_MODEL_HELP = (
    "Claude model to use. "
    f"Aliases: {', '.join(_AVAILABLE_MODELS)}. "
    "Defaults to claude-sonnet-4-6."
)

# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------


def _section(title: str, body: str) -> str:
    """Renders a titled section block for verbose output."""
    bar = "─" * 60
    return f"\n{bar}\n  {title}\n{bar}\n{body}\n"


def _format_verbose(result: OptimizationResult) -> str:
    """Assembles the full verbose output (analysis + plan + code + summary)."""
    parts: list[str] = []
    if result.analysis:
        parts.append(_section("ANALYSIS", result.analysis))
    if result.improvement_plan:
        parts.append(_section("IMPROVEMENT PLAN", result.improvement_plan))
    parts.append(_section("OPTIMIZED CODE", result.optimized_code))
    if result.summary:
        parts.append(_section("SUMMARY OF CHANGES", result.summary))
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# CLI command
# ---------------------------------------------------------------------------


@click.command(name="code-optimizer")
@click.argument("input_file", metavar="INPUT_FILE", type=click.Path(readable=True))
@click.option(
    "--language", "-l",
    type=click.Choice(_SUPPORTED_LANGS, case_sensitive=False),
    default=None,
    help="Override auto-detected language.",
)
@click.option(
    "--model", "-m",
    default=None,
    help=_MODEL_HELP,
)
@click.option(
    "--verbose", "-v",
    is_flag=True,
    default=False,
    help="Print analysis and improvement plan to stderr alongside the code.",
)
@click.option(
    "--full-response", "-f",
    is_flag=True,
    default=False,
    help="Output the raw, unformatted LLM response (overrides --verbose).",
)
@click.version_option(version="1.0.0", prog_name="code-optimizer")
def optimize(
    input_file: str,
    language: str | None,
    model: str | None,
    verbose: bool,
    full_response: bool,
) -> None:
    """Optimise and document a source code file using AI.

    Reads INPUT_FILE, analyses it for SOLID violations, code smells, and
    documentation gaps via a Chain-of-Thought prompt, then auto-saves the
    refactored version beside the source file as
    {name}_optimized_{hash8}{ext}.

    \b
    Examples:
      code-optimizer messy.py
      code-optimizer service.js --verbose
      code-optimizer legacy.py --model opus --full-response
    """
    # ── 1. Validate input ──────────────────────────────────────────────────
    try:
        click.echo(f"[1/3] Reading and validating '{input_file}'...", err=True)
        code, detected_language = read_and_validate_file(input_file, language)
    except ValidationError as exc:
        click.secho(f"Validation error: {exc}", fg="red", err=True)
        sys.exit(1)

    click.echo(f"      Language: {detected_language}", err=True)

    # ── 2. Initialise LLM client ───────────────────────────────────────────
    try:
        click.echo("[2/3] Connecting to Claude API...", err=True)
        llm_client = create_llm_client(model=model)
    except ValueError as exc:
        click.secho(f"Configuration error: {exc}", fg="red", err=True)
        sys.exit(1)

    # ── 3. Run optimisation ────────────────────────────────────────────────
    try:
        click.echo(
            "[3/3] Analysing and optimising (this may take 30–60 s)...",
            err=True,
        )
        result = optimize_code(code, detected_language, llm_client)
    except Exception as exc:  # noqa: BLE001
        click.secho(f"LLM error: {exc}", fg="red", err=True)
        sys.exit(1)

    # ── 4. Persist result ─────────────────────────────────────────────────
    save_path = _build_output_path(input_file, result.optimized_code)
    save_path.write_text(result.optimized_code, encoding="utf-8")
    click.secho(f"\nOptimised code saved to: {save_path}", fg="green", err=True)

    # Echo to stdout so the result is still pipeable.
    if full_response:
        click.echo(result.raw_response)
    elif verbose:
        click.echo(_format_verbose(result))
    else:
        click.echo(result.optimized_code)

    if result.summary and not full_response:
        click.echo(_section("SUMMARY OF CHANGES", result.summary), err=True)


# ---------------------------------------------------------------------------
# Output path helper
# ---------------------------------------------------------------------------


def _build_output_path(input_file: str, optimized_code: str) -> Path:
    """Derive the auto-save path for an optimised file.

    Strategy (in order):
    1. Same directory as the source file → ``{stem}_optimized_{hash8}{suffix}``
    2. If the source directory is not writable, fall back to
       ``examples/`` in the current working directory.

    The 8-character hash comes from the optimised content so re-running on
    the same source after different prompts or models produces distinct files.

    Args:
        input_file: Original source file path supplied by the user.
        optimized_code: The optimised source code string.

    Returns:
        A :class:`pathlib.Path` ready for writing.
    """
    src = Path(input_file).resolve()
    content_hash = hashlib.sha256(optimized_code.encode()).hexdigest()[:8]
    filename = f"{src.stem}_optimized_{content_hash}{src.suffix}"

    # Prefer saving next to the source file.
    candidate = src.parent / filename
    try:
        candidate.parent.mkdir(parents=True, exist_ok=True)
        # Quick writability probe.
        probe = candidate.parent / f".write_probe_{content_hash}"
        probe.touch()
        probe.unlink()
        return candidate
    except OSError:
        pass

    # Fallback: examples/ in the current working directory.
    fallback = Path.cwd() / "examples" / filename
    fallback.parent.mkdir(parents=True, exist_ok=True)
    return fallback


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    """Package entry-point called by ``pyproject.toml``."""
    optimize()


if __name__ == "__main__":
    main()
