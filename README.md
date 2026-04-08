# code-optimizer

AI-powered CLI that takes a dirty or undocumented source file and returns a refactored version following **SOLID principles** with comprehensive technical documentation (docstrings, JSDoc, etc.).

Uses a **Chain of Thought (CoT)** prompt strategy: the model is forced to fully analyse the code and write an improvement plan before touching a single line — producing traceable, reasoned changes rather than blind rewrites.

---

## How it works

```
Input file  →  Validator  →  CoT Prompt  →  Claude API  →  Optimised file
```

**CoT phases inside every prompt:**

1. **ANALYSIS** — inventories the code, identifies smells, and assesses each SOLID principle.
2. **IMPROVEMENT PLAN** — concrete, numbered list of changes before any code is written.
3. **OPTIMIZED CODE** — full implementation of every planned improvement + documentation.
4. **SUMMARY OF CHANGES** — bullet list mapping each change to the principle it satisfies.

---

## Requirements

- Python 3.10+
- An [Anthropic API key](https://console.anthropic.com/)

---

## Installation

```bash
# 1. Clone / enter the project
cd code-optimizer

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Install the CLI
pip install -e .

# 5. Set your API key
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY
```

---

## Usage

```
code-optimizer [OPTIONS] INPUT_FILE
```

### Options

| Flag | Short | Description |
|---|---|---|
| `--language LANG` | `-l` | Override auto-detected language |
| `--model MODEL` | `-m` | Claude model (`opus`, `sonnet`, `haiku`, or a full model ID) |
| `--verbose` | `-v` | Print analysis + plan to stderr alongside the code |
| `--full-response` | `-f` | Output the raw LLM response (analysis + plan + code) |
| `--version` | | Show version and exit |
| `--help` | | Show help and exit |

The optimised file is **always auto-saved** beside the source file as
`{name}_optimized_{hash8}{ext}` (e.g. `user_service_optimized_a3f92b1c.py`).
The 8-character hash is derived from the output content, so re-running with a
different model produces a distinct file instead of overwriting the previous one.

### Examples

```bash
# Optimise a Python file (auto-saved + printed to stdout)
code-optimizer examples/python/user_service.py

# See the full CoT reasoning alongside the code
code-optimizer examples/javascript/order_processor.js --verbose

# Use the more powerful Opus model
code-optimizer legacy_module.py --model opus

# Dump the complete raw LLM response for inspection
code-optimizer messy.ts --full-response > full_output.md
```

---

## Supported Languages

| Extension | Language |
|---|---|
| `.py` | Python (Google-style docstrings) |
| `.js` | JavaScript (JSDoc) |
| `.ts` | TypeScript (TSDoc) |
| `.java` | Java (Javadoc) |
| `.go` | Go (GoDoc) |
| `.rb` | Ruby (YARD) |
| `.php` | PHP (PHPDoc) |
| `.cs` | C# (XML doc comments) |
| `.cpp` | C++ (Doxygen) |
| `.c` | C (Doxygen) |

---

## Security

- **Prompt injection prevention** — the validator scans every input file for known injection phrases (e.g. "ignore previous instructions") and rejects the file before it reaches the API.
- **SQL injection** — example files deliberately include SQL injection vulnerabilities so you can verify the tool detects and fixes them.
- **File size limit** — inputs are capped at 100 KB to prevent oversized prompts.
- **Parameterised queries only** — the validator itself never interpolates user input into shell commands or SQL.
- **API key via environment** — the key is never hard-coded; it is read from `ANTHROPIC_API_KEY` or a `.env` file.

---

## Switching AI Provider

The LLM layer is designed around a simple protocol in `code_optimizer/llm.py`.
Adding a new provider is a three-step process — no other file needs to change.

### Step 1 — Install the provider's SDK

```bash
# OpenAI example
pip install openai
```

Add it to `requirements.txt` too:
```
openai>=1.0.0
```

### Step 2 — Implement the `LLMClient` protocol

Open `code_optimizer/llm.py` and add a new class that implements the single
`complete(system, prompt) -> str` method:

```python
# OpenAI example
import os
from openai import OpenAI

class OpenAIClient:
    DEFAULT_MODEL = "gpt-4o"

    def __init__(self, model: str | None = None) -> None:
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise ValueError(
                "OpenAI API key not found. Set the OPENAI_API_KEY environment variable."
            )
        self.model = model or self.DEFAULT_MODEL
        self._client = OpenAI(api_key=api_key)

    def complete(self, system: str, prompt: str) -> str:
        response = self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user",   "content": prompt},
            ],
            max_tokens=8192,
        )
        return response.choices[0].message.content
```

### Step 3 — Register it in the factory

Still in `llm.py`, add your provider to the `create_llm_client` factory:

```python
def create_llm_client(provider: str = "anthropic", model: str | None = None) -> LLMClient:
    if provider == "anthropic":
        return AnthropicClient(model=model)
    if provider == "openai":           # ← add this
        return OpenAIClient(model=model)
    raise ValueError(f"Unsupported LLM provider: '{provider}'.")
```

### Step 4 — Set the env variable and run

```bash
# .env
OPENAI_API_KEY=sk-...
```

To make `openai` the default, change the `provider` default in `create_llm_client`
from `"anthropic"` to `"openai"`, or pass it explicitly from `cli.py`.

> The same pattern works for any provider that exposes a chat-completion style
> API (Google Gemini, Mistral, Ollama, etc.) — just adapt the SDK calls inside
> `complete()`.

---

## Project Structure

```
code-optimizer/
├── code_optimizer/
│   ├── __init__.py      # Package metadata
│   ├── cli.py           # Click CLI entry point
│   ├── prompts.py       # CoT prompt templates
│   ├── validator.py     # Input validation & sanitization
│   ├── optimizer.py     # Orchestration & response parsing
│   └── llm.py           # Anthropic client abstraction
├── examples/
│   ├── python/
│   │   └── user_service.py       # Dirty Python file to test
│   └── javascript/
│       └── order_processor.js    # Dirty JS file to test
├── .env.example
├── pyproject.toml
├── requirements.txt
└── README.md
```

---

## Available Models

| Alias | Model ID |
|---|---|
| `opus` | `claude-opus-4-6` |
| `sonnet` (default) | `claude-sonnet-4-6` |
| `haiku` | `claude-haiku-4-5-20251001` |
