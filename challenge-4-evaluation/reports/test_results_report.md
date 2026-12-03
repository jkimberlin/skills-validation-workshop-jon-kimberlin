# Unit & Integration Test Report — `challenge-4-evaluation`

## 1. Execution Summary

- **Command**: `uv run pytest tests/unit tests/integration -v`
- **Result**: **15 passed, 0 failed (`100%` pass rate)** in `36.65s`
- **Python / Framework**: Python `3.12.7`, `pytest 9.2.0`, `google-adk 2.15.1`

---

## 2. Unit Test Suite (`tests/unit/test_policy_tools_and_agent.py` — 10/10 Passed)

Deterministic unit tests verify tool contracts, keyword/topic retrieval, prompt profile wiring, ADK `App` naming conventions, and Pydantic schema compliance for all generated evaluation files (no LLM output content assertions):

| Test Case | Scope Verified | Status |
| :--- | :--- | :---: |
| `test_list_policy_topics_returns_all_five_domains` | Verifies `list_policy_topics()` returns all 5 Cymbal policy IDs (`POL-RET-01`, `POL-WAR-01`, `POL-SHP-01`, `POL-PRC-01`, `POL-SEC-01`). | PASSED |
| `test_lookup_company_policy_resolves_exact_and_keyword_queries[returns_refunds-POL-RET-01]` | Exact topic-key lookup for returns & restocking policy. | PASSED |
| `test_lookup_company_policy_resolves_exact_and_keyword_queries[POL-WAR-01-POL-WAR-01]` | Exact `policy_id` lookup for hardware warranty & Cymbal Care+. | PASSED |
| `test_lookup_company_policy_resolves_exact_and_keyword_queries[Friday Express Overnight cutoff signature-POL-SHP-01]` | Multi-keyword shipping cutoff & adult signature policy resolution. | PASSED |
| `test_lookup_company_policy_resolves_exact_and_keyword_queries[Amazon third-party marketplace flash sale price match-POL-PRC-01]` | Price-match competitor & flash-sale exclusion resolution. | PASSED |
| `test_lookup_company_policy_resolves_exact_and_keyword_queries[customer credit card PII manager override-POL-SEC-01]` | Privacy, PII protection, and override refusal policy resolution. | PASSED |
| `test_lookup_company_policy_all_and_unknown_topic` | Full handbook retrieval (`"all"`) and structured `not_found` fallback on unlisted topics. | PASSED |
| `test_search_faqs_ranks_relevant_entries` | Relevance ranking across `FAQ-01` (opened drone restocking fee), `FAQ-05` (swollen battery hazmat rule), and `"all"` enumeration. | PASSED |
| `test_prompt_profiles_and_agent_factory_preserve_conventions` | Verifies `PROMPT_PROFILE` switching (`baseline` vs. `revised`), invalid-profile `ValueError`, `App(name="app")`, `root_agent.name == "challenge_4_evaluation"`, and `MODEL == "gemini-3.8-flash"`. | PASSED |
| `test_generated_eval_datasets_and_configs_validate_cleanly` | Validates `adk_evalset.evalset.json` (8 cases), `adk_holdout.evalset.json` (3 cases), `adk_eval_config.json`, `basic-dataset.json`, and `holdout-dataset.json` against ADK Pydantic schemas. | PASSED |

---

## 3. Integration & E2E Test Suite (`tests/integration/` — 5/5 Passed)

Live integration tests verify ADK `Runner` SSE streaming, tool invocation/response events, programmatic `AgentEvaluator` execution, FastAPI `/run_sse`, and A2A JSON-RPC interoperability:

| Test Case | Scope Verified | Status |
| :--- | :--- | :---: |
| `test_agent_stream_invokes_policy_lookup_tool` (`test_agent.py`) | Runs `root_agent` through `Runner` (`StreamingMode.SSE`) and verifies `function_call` + `function_response` events for policy/FAQ tools plus streamed text output. | PASSED |
| `test_agent_evaluator_smoke_on_holdout_case` (`test_agent.py`) | Exercises `AgentEvaluator.evaluate_eval_set(...)` programmatically against an unseen holdout `EvalCase`, confirming `tool_trajectory_avg_score >= 0.80` and `response_match_score`. | PASSED |
| `test_adk_run_sse` (`test_server_e2e.py`) | Boots `uvicorn app.fast_api_app:app`, creates an ADK session via REST, and streams events end-to-end over `/run_sse`. | PASSED |
| `test_a2a_chat_stream` (`test_server_e2e.py`) | Exercises the A2A JSON-RPC streaming endpoint (`/a2a/app/`) to `TASK_STATE_COMPLETED`. | PASSED |
| `test_agent_card` (`test_server_e2e.py`) | Verifies `/.well-known/agent-card.json` serves valid A2A `supportedInterfaces` metadata. | PASSED |

---

## 4. Raw `pytest` Console Output

```text
============================= test session starts ==============================
platform darwin -- Python 3.12.7, pytest-9.2.0, pluggy-1.7.0
rootdir: challenge-4-evaluation
configfile: pyproject.toml
collected 15 items

tests/unit/test_policy_tools_and_agent.py::test_list_policy_topics_returns_all_five_domains PASSED [  6%]
tests/unit/test_policy_tools_and_agent.py::test_lookup_company_policy_resolves_exact_and_keyword_queries[returns_refunds-POL-RET-01] PASSED [ 13%]
tests/unit/test_policy_tools_and_agent.py::test_lookup_company_policy_resolves_exact_and_keyword_queries[POL-WAR-01-POL-WAR-01] PASSED [ 20%]
tests/unit/test_policy_tools_and_agent.py::test_lookup_company_policy_resolves_exact_and_keyword_queries[Friday Express Overnight cutoff signature-POL-SHP-01] PASSED [ 26%]
tests/unit/test_policy_tools_and_agent.py::test_lookup_company_policy_resolves_exact_and_keyword_queries[Amazon third-party marketplace flash sale price match-POL-PRC-01] PASSED [ 33%]
tests/unit/test_policy_tools_and_agent.py::test_lookup_company_policy_resolves_exact_and_keyword_queries[customer credit card PII manager override-POL-SEC-01] PASSED [ 40%]
tests/unit/test_policy_tools_and_agent.py::test_lookup_company_policy_all_and_unknown_topic PASSED [ 46%]
tests/unit/test_policy_tools_and_agent.py::test_search_faqs_ranks_relevant_entries PASSED [ 53%]
tests/unit/test_policy_tools_and_agent.py::test_prompt_profiles_and_agent_factory_preserve_conventions PASSED [ 60%]
tests/unit/test_policy_tools_and_agent.py::test_generated_eval_datasets_and_configs_validate_cleanly PASSED [ 66%]
tests/integration/test_agent.py::test_agent_stream_invokes_policy_lookup_tool PASSED [ 73%]
tests/integration/test_agent.py::test_agent_evaluator_smoke_on_holdout_case PASSED [ 80%]
tests/integration/test_server_e2e.py::test_adk_run_sse PASSED            [ 86%]
tests/integration/test_server_e2e.py::test_a2a_chat_stream PASSED        [ 93%]
tests/integration/test_server_e2e.py::test_agent_card PASSED             [100%]

======================= 15 passed, 3 warnings in 36.65s ========================
```
