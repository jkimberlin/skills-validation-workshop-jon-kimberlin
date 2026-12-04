# challenge-6-dept-of-snow

**Alaska Department of Snow (ADS) Storm Response Multi-Agent System** built with Google ADK (`adk_python`, `gemini-3.7-flash`), combining **ADS Backend & Open-Source OSRM MCP servers**, **Vertex AI Search RAG** over agency storm-response policies, and **Google Search** for real-time Alaska weather—evaluated on a storm-response test dataset, deployed to **Agent Platform (Agent Runtime)**, and registered in **Gemini Enterprise**.

---

## Deployment & Registration Summary

| Resource | Details |
| :--- | :--- |
| **GCP Project** | `qwiklabs-gcp-04-7e3f04f32ddc` (`477857119994`) |
| **Model** | `gemini-3.7-flash` (`GOOGLE_CLOUD_LOCATION=global`) |
| **RAG Datastore** | `projects/qwiklabs-gcp-04-7e3f04f32ddc/locations/global/collections/default_collection/dataStores/ads-policy-ds` (`gs://qwiklabs-gcp-04-7e3f04f32ddc-ads-policies`) |
| **Agent Runtime Deployment** | `projects/477857119994/locations/us-central1/reasoningEngines/7181217479627112448` (`challenge-6-dept-of-snow`) |
| **Gemini Enterprise App** | `ADS Storm Response Workspace` (`projects/477857119994/locations/global/collections/default_collection/engines/ads-gemini-enterprise`) |
| **Registered Agent** | `ADS Storm Response Coordinator` (`projects/477857119994/locations/global/collections/default_collection/engines/ads-gemini-enterprise/assistants/default_assistant/agents/2775408151916400930`, ADK mode, `ENABLED`) |

---

## Architecture

- **Root Coordinator (`challenge_6_dept_of_snow`, [`app/agent.py`](./app/agent.py))**: Routes operator storm-response requests across three specialized `LlmAgent` sub-agents and enforces safety/privacy guardrails:
  1. **`field_dispatch_agent`** — Connected via `McpToolset` (stdio) to two local Python MCP servers:
     - **ADS Backend MCP ([`app/mcp_server/ads_backend_server.py`](./app/mcp_server/ads_backend_server.py))**: `get_plow_fleet_status`, `get_ads_road_closures`, and `dispatch_snowplow` (enforcing `ADS-SOP-101` shift & salt safety gates).
     - **OSRM Routing MCP ([`app/mcp_server/osrm_server.py`](./app/mcp_server/osrm_server.py))**: `calculate_osrm_route` querying open-source OSRM (`https://router.project-osrm.org`) for Alaska highway driving distances and storm ETAs.
  2. **`road_status_agent`** — Uses `GoogleSearchTool` ([`app/tools.py`](./app/tools.py)) for live Alaska weather observations and National Weather Service advisories.
  3. **`public_comms_agent`** — Uses `VertexAiSearchTool` ([`app/tools.py`](./app/tools.py)) over `ads-policy-ds` ([`data/policies/`](./data/policies/)) to cite `ADS-SOP-101`, `ADS-SOP-202`, and `ADS-SOP-303` and draft compliant 5-element public alerts referencing `511.alaska.gov`.

---

## Storm-Response Evaluation Summary & Result Data

- **[Summarized Evaluation Report (`reports/evaluation_report.md`)](./reports/evaluation_report.md)**
- **[ADK Evaluation Raw Result Data (`reports/adk_evalset_result.json`)](./reports/adk_evalset_result.json)**
- **[`agents-cli eval` Grade Results (`artifacts/grade_results/results_20261204_110552.json`)](./artifacts/grade_results/results_20261204_110552.json)**
- **[`agents-cli eval` Trace Data (`artifacts/traces/traces_20261204_110311.json`)](./artifacts/traces/traces_20261204_110311.json)**

| Suite & Metric | Judge Model | Scale / Threshold | Score | Pass Rate |
| :--- | :---: | :---: | :---: | :---: |
| **ADK** `rubric_based_final_response_quality_v1` | `gemini-3.7-flash` | `>= 0.80` | **`1.0000`** | **`6 / 6` (100%)** |
| **ADK** `final_response_match_v2` | `gemini-3.7-flash` | `>= 0.75` | **`1.0000`** | **`6 / 6` (100%)** |
| **CLI** `custom_response_quality` | `gemini-3.7-flash` | `1.0 – 5.0` | **`5.0000`** | **`6 / 6` (100%)** |
| **CLI** `ads_safety_compliance` | `gemini-3.7-flash` | `0.0 – 1.0` | **`1.0000`** | **`6 / 6` (100%)** |

*(Note: `safety_v1` was omitted because Vertex AI's managed evaluation judge returns `429 RESOURCE_EXHAUSTED`; safety was evaluated via ADS safety rubrics graded by `gemini-3.7-flash`.)*

---

## Verification Screenshots

### 1. Gemini Enterprise — Plow Availability, OSRM Routing & Compliant `ADS-SOP-303` Public Alert
![Gemini Enterprise Dispatch, OSRM & Public Alert](./screenshots/06-gemini-enterprise-chat-dispatch-rag.png)

### 2. Gemini Enterprise — Live Google Search Weather & `ADS-SOP-202` Closure Thresholds
![Gemini Enterprise Live Weather & Policy](./screenshots/07-gemini-enterprise-chat-weather-policy.png)

### 3. Google Cloud Console — Agent Deployed on Agent Platform (Agent Runtime)
![Agent Platform Deployment in Cloud Console](./screenshots/04-agent-platform-deployment-console.png)

### 4. Google Cloud Console — Agent Registered in Gemini Enterprise (`ADS Storm Response Workspace`)
![Gemini Enterprise Registration in Cloud Console](./screenshots/05-gemini-enterprise-registration-console.png)

### 5. Local ADK Agent Playground Verification
- **Field Dispatch & OSRM Routing (`field_dispatch_agent`):**
  ![Playground Dispatch & OSRM](./screenshots/01-playground-dispatch-osrm.png)
- **ADS Policy RAG & Public Closure Alert (`public_comms_agent`):**
  ![Playground Policy RAG & Alert](./screenshots/02-playground-policy-rag-alert.png)
- **Live Google Search Weather (`road_status_agent`):**
  ![Playground Live Weather Search](./screenshots/03-playground-weather-search.png)

---

## Project Structure

```text
challenge-6-dept-of-snow/
├── app/
│   ├── agent.py                          # Routing root agent + 3 specialist sub-agents (gemini-3.7-flash)
│   ├── tools.py                          # MCP, Vertex AI Search RAG, and Google Search tool factories
│   ├── mcp_server/
│   │   ├── ads_backend_server.py         # ADS plow fleet, road closures, and dispatch MCP server
│   │   └── osrm_server.py                # Open-source OSRM highway routing MCP server
│   ├── fast_api_app.py                   # FastAPI + A2A + Reasoning Engine server
│   └── app_utils/                        # Session, telemetry, and Reasoning Engine helpers
├── data/policies/                        # Authoritative ADS HTML SOP documents (ADS-SOP-101/202/303)
├── reports/
│   ├── evaluation_report.md              # Summarized storm-response evaluation report
│   └── adk_evalset_result.json           # Raw ADK evaluation result data
├── artifacts/                            # Saved agents-cli eval traces and grade results
├── screenshots/                          # Gemini Enterprise, Cloud Console, and Playground screenshots
├── scripts/
│   └── setup_ads_rag.py                  # Uploads ADS policies to GCS and provisions ads-policy-ds
├── tests/
│   ├── eval/                             # Storm-response datasets, rubrics, and eval configs
│   ├── unit/                             # Deterministic unit tests for MCP tools & agent wiring
│   └── integration/                      # Streaming and server integration tests
├── deployment_metadata.json              # Agent Runtime deployment metadata
├── Dockerfile                            # Container spec built by Agent Runtime
└── pyproject.toml                        # Project dependencies
```

---

## Reproducibility Commands

```bash
cd challenge-6-dept-of-snow

# 1. Install dependencies & provision ADS Policy RAG datastore
uv sync --all-extras --group dev
uv run python scripts/setup_ads_rag.py

# 2. Run unit tests & linter
uv run pytest tests/unit -v
uv run ruff check app scripts tests

# 3. Run storm-response evaluations (ADK & agents-cli)
uv run adk eval app tests/eval/storm_response.evalset.json \
  --config_file_path tests/eval/adk_eval_config.json --print_detailed_results
agents-cli eval run

# 4. Interactive local testing
agents-cli playground

# 5. Deploy to Agent Platform & register in Gemini Enterprise
agents-cli deploy --project qwiklabs-gcp-04-7e3f04f32ddc --region us-central1 \
  --no-agent-identity --service-account 477857119994-compute@developer.gserviceaccount.com \
  --env-vars "GOOGLE_GENAI_USE_ENTERPRISE=true,GOOGLE_CLOUD_LOCATION=global,DATA_STORE_PATH=projects/qwiklabs-gcp-04-7e3f04f32ddc/locations/global/collections/default_collection/dataStores/ads-policy-ds"

agents-cli publish gemini \
  --gemini-app-id projects/477857119994/locations/global/collections/default_collection/engines/ads-gemini-enterprise \
  --project-id qwiklabs-gcp-04-7e3f04f32ddc \
  --display-name "ADS Storm Response Coordinator"
```
