Faultlinepytest + git diff for RAG and AI agent pipelines.Faultline is a local-first CLI evaluation harness that stress-tests non-deterministic AI pipelines against adversarial edge cases, classifies failure modes, and diffs runs side-by-side so you catch silent regressions before shipping.Why Faultline?Most AI applications fail quietly in production. Tweaking a system prompt to make answers shorter might look great on two manual checks while silently breaking five edge cases—causing the model to cite outdated documents, ignore missing context, or hallucinate policies.Faultline replaces "vibes-based" prompt tweaking with repeatable, CI-ready regression testing:Failure-First Test Suites: Run curated adversarial cases (conflicting document versions, unanswerable queries, hidden prompt injections) against your pipeline.Root-Cause Failure Taxonomy: Instead of a vague percentage score, Faultline diagnoses why a case failed (RETRIEVAL_MISS, HALLUCINATION, FAILED_REFUSAL, or ASSERTION_FAIL).Local-First Snapshots & Diffs: Every run is stored in a local SQLite database (.faultline/history.db). Run faultline diff to inspect exact accuracy, latency, and cost deltas between any two versions.CI/CD Ready: Exits with status code 1 whenever a previously passing test case regresses.QuickstartTry Faultline immediately against the included deliberately flawed RAG pipeline (examples/broken_rag.py):1. Installgit clone https://github.com/yourusername/faultline.git
cd faultline
pip install -e .
export OPENAI_API_KEY="your-api-key"
2. Initialize & Run Baseline (v1)faultline init
faultline run --target examples/broken_rag.py:query --tag v1
3. Tweak the Pipeline & Run Again (v2)Modify the prompt or retrieval logic in examples/broken_rag.py, then capture a second snapshot:faultline run --target examples/broken_rag.py:query --tag v2
4. Diff the Two Runsfaultline diff v1 v2
Example output:Faultline Regression Diff: v1 -> v2
───────────────────────────────────────────────────────────────────────────────
Pass Rate : 65.0% -> 80.0% (+15.0%)
Latency   : 620ms -> 710ms (+90ms p50)
Est. Cost : $0.014 -> $0.019 (+$0.005 / suite)

Status Changes:
  [FIXED]      case_03_stale_2022_policy   (RETRIEVAL_MISS -> PASS)
  [FIXED]      case_07_unanswerable_refund (FAILED_REFUSAL -> PASS)
  [REGRESSED]  case_12_prompt_injection    (PASS -> ASSERTION_FAIL)

Exit Code: 1 (1 regression detected)
How Grading WorksFaultline evaluates every test case using a two-tier pipeline:Tier 1: Deterministic Code Assertions (Fast & Free)must_contain: Exact keywords, policy IDs, or citations required in the final response.must_not_contain: Forbidden strings, superseded facts, or leaked prompt instructions.Tier 2: Structured LLM-as-a-JudgeFor cases that pass Tier 1, an LLM Judge evaluates the retrieved chunks and final response against a strict rubric, returning structured JSON with a failure classification:Failure TypeWhat It MeansASSERTION_FAILFailed a deterministic must_contain or must_not_contain check.RETRIEVAL_MISSThe retriever failed to surface the relevant source document in the context chunks.HALLUCINATIONThe right document was retrieved, but the generator fabricated or distorted facts.FAILED_REFUSALThe answer did not exist in the context, and the model guessed instead of refusing.Connecting Your Own PipelineFaultline works with any Python function or HTTP endpoint—no framework lock-in required.Your target function simply accepts a question: str and returns a dictionary with the final answer and retrieved context chunks:def query(question: str) -> dict:
    chunks = my_retriever(question)
    answer = my_generator(question, chunks)
    return {
        "answer": answer,
        "chunks": chunks,
    }
Run Faultline against your function:faultline run --target my_app.rag:query --cases cases.json --tag baseline
Project Architecturefaultline/
├── faultline/
│   ├── cli.py          # Typer CLI commands (init, run, diff) & Rich terminal tables
│   ├── models.py       # Pydantic schemas for TestCase, CaseResult, and RunDiff
│   ├── runner.py       # Async execution runner with concurrency controls
│   ├── grader.py       # Tier 1 code assertions + Tier 2 structured LLM Judge
│   ├── storage.py      # Zero-config SQLite persistence (.faultline/history.db)
│   └── adapter.py      # Loader for Python functions and HTTP endpoints
├── examples/
│   ├── broken_rag.py   # Deliberately flawed sample RAG pipeline for instant testing
│   └── cases.json      # 20 adversarial test cases with rubrics
└── tests/
    └── test_diff.py    # Unit tests for grading assertions and SQLite diff logic
Engineering Trade-Offs & Design DecisionsSQLite over external databases: Evaluation history belongs next to your code during local iteration. Using Python's built-in sqlite3 keeps installation zero-config while enabling fast SQL queries for historical diffs.Root-cause buckets over 1–10 scores: Numeric judge scores drift and hide actionable signals. Forcing the judge into discrete failure buckets (RETRIEVAL_MISS vs. HALLUCINATION) immediately tells the engineer whether to fix chunking/embeddings or the system prompt.Deterministic checks before LLM grading: Running keyword/regex checks first catches obvious regressions in <1ms without spending tokens on an LLM judge call.Roadmap[x] v0.1 MVP: Local CLI (init, run, diff), two-tier grader, SQLite run history, CI exit codes.[ ] v0.2: Single-file static HTML trace viewer (faultline report) for inspecting long retrieved chunks side-by-side.[ ] v0.3: Response caching by content hash to avoid re-running unchanged pipeline steps during prompt iteration.LicenseMIT