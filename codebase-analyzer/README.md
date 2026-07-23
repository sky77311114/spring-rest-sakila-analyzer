# Codebase Analyzer (LLM Knowledge Extraction)

Python program that reads the [spring-rest-sakila](https://github.com/codejsha/spring-rest-sakila) repository, processes source files within configurable token budgets, and uses **LangChain** with an OpenAI-compatible chat model to extract structured project knowledge as JSON.

## Approach

### 1. Code reading

- Walks the repository from the project root (parent of `codebase-analyzer/`).
- Includes `.java`, Gradle Kotlin (`.kts`), YAML, properties, and selected XML (e.g. Logback).
- Skips build artifacts (`.gradle`, `build/`), IDE folders, and the analyzer itself.
- Test sources are excluded by default (`ANALYZER_INCLUDE_TESTS=true` to include them).

Each file is loaded as UTF-8 text with a `--- FILE: path ---` header for traceability in prompts.

### 2. Token-aware chunking

- Uses **tiktoken** with the configured model encoding (falls back to `cl100k_base`).
- Groups whole files into chunks until `ANALYZER_MAX_TOKENS_PER_CHUNK` (default **12,000** tokens).
- Splits oversized files line-by-line into parts.
- Optional small overlap between chunks (`ANALYZER_CHUNK_OVERLAP`) to preserve context at boundaries.

This keeps each LLM request within model context limits while covering the full codebase across multiple map steps.

### 3. LLM integration (LangChain)

- **Library:** LangChain (`langchain`, `langchain-openai`, `langchain-core`).
- **Model:** Default `gpt-4o-mini` (override with `OPENAI_MODEL`).
- **Structured output:** Pydantic models via `with_structured_output()` for consistent, machine-readable JSON fields.

**Two-phase pipeline:**

1. **Map:** Each chunk → `ChunkExtraction` (classes, methods, endpoints, hints).
2. **Reduce:** Static metrics + README excerpt + all chunk extractions → final `CodebaseKnowledge` JSON.

Static metrics (file counts, LOC, controller/route stubs, module packages) are computed in Python and passed to the synthesis step so numeric facts stay grounded even when the model summarizes.

### 4. Output schema

Written to `output/knowledge.json`:

| Section | Content |
|--------|---------|
| `project` | Purpose, summary, tech stack, architecture pattern |
| `modules` | Bounded contexts (catalog, store, …) |
| `api_endpoints` | Paths, HTTP methods, controllers |
| `classes_and_methods` | Key types with method signatures and descriptions |
| `complexity` | LOC, file counts, noteworthy aspects |
| `metadata` | Timestamp, model, chunk stats |

See `src/codebase_analyzer/schema.py` for the full Pydantic definitions.

## Best practices

- **Token limits:** Chunking + optional `--max-chunks` cap for cost control.
- **Structured output:** Schema-first extraction reduces free-form JSON parsing errors.
- **Separation of concerns:** `loader`, `chunker`, `static_metrics`, `llm_analyzer`, `schema`, `main`.
- **Deterministic baselines:** `--offline` mode builds JSON from static analysis and README without API calls (useful for CI or dry runs).
- **Secrets:** API keys via environment / `.env` (never committed); see `.env.example`.

## Assumptions and limitations

- **LLM accuracy:** Method descriptions are inferred; signatures should be verified against source for critical use.
- **Java parsing:** Static endpoint detection uses annotation regexes; unusual mapping styles may be missed offline.
- **Cyclomatic complexity:** Not computed automatically; synthesis notes qualitative complexity only.
- **Cost/time:** Full LLM analysis issues one call per chunk plus one synthesis call; large repos increase cost linearly with chunk count.
- **Provider:** Implemented for OpenAI-compatible APIs via `ChatOpenAI`; other providers can be wired with the same LangChain abstraction.

## Setup

```bash
cd codebase-analyzer
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
# source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # Windows
# cp .env.example .env   # Unix
# Edit .env and set OPENAI_API_KEY
```

## Usage

From `codebase-analyzer/` with `PYTHONPATH=src` (or run as module below):

```bash
# Full LLM analysis (requires OPENAI_API_KEY)
python -m codebase_analyzer.main

# Static-only JSON (no API key)
python -m codebase_analyzer.main --offline

# Limit LLM chunk calls during development
python -m codebase_analyzer.main --max-chunks 5

# Custom paths
python -m codebase_analyzer.main --codebase-root .. --output output/knowledge.json
```

On Windows PowerShell:

```powershell
cd "d:\path\to\spring-rest-sakila\codebase-analyzer"
$env:PYTHONPATH = "src"
python -m codebase_analyzer.main --offline
```

## Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | — | Required for LLM mode |
| `OPENAI_MODEL` | `gpt-4o-mini` | Chat model name |
| `ANALYZER_MAX_TOKENS_PER_CHUNK` | `12000` | Token budget per chunk |
| `ANALYZER_MAX_CHUNKS` | unlimited | Cap chunk LLM calls |
| `ANALYZER_INCLUDE_TESTS` | `false` | Include test sources |
| `ANALYZER_OUTPUT` | `output/knowledge.json` | Output file path |

## Project layout

```
codebase-analyzer/
  requirements.txt
  .env.example
  README.md
  output/
    knowledge.json          # generated deliverable
  src/codebase_analyzer/
    config.py               # paths, extensions, limits
    loader.py               # filesystem reader
    chunker.py              # tiktoken chunking
    static_metrics.py       # LOC, controllers, modules
    schema.py               # Pydantic output models
    llm_analyzer.py         # LangChain map/reduce
    offline_builder.py      # non-LLM JSON builder
    main.py                 # CLI entry point
```

## Deliverables (assignment)

1. **Source code:** This directory.
2. **Structured output:** `output/knowledge.json` (regenerate with `main.py`).
3. **Documentation:** This README.
