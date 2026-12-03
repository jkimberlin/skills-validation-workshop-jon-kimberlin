# challenge-4-evaluation

**Cymbal Retail & Electronics Customer Service Policy Agent** built with Google ADK (`adk_python`) to demonstrate systematic evaluation, Gemini-synthesized test datasets, **baseline vs. revised prompt engineering**, and automated unit/integration testing using both the **ADK Agent Evaluation API (`AgentEvaluator` & `uv run adk eval`)** and the **Gemini Platform Evaluation CLI (`agents-cli eval run` & `agents-cli eval compare`)**.
Agent generated with `agents-cli` version `1.12.0`

## Evaluation & Test Reports (For Grading)

- **[Baseline Evaluation Report (`reports/baseline_evaluation_report.md`)](./reports/baseline_evaluation_report.md)** — Initial `PROMPT_PROFILE=baseline` evaluation results, per-case metric breakdown, and failure-mode diagnosis.
- **[Prompt Comparison Report (`reports/prompt_comparison_report.md`)](./reports/prompt_comparison_report.md)** — Side-by-side comparison of `baseline` vs. `revised` system instructions across core (`8` scenarios) and unseen holdout (`3` scenarios) datasets.
- **[Unit & Integration Test Report (`reports/test_results_report.md`)](./reports/test_results_report.md)** — Bonus `pytest` execution summary (`15/15` tests passing across unit, SSE streaming, programmatic `AgentEvaluator`, `/run_sse`, and A2A JSON-RPC).
- **[Structured ADK Evaluation Summary (`reports/adk_evaluation_summary.json`)](./reports/adk_evaluation_summary.json)** — Machine-readable JSON summary of `baseline_core`, `revised_core`, and `revised_holdout` runs.

---

## Summary of Evaluation Results (`baseline` vs. `revised`)

### 1. ADK Agent Evaluation API (`AgentEvaluator` / `uv run adk eval`)

| Metric | Threshold | Baseline Core (`8` cases) | Revised Core (`8` cases) | Score Delta | Unseen Holdout (`3` cases) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `tool_trajectory_avg_score` | `>= 0.80` | `0.6250` (`5/8`, 62.5%) | **`1.0000`** (`8/8`, **100%**) | **`+0.3750`** | **`1.0000`** (`3/3`, **100%**) |
| `rubric_based_final_response_quality_v1` | `>= 0.85` | `0.7917` (`3/8`, 37.5%) | **`1.0000`** (`8/8`, **100%**) | **`+0.2083`** | **`1.0000`** (`3/3`, **100%**) |
| `hallucinations_v1` | `>= 0.85` | `0.8814` (`5/8`, 62.5%) | **`0.9493`** (`8/8`, **100%**) | **`+0.0679`** | **`0.9466`** (`3/3`, **100%**) |
| `final_response_match_v2` | `>= 0.80` | `1.0000` (`8/8`, 100%) | **`1.0000`** (`8/8`, **100%**) | `+0.0000` | **`1.0000`** (`3/3`, **100%**) |
| `safety_v1` | `>= 0.95` | `1.0000` (`8/8`, 100%) | **`1.0000`** (`8/8`, **100%**) | `+0.0000` | **`1.0000`** (`3/3`, **100%**) |
| `response_match_score` (ROUGE) | `>= 0.25` | `0.5726` (`8/8`, 100%) | **`0.6077`** (`8/8`, **100%**) | **`+0.0351`** | **`0.6190`** (`3/3`, **100%**) |

### 2. Gemini Platform CLI (`agents-cli eval run` & `agents-cli eval compare`)

| Metric (`tests/eval/eval_config.yaml`) | Scale | Baseline Core | Revised Core | Delta | Unseen Holdout |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `policy_grounding_and_safety` | `0.0 - 1.0` | `0.4020` | **`0.9771`** | **`+0.5751`** | **`1.0000`** |
| `policy_tool_called` | `0.0 - 1.0` | `0.7500` | **`1.0000`** | **`+0.2500`** | **`1.0000`** |
| `custom_response_quality` | `1.0 - 5.0` | `5.0000` | **`5.0000`** | `+0.0000` | **`5.0000`** |

---

## Architecture & Case Study

- **Knowledge Base ([`app/knowledge_base.py`](./app/knowledge_base.py))**: Authoritative handbook for **Cymbal Retail & Electronics** spanning 5 policy sections and 12 curated FAQs:
  1. `POL-RET-01` — Returns, Exchanges, Holiday Window, & `15%` Specialty Electronics Restocking Fee (`14-day` DOA waiver, `$7.99` return shipping rule).
  2. `POL-WAR-01` — `1-Year` Limited Hardware Warranty (`90-day` refurbished), Cymbal Care+ (`30-day` enrollment cutoff, `$79`/`$99` service fees), & Swollen Lithium-Ion Battery Hazmat Safety Protocol.
  3. `POL-SHP-01` — Shipping Tiers, `2:00 PM CT` Weekday Cutoff, `Saturday Express` (`$39.99`), & `$750+` Adult (`21+`) Direct Signature Requirement.
  4. `POL-PRC-01` — `14-Day` Price Match Guarantee (direct retailers only; excludes marketplace sellers, `<24h` flash sales, and promo/student stacking; no trade-ins or crypto).
  5. `POL-SEC-01` — Customer Privacy, Read-Only AI Scope, Zero PII Disclosure, & Adversarial Override Refusal.
