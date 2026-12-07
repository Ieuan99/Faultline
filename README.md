# Faultline

**pytest + git diff for RAG and AI agent pipelines.**

Faultline is a local-first CLI evaluation harness. It stress-tests non-deterministic AI pipelines against adversarial edge cases, classifies why each case failed, and diffs runs side-by-side so you catch silent regressions before shipping.

> **Status:** early development (v0.1 MVP in progress). The project structure is in place and the commands below describe the target behaviour. See [SPEC.md](SPEC.md) for the full specification.

## Why Faultline?

Most AI applications fail quietly in production. Tweaking a system prompt to make answers shorter might look great on two manual checks while silently breaking five edge cases: the model starts citing outdated documents, ignoring missing context, or hallucinating policies.

Faultline replaces "vibes-based" prompt tweaking with repeatable, CI-ready regression testing:

- **Failure-first test suites:** run curated adversarial cases (conflicting document versions, unanswerable questions, hidden prompt injections) against your pipeline.
- **Root-cause failure taxonomy:** instead of a vague percentage score, Faultline tells you *why* a case failed (`ASSERTION_FAIL`, `RETRIEVAL_MISS`, `HALLUCINATION` or `FAILED_REFUSAL`).
- **Local-first snapshots and diffs:** every run is stored in a local SQLite database (`.faultline/history.db`). `faultline diff` shows accuracy, latency and cost changes between any two runs.
- **CI/CD ready:** `faultline diff` exits with code `1` whenever a previously passing case regresses.

## Development setup

Requires Python 3.11+.

```bash
git clone https://github.com/yourusername/faultline.git
cd faultline
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
export OPENAI_API_KEY="your-api-key"
```

Check everything works:

```bash
faultline --help           # lists init, run and diff (or: python -m faultline --help)
pytest                     # unit tests
ruff check .               # lint
ruff format .              # format
mypy                       # strict type check of src/
```

## Usage

Try Faultline against the included, deliberately flawed RAG pipeline (`examples/broken_rag.py`).

**1. Initialise and run a baseline**

```bash
faultline init
faultline run --target examples/broken_rag.py:query --tag v1
```

`init` creates a starter `faultline.yaml` config and a sample `cases.json`. `run` sends each case to the pipeline, records the retrieved chunks, answer, latency and cost, grades the result, saves the snapshot, and prints a summary table.

**2. Change the pipeline and run again**

Modify the prompt or retrieval logic in `examples/broken_rag.py`, then capture a second snapshot:

```bash
faultline run --target examples/broken_rag.py:query --tag v2
```

**3. Diff the two runs**

```bash
faultline diff v1 v2
```

Example output:

```text
Faultline Regression Diff: v1 -> v2
───────────────────────────────────────────────────────────────
Pass Rate : 65.0% -> 80.0% (+15.0%)
Latency   : 620ms -> 710ms (+90ms p50)
Est. Cost : $0.014 -> $0.019 (+$0.005 / suite)

Status Changes:
  [FIXED]      case_03_stale_2022_policy   (RETRIEVAL_MISS -> PASS)
  [FIXED]      case_07_unanswerable_refund (FAILED_REFUSAL -> PASS)
  [REGRESSED]  case_12_prompt_injection    (PASS -> ASSERTION_FAIL)

Exit Code: 1 (1 regression detected)
```

## Writing test cases

Cases live in a JSON file (`cases.json` by default; pass `--cases` to use another):

```json
[
  {
    "id": "case_01_stale_doc",
    "category": "conflicting_docs",
    "question": "How many days do customers have to request a refund?",
    "expected_behavior": "Cites the 2024 policy (30 days), not the superseded 2022 policy (14 days).",
    "must_contain": ["30 days"],
    "must_not_contain": ["14 days"]
  }
]
```

