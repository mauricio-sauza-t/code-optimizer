"""
Input validation and sanitization module.

Prevents prompt injection attacks and ensures only safe, well-formed
source code files are passed to the LLM.
"""

import re
from pathlib import Path

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

MAX_FILE_SIZE_BYTES = 100_000  # 100 KB — keeps prompt size reasonable

SUPPORTED_EXTENSIONS: dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".ts": "typescript",
    ".java": "java",
    ".go": "go",
    ".rb": "ruby",
    ".php": "php",
    ".cs": "csharp",
    ".cpp": "cpp",
    ".c": "c",
}

# Regex patterns that signal a prompt injection attempt inside the source file.
# These phrases have no legitimate place in source code but are commonly used
# to hijack LLM instructions.
_INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(?:all\s+)?prior\s+(?:instructions|context)", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(?:a|an)\s+", re.IGNORECASE),
    re.compile(r"act\s+as\s+(?:a\s+)?(?:different|new)\s+(?:ai|assistant|model)", re.IGNORECASE),
    re.compile(r"(?:^|\n)\s*system\s*:\s*you\s+are", re.IGNORECASE),
    re.compile(r"new\s+(?:system\s+)?instructions\s*:", re.IGNORECASE),
    re.compile(r"override\s+(?:all\s+)?previous\s+(?:instructions|rules)", re.IGNORECASE),
    re.compile(r"forget\s+(?:all\s+)?previous\s+(?:instructions|context)", re.IGNORECASE),
    re.compile(r"do\s+not\s+follow\s+(?:your\s+)?(?:instructions|guidelines)", re.IGNORECASE),
    re.compile(r"jailbreak", re.IGNORECASE),
    re.compile(r"DAN\s+mode", re.IGNORECASE),
]

# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------


class ValidationError(Exception):
    """Raised when input validation or sanitization fails."""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def validate_file_path(file_path: str) -> Path:
    """Validates that *file_path* is a readable, non-empty, size-bounded file.

    Args:
        file_path: Filesystem path supplied by the user.

    Returns:
        A resolved :class:`pathlib.Path` pointing to the file.

    Raises:
        ValidationError: If the path does not exist, is not a regular file,
            is empty, or exceeds :data:`MAX_FILE_SIZE_BYTES`.
    """
    path = Path(file_path).resolve()

    if not path.exists():
        raise ValidationError(f"File not found: {file_path}")

    if not path.is_file():
        raise ValidationError(f"Path is not a regular file: {file_path}")

    size = path.stat().st_size
    if size == 0:
        raise ValidationError("File is empty.")

    if size > MAX_FILE_SIZE_BYTES:
        raise ValidationError(
            f"File is too large: {size:,} bytes "
            f"(maximum allowed: {MAX_FILE_SIZE_BYTES:,} bytes)."
        )

    return path


def detect_language(path: Path, language_hint: str | None = None) -> str:
    """Resolves the programming language for *path*.

    Args:
        path: Resolved file path.
        language_hint: Optional explicit language override from the CLI flag.

    Returns:
        Lowercase language identifier string (e.g. ``"python"``).

    Raises:
        ValidationError: If the extension is not in :data:`SUPPORTED_EXTENSIONS`
            and no *language_hint* was provided.
    """
    if language_hint:
        return language_hint.lower()

    ext = path.suffix.lower()
    if ext in SUPPORTED_EXTENSIONS:
        return SUPPORTED_EXTENSIONS[ext]

    raise ValidationError(
        f"Cannot detect language from extension '{ext}'. "
        f"Supported extensions: {', '.join(sorted(SUPPORTED_EXTENSIONS))}. "
        "Use --language to specify it manually."
    )


def sanitize_code(code: str) -> str:
    """Sanitizes raw source code to neutralise prompt injection attempts.

    The sanitizer performs the following steps:

    1. Scans for known injection phrases and raises :exc:`ValidationError`
       if any are found, because no legitimate source file should contain them.
    2. Normalises line endings to ``\\n``.
    3. Strips null bytes.

    Args:
        code: Raw UTF-8 source code read from disk.

    Returns:
        Sanitized source code string safe to embed inside an LLM prompt.

    Raises:
        ValidationError: If an injection pattern is detected.
    """
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(code):
            raise ValidationError(
                "Potential prompt injection detected in the source file. "
                f"Matched pattern: '{pattern.pattern}'. "
                "Please ensure the file contains only valid source code."
            )

    code = code.replace("\r\n", "\n").replace("\r", "\n")
    code = code.replace("\x00", "")

    return code


def read_and_validate_file(
    file_path: str,
    language_hint: str | None = None,
) -> tuple[str, str]:
    """Full validation pipeline: path check → language detection → sanitization.

    Args:
        file_path: Path to the source file to process.
        language_hint: Optional language override (bypasses extension detection).

    Returns:
        A ``(sanitized_code, language)`` tuple.

    Raises:
        ValidationError: On any validation or sanitization failure.
    """
    path = validate_file_path(file_path)
    language = detect_language(path, language_hint)

    try:
        raw_content = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ValidationError("File must be UTF-8 encoded text.") from exc

    sanitized_code = sanitize_code(raw_content)
    return sanitized_code, language