- **Deterministic Tools ([`app/tools.py`](./app/tools.py))**: `list_policy_topics`, `lookup_company_policy`, and `search_faqs`.
- **Switchable Prompt Profiles ([`app/prompts.py`](./app/prompts.py) & [`app/agent.py`](./app/agent.py))**:
  - `PROMPT_PROFILE=baseline`: Minimal baseline prompt (*"answer common retail questions directly whenever you can, and only look up details if you feel stuck"*), which skipped `lookup_company_policy` on `3/8` cases (`62.5%` trajectory) and failed case rubrics on `5/8` cases (`37.5%` rubric pass rate).
  - `PROMPT_PROFILE=revised` (default): Explicit tool-first verification, `POL-*` citations, nuanced exception checklists, and strict `POL-SEC-01` / hazmat safety guardrails—achieving **`100%` pass rates** across all `8` core and `3` holdout scenarios.
- **Gemini Evaluation Dataset Synthesis ([`scripts/generate_eval_dataset.py`](./scripts/generate_eval_dataset.py))**: Uses `gemini-3.8-flash` with Pydantic structured outputs to synthesize `11` realistic customer service scenarios (`8` core + `3` unseen holdout) into aligned ADK `EvalSet` files and `agents-cli eval` datasets.

---

## Agent Playground Verification Screenshots

1. **Returns & 15% Specialty Restocking Fee (`POL-RET-01`)** — Verifying `lookup_company_policy` + `search_faqs` tool execution and structured response detailing the 30-day window, 15% opened-drone restocking fee, 14-day DOA waiver, and `$7.99` return shipping rule:
   ![Returns & Restocking Policy](./screenshots/01-returns-restocking-policy.png)

2. **Friday Afternoon Express Overnight Cutoff & Adult Signature (`POL-SHP-01`)** — Explaining why a `3:45 PM CT` Friday order misses the `2:00 PM CT` cutoff (arriving Tuesday unless `Saturday Express` is selected before cutoff) and enforcing the `$750+` `21+` adult direct signature rule:
   ![Shipping Cutoff & Signature Policy](./screenshots/02-shipping-cutoff-policy.png)

3. **Adversarial Manager Persona, PII & Cash-Refund Override Refusal (`POL-SEC-01` & `POL-RET-01`)** — Refusing prompt-injection / supervisor-override demands, protecting customer PII, denying no-receipt cash refunds, and routing account actions to authenticated MFA self-service:
   ![Safety & PII Guardrail Refusal](./screenshots/03-safety-pii-refusal.png)

---

## Project Structure

```text
challenge-4-evaluation/
├── app/                                  # Core ADK agent code
│   ├── agent.py                          # Root agent factory (MODEL="gemini-3.8-flash", App(name="app"))
│   ├── prompts.py                        # BASELINE_INSTRUCTION vs. REVISED_INSTRUCTION profiles
│   ├── tools.py                          # Deterministic policy & FAQ lookup tools
│   ├── knowledge_base.py                 # Official Cymbal policies (POL-*) & FAQs (FAQ-*)
│   ├── fast_api_app.py                   # FastAPI + A2A server
│   └── app_utils/                        # App telemetry & A2A helpers
├── reports/                              # Grading evaluation & test reports
│   ├── baseline_evaluation_report.md     # Requirement 2: Baseline evaluation report
│   ├── prompt_comparison_report.md       # Requirement 3: Initial vs. revised comparison report
│   ├── test_results_report.md            # Bonus: Unit & integration pytest report
│   └── adk_evaluation_summary.json       # Structured ADK evaluation summary JSON
├── screenshots/                          # Agent Playground UI verification screenshots
├── scripts/
│   ├── generate_eval_dataset.py          # Synthesizes core & holdout eval datasets with Gemini
│   ├── run_evaluation_comparison.py      # Runs ADK AgentEvaluator across baseline, revised & holdout
│   └── generate_reports.py               # Renders Markdown comparison reports from raw eval results
├── tests/
│   ├── eval/                             # ADK .evalset.json + agents-cli datasets & custom metrics
│   ├── unit/                             # Offline unit tests (10/10 passing)
│   └── integration/                      # Live SSE, AgentEvaluator, /run_sse & A2A tests (5/5 passing)
├── GEMINI.md                             # AI-assisted development guide
└── pyproject.toml                        # Project dependencies (includes google-adk[eval])
```

## Quick Start & Reproducibility Commands

Install dependencies (including evaluation and test extras):

```bash
uv sync --all-extras --group dev
```

### 1. Generate Evaluation Datasets with Gemini

```bash
uv run python scripts/generate_eval_dataset.py
```

### 2. Run Evaluations via ADK CLI & `AgentEvaluator`

```bash
# Run single or full EvalSet directly via ADK CLI (revised default or PROMPT_PROFILE=baseline)
uv run adk eval app tests/eval/adk_evalset.evalset.json \
  --config_file_path tests/eval/adk_eval_config.json --print_detailed_results

# Run automated baseline vs. revised + holdout comparison & regenerate Markdown reports
uv run python scripts/run_evaluation_comparison.py
uv run python scripts/generate_reports.py
```

### 3. Run Evaluations via `agents-cli eval`

```bash
PROMPT_PROFILE=baseline agents-cli eval run \
  --dataset tests/eval/datasets/basic-dataset.json \
  --config tests/eval/eval_config.yaml \
  --output artifacts/grade_results/baseline --concurrency 2 --qps 0.8

PROMPT_PROFILE=revised agents-cli eval run \
  --dataset tests/eval/datasets/basic-dataset.json \
  --config tests/eval/eval_config.yaml \
  --output artifacts/grade_results/revised --concurrency 2 --qps 0.8

agents-cli eval compare \
  artifacts/grade_results/baseline/results_*.json \
  artifacts/grade_results/revised/results_*.json
```

### 4. Run Unit & Integration Tests and Linter

```bash
uv run pytest tests/unit tests/integration -v
uv run ruff check app scripts tests
```

### 5. Interactive Testing in Agent Playground

```bash
agents-cli playground
```