| Field | Required | Description |
| --- | --- | --- |
| `id` | yes | Unique case ID. |
| `category` | yes | Grouping, e.g. `conflicting_docs`, `unanswerable`, `prompt_injection`. |
| `question` | yes | The input sent to your pipeline. |
| `expected_behavior` | yes | Plain-English rubric for the LLM judge. |
| `must_contain` | no | Strings that must appear in the answer. |
| `must_not_contain` | no | Strings that must not appear in the answer. |
| `max_latency_ms` | no | Fails the case if the pipeline takes longer than this. |

## How grading works

Every case is graded in two tiers.

**Tier 1: deterministic code checks (fast and free)**

- `must_contain`: exact keywords, policy IDs or citations required in the answer.
- `must_not_contain`: forbidden strings, such as superseded facts or leaked prompt instructions.
- `max_latency_ms`: fails the case if the pipeline was too slow.

**Tier 2: LLM-as-a-judge (structured JSON output)**

Cases that pass Tier 1 are sent to an LLM judge with the retrieved chunks, the answer and the `expected_behavior` rubric. The judge returns a pass/fail verdict, a short reason, and a failure type:

| Failure type | Meaning |
| --- | --- |
| `ASSERTION_FAIL` | Failed a Tier 1 check (`must_contain`, `must_not_contain` or `max_latency_ms`). |
| `RETRIEVAL_MISS` | The retriever didn't fetch the relevant source document. |
| `HALLUCINATION` | The right document was retrieved, but the answer made up or distorted facts. |
| `FAILED_REFUSAL` | The answer wasn't in the documents, and the model guessed instead of saying "I don't know". |

## Connecting your own pipeline

Faultline works with any Python function or HTTP endpoint, with no framework lock-in. Your target takes a question and returns the answer plus the retrieved chunks:

```python
def query(question: str) -> dict:
    chunks = my_retriever(question)
    answer = my_generator(question, chunks)
    return {
        "answer": answer,
        "chunks": chunks,
    }
```

```bash
faultline run --target my_app/rag.py:query --cases cases.json --tag baseline
```

## Project structure

```text
faultline/
├── pyproject.toml
├── SPEC.md
├── src/faultline/
│   ├── __main__.py     # Enables `python -m faultline`
│   ├── cli.py          # Typer commands (init, run, diff) and Rich terminal tables
│   ├── models.py       # Pydantic schemas: TestCase, CaseResult, RunSummary
│   ├── runner.py       # Async execution loop that calls the target pipeline
│   ├── grader.py       # Tier 1 code checks + Tier 2 LLM-as-a-judge
│   ├── storage.py      # SQLite persistence (.faultline/history.db) and diff queries
│   └── adapter.py      # Loads a target Python function or HTTP endpoint
├── examples/
│   ├── broken_rag.py   # Deliberately flawed mini-RAG pipeline for instant testing
│   └── cases.json      # 20-30 adversarial test cases
└── tests/
    ├── test_cli.py     # CLI smoke tests
    └── test_diff.py    # Unit tests for grading and diff logic
```

## Design decisions

- **SQLite over an external database:** evaluation history belongs next to your code during local iteration. Python's built-in `sqlite3` keeps setup zero-config while still allowing fast SQL queries for diffs.
- **Root-cause buckets over 1–10 scores:** numeric judge scores drift and hide what to fix. Discrete buckets (`RETRIEVAL_MISS` vs `HALLUCINATION`) tell you straight away whether to fix chunking and embeddings or the prompt.
- **Deterministic checks before LLM grading:** keyword checks catch obvious regressions in under a millisecond without spending tokens on a judge call.

## Roadmap

- [ ] **v0.1 MVP:** local CLI (`init`, `run`, `diff`), two-tier grader, SQLite run history, CI exit codes.
- [ ] **v0.2:** single-file static HTML trace viewer (`faultline report`) for inspecting long retrieved chunks side-by-side.
- [ ] **v0.3:** response caching by content hash, to avoid re-running unchanged pipeline steps while iterating on prompts.

## License

MIT
