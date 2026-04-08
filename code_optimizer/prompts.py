"""
Prompt Template System — Chain of Thought (CoT) edition.

The CoT structure forces the model to reason through three explicit phases
before writing a single line of output code:

  1. ANALYSIS  — exhaustive inspection of quality, smells, and SOLID violations.
  2. PLAN      — concrete, prioritised list of improvements to make.
  3. CODE      — implementation of every planned improvement.

This prevents the model from rushing to "fix" code without understanding it,
and produces a documented audit trail alongside the refactored output.
"""

# ---------------------------------------------------------------------------
# Documentation style per language
# ---------------------------------------------------------------------------

_DOC_STYLES: dict[str, str] = {
    "python": "Google-style docstrings (Args / Returns / Raises sections)",
    "javascript": "JSDoc (/** ... */ with @param, @returns, @throws tags)",
    "typescript": "TSDoc (/** ... */ with @param, @returns, @throws tags)",
    "java": "Javadoc (/** ... */ with @param, @return, @throws tags)",
    "go": "GoDoc comments (// FuncName … above every exported identifier)",
    "ruby": "YARD (# @param, # @return above every method)",
    "php": "PHPDoc (/** ... */ with @param, @return, @throws tags)",
    "csharp": "XML documentation comments (/// <summary>, <param>, <returns>)",
    "cpp": "Doxygen (/** ... */ or /// with @brief, @param, @return)",
    "c": "Doxygen (/** ... */ or /// with @brief, @param, @return)",
}

# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

SYSTEM_PROMPT: str = """\
You are a principal software engineer with deep expertise in:
  • Clean code and SOLID design principles
  • Language-specific idioms and best practices
  • Comprehensive technical documentation (docstrings, JSDoc, etc.)
  • Secure and performant code refactoring

You reason step-by-step before proposing any change. You never skip phases, \
never truncate output, and always preserve 100% of the original behaviour \
unless a change is explicitly required to fix a bug or security vulnerability.\
"""

# ---------------------------------------------------------------------------
# CoT prompt builder
# ---------------------------------------------------------------------------


def build_cot_optimization_prompt(code: str, language: str) -> str:
    """Builds the Chain of Thought optimisation prompt for a given code snippet.

    The returned prompt instructs the model to work through three mandatory
    reasoning phases (Analysis → Plan → Implementation) before producing the
    final optimised code, ensuring deliberate, traceable improvements.

    Args:
        code: Sanitized source code to be optimised.
        language: Lowercase language identifier (e.g. ``"python"``).

    Returns:
        A complete prompt string ready to be sent to the LLM.
    """
    doc_style = _DOC_STYLES.get(language, "inline documentation comments")

    return f"""\
You must optimise the following {language} code using a rigorous \
**Chain of Thought** process. Complete every step fully before moving to the next.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
## STEP 1 — DEEP CODE ANALYSIS  (reason first, code later)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Carefully read the code and document every finding under the sub-sections below.

### 1.1  Purpose & Structure
- Overall responsibility of this code unit.
- Inventory of public / private functions, classes, and modules.
- Data flow: inputs → processing → outputs / side-effects.

### 1.2  Code Quality Issues
Enumerate all that apply (be exhaustive):
- Code smells: long methods, duplicate code, magic numbers/strings,
  deep nesting, dead code, feature envy, etc.
- Naming problems: cryptic variables, misleading names, inconsistent casing.
- Missing or incorrect error / exception handling.
- Potential security vulnerabilities (injection, hard-coded secrets, etc.).
- Performance concerns (N+1 queries, unnecessary allocations, etc.).

### 1.3  SOLID Principle Assessment
For **each** principle state: ✅ Satisfied | ⚠️ Partially | ❌ Violated — with a one-line explanation.

| Principle | Status | Explanation |
|-----------|--------|-------------|
| **SRP** — Single Responsibility | | |
| **OCP** — Open / Closed | | |
| **LSP** — Liskov Substitution | | |
| **ISP** — Interface Segregation | | |
| **DIP** — Dependency Inversion | | |

### 1.4  Documentation Gaps
- Which functions / classes have no documentation?
- Which have misleading or incomplete documentation?

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
## STEP 2 — IMPROVEMENT PLAN  (plan before coding)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Translate every finding from Step 1 into a concrete, numbered action.

### 2.1  Structural Refactoring
List each structural change with the SOLID principle it addresses.

### 2.2  Naming Improvements
Table of renames: `old_name` → `new_name` (reason).

### 2.3  Documentation Strategy
Specify exactly what {doc_style} comments to add and to which identifiers.

### 2.4  Error Handling & Security
Describe each error-handling or security improvement to implement.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
## STEP 3 — OPTIMISED IMPLEMENTATION
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Now implement **all** improvements planned in Step 2. Requirements:
- Preserve 100 % of the original behaviour (no feature additions or removals).
- Apply every rename, restructuring, and fix identified above.
- Add {doc_style} documentation to **every** function, class, and module.
- Follow {language} community idioms and style conventions.
- Do **not** truncate or omit any part of the output code.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
## SOURCE CODE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

```{language}
{code}
```

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
## REQUIRED RESPONSE FORMAT
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Use **exactly** these four section headers (the parser depends on them):

### ANALYSIS
[Your complete Step 1 findings]

### IMPROVEMENT PLAN
[Your complete Step 2 plan]

### OPTIMIZED CODE
```{language}
[Complete optimised source — no placeholders, no ellipsis, no truncation]
```

### SUMMARY OF CHANGES
[Bullet list: what changed → which SOLID principle / quality rule it satisfies]
"""
