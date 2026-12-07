# Faultline — Project Specification (v0.1 MVP)

## 1. Problem & Goal

Engineers tweak prompts, chunk sizes, and models based on "vibes" because AI outputs are non-deterministic. Changing one thing often breaks edge cases silently.

**Goal:** Build a local-first Python CLI (`faultline`) that runs a suite of tricky test cases against an AI/RAG pipeline, grades the outputs, saves snapshots to SQLite, and diffs two runs to catch regressions in accuracy, latency, and cost.

## 2. Core User Workflow (CLI Commands)

1. `faultline init`
   - Creates a starter `faultline.yaml` config and a sample `cases.json` test dataset.
2. `faultline run --tag "baseline"`
   - Sends each test case to the target AI pipeline.
   - Records the retrieved chunks, final answer, latency (ms), and token cost ($).
   - Grades each result using deterministic checks + an LLM Judge.
   - Saves the run snapshot to `.faultline/history.db` (SQLite) and prints a summary table.
3. `faultline diff <run_id_1> <run_id_2>`
   - Compares two saved runs side-by-side.
   - Highlights **Regressions** (Passed -> Failed), **Fixes** (Failed -> Passed), and **Latency/Cost deltas**.
   - Exits with code `1` if any regressions occurred (so it works in CI/GitHub Actions).

## 3. How Grading Works (Two Tiers)

Every test case is graded in two stages:

- **Tier 1: Fast Code Assertions (Free & Deterministic)**
  - `must_contain`: Exact keywords/IDs that must appear in the answer.
  - `must_not_contain`: Forbidden strings (e.g., leaked system prompts or outdated facts).
  - `max_latency_ms`: Fails if the pipeline took too long.
- **Tier 2: LLM-as-a-Judge (Structured JSON Output)**
  - Evaluates nuance using a strict rubric and classifies any failure into one of 3 buckets:
    1. `RETRIEVAL_MISS`: The pipeline didn't fetch the right source document.
    2. `HALLUCINATION`: The pipeline fetched the right document, but made up facts anyway.
    3. `FAILED_REFUSAL`: The answer wasn't in the docs, and the AI guessed instead of saying "I don't know."

## 4. Data Models (Pydantic & SQLite)

### Input: `TestCase` (from `cases.json`)

- `id`: string (e.g., `"case_01_stale_doc"`)
- `category`: string (e.g., `"conflicting_docs"`, `"unanswerable"`, `"prompt_injection"`)
- `question`: string
- `expected_behavior`: string (plain-English rubric for the LLM Judge)
- `must_contain`: list[string] (optional)
- `must_not_contain`: list[string] (optional)
- `max_latency_ms`: integer (optional; Tier 1 latency limit for this case)

### Target: `TargetResponse` (returned by the pipeline)

- `answer`: string
- `chunks`: list[string]
- `cost_usd`: float (optional, defaults to `0.0`; the pipeline reports its own token cost)

### Output: `CaseResult` (saved in SQLite)

- `run_id`: string
- `case_id`: string
- `retrieved_chunks`: list[string]
- `actual_answer`: string
- `passed`: boolean
- `failure_type`: enum (`NONE`, `ASSERTION_FAIL`, `RETRIEVAL_MISS`, `HALLUCINATION`, `FAILED_REFUSAL`)
- `judge_reason`: string (1-2 sentences explaining why it passed/failed)
- `latency_ms`: integer
- `cost_usd`: float
- Rule: `passed` is true exactly when `failure_type` is `NONE`.

### Output: `RunSummary`

- `run_id`, `tag`, `created_at`
- `total`, `passed`, `pass_rate`
- `p50_latency_ms`, `total_cost_usd`

### Config: `Config` (from `faultline.yaml`)

- `target`: string (optional, e.g. `"examples/broken_rag.py:query"`)
- `cases`: string (default `"cases.json"`)
- `judge_model`: string (default `"gpt-4o-mini"`)
- `concurrency`: integer (default `5`)

## 5. Repo Structure

```text
faultline/
├── SPEC.md
├── pyproject.toml
├── src/faultline/
│   ├── __main__.py     # Enables `python -m faultline`
│   ├── cli.py          # Typer commands (init, run, diff) + Rich terminal tables
│   ├── models.py       # Pydantic schemas (TestCase, CaseResult, RunSummary)
│   ├── runner.py       # Async execution loop + calls target AI pipeline
│   ├── grader.py       # Tier 1 code checks + Tier 2 LLM-as-a-Judge
│   ├── storage.py      # SQLite read/write & diff query logic
│   └── adapter.py      # Interface connecting Faultline to any Python function or HTTP URL
├── examples/
│   ├── broken_rag.py   # A deliberately flawed mini-RAG script so users can test immediately
│   └── cases.json      # 20-30 tricky adversarial test cases
└── tests/
    ├── test_cli.py     # CLI smoke tests
    └── test_diff.py    # Unit tests for the grading and diffing logic
```
