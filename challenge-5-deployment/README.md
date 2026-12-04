# challenge-5-deployment

**Cymbal Store Customer Service Assistant** built with Google ADK (`adk_python`), evaluated on a Gemini-generated evaluation dataset, deployed to **Agent Platform (Agent Runtime)**, and registered with **Gemini Enterprise** so end users can invoke it directly using natural language.
Agent generated with `agents-cli` version `1.12.0`.

## Deployment & Registration Summary

| Resource | Details |
| :--- | :--- |
| **GCP Project** | `qwiklabs-gcp-04-7e3f04f32ddc` (`477857119994`) |
| **Model** | `gemini-3.8-flash` (`GOOGLE_CLOUD_LOCATION=global`) |
| **Agent Runtime Deployment** | `projects/477857119994/locations/us-central1/reasoningEngines/7936274104653447168` (`challenge-5-deployment`) |
| **Gemini Enterprise App** | `Cymbal Gemini Enterprise` (`projects/477857119994/locations/global/collections/default_collection/engines/cymbal-gemini-enterprise`) |
| **Registered Agent** | `Cymbal Store Customer Service` (`projects/477857119994/locations/global/collections/default_collection/engines/cymbal-gemini-enterprise/assistants/default_assistant/agents/16076033992732238456`, ADK mode, `ENABLED`) |

---

## Verification Screenshots

### 1. Gemini Enterprise Workspace — Natural Language User Questions & Responses
End-user verification in the live Gemini Enterprise interface (`Cymbal Store Customer Service` answering customer questions about return windows, refund timelines, express shipping cutoffs, and hardware warranty exclusions):

![Gemini Enterprise Chat Verification](./screenshots/04-gemini-enterprise-chat-verification.png)

### 2. Google Cloud Console — Agent Deployed on Agent Platform (Agent Runtime)
`challenge-5-deployment` (`google-adk`, `us-central1`, telemetry enabled) running on Agent Runtime in `qwiklabs-gcp-04-7e3f04f32ddc`:

![Agent Platform Deployment in Cloud Console](./screenshots/02-agent-platform-deployment-console.png)

### 3. Google Cloud Console — Agent Registered in Gemini Enterprise
`Cymbal Store Customer Service` (`16076033992732238456`, type `Agent Engine`, state `Enabled`) registered in the `Cymbal Gemini Enterprise` app:

![Gemini Enterprise Registration in Cloud Console](./screenshots/03-gemini-enterprise-registration-console.png)

### 4. Local ADK Agent Playground Verification
Pre-deployment interactive verification in `agents-cli playground` confirming `lookup_customer_service_faq` tool invocation and grounded responses:

![Local Agent Playground Verification](./screenshots/01-local-playground.png)

---

## Architecture & Evaluation

- **Agent ([`app/agent.py`](./app/agent.py))**: Single `Agent` (`challenge_5_deployment`, `gemini-3.8-flash`) wrapped in `App(name="app", root_agent=root_agent)` with instructions requiring tool-grounded responses and privacy/scope guardrails.
- **Customer Service FAQ Tool ([`app/tools.py`](./app/tools.py))**: `lookup_customer_service_faq(query)` providing authoritative policy answers across five customer service topics (`returns`, `shipping`, `warranty`, `orders`, and `support`).
- **Gemini Evaluation Dataset Generator ([`scripts/generate_eval_dataset.py`](./scripts/generate_eval_dataset.py))**: Uses `google-genai` structured output (`gemini-3.8-flash`) to generate 5 customer service scenarios in [`tests/eval/datasets/basic-dataset.json`](./tests/eval/datasets/basic-dataset.json).
- **Evaluation Results (`agents-cli eval run`)**:
  - `custom_response_quality`: **`5.0000 / 5.0`** (`5/5` cases passed)
  - `faq_tool_called`: **`1.0000 / 1.0`** (`5/5` cases invoked `lookup_customer_service_faq`)
  - Saved grade report: [`artifacts/grade_results/results_20261204_085745.json`](./artifacts/grade_results/results_20261204_085745.json)
- **Unit & Integration Tests (`uv run pytest tests/unit tests/integration`)**: **`9/9` passed** (unit tests, SSE streaming, A2A JSON-RPC + agent card, and `/api/stream_reasoning_engine`).

---

## Project Structure

```text
challenge-5-deployment/
├── app/
│   ├── agent.py                          # Root customer service ADK agent
│   ├── tools.py                          # Deterministic customer service FAQ tool
│   ├── fast_api_app.py                   # FastAPI + A2A + Reasoning Engine adapter server
│   └── app_utils/                        # Session, telemetry, and A2A helpers
├── artifacts/                            # Saved evaluation traces and grade reports
├── screenshots/                          # Gemini Enterprise, Cloud Console, and Playground screenshots
├── scripts/
│   └── generate_eval_dataset.py          # Gemini structured-output eval dataset generator
├── tests/
│   ├── eval/                             # Evaluation dataset & custom metric config
│   ├── unit/                             # Unit tests for FAQ lookup & agent wiring
│   └── integration/                      # Live Runner, SSE, A2A, and Reasoning Engine E2E tests
├── deployment_metadata.json              # Recorded Agent Runtime deployment metadata
├── Dockerfile                            # Container image spec built by Agent Runtime
└── pyproject.toml                        # Project dependencies
```

---

## Reproducibility Commands

```bash
cd challenge-5-deployment

# 1. Install dependencies & lint
agents-cli install
agents-cli lint

# 2. Generate evaluation dataset with Gemini & run evaluation
uv run python scripts/generate_eval_dataset.py
agents-cli eval run --project qwiklabs-gcp-04-7e3f04f32ddc

# 3. Run unit & integration tests
uv run pytest tests/unit tests/integration -v

# 4. Test locally in Agent Playground
agents-cli playground

# 5. Deploy to Agent Platform (Agent Runtime)
agents-cli deploy --project qwiklabs-gcp-04-7e3f04f32ddc --region us-central1

# 6. Register with Gemini Enterprise
agents-cli publish gemini \
  --gemini-app-id projects/477857119994/locations/global/collections/default_collection/engines/cymbal-gemini-enterprise \
  --project-id qwiklabs-gcp-04-7e3f04f32ddc \
  --display-name "Cymbal Store Customer Service" \
  --description "Answers customer service questions about Cymbal Store returns, refunds, shipping, warranties, order changes, and support hours." \
  --tool-description "Use this agent for Cymbal Store customer service questions about returns, refunds, shipping, warranties, orders, and support hours."
```
