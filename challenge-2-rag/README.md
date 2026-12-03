# challenge-2-rag

Multi-agent Cymbal Cloud Enterprise Knowledge & Live-Web Assistant built with Google ADK, combining a Google Cloud **AI Applications / Vertex AI Search (Discovery Engine)** private RAG datastore (`VertexAiSearchTool`) with live **Google Search** (`GoogleSearchTool`) and root-agent routing + fallback.
Agent generated with `agents-cli` version `1.12.0`

## Architecture & Routing

- **`challenge_2_rag` (`root_agent`, `Agent`)**: Root coordinator that receives user questions, enforces scope/safety guardrails, and delegates via `sub_agents=[private_search_agent, google_search_agent]`.
  - Routes internal **Cymbal Cloud** policy, benefit, security, expense, and product questions to `private_search_agent`.
  - Routes purely external/live public web questions directly to `google_search_agent`.
  - Routes hybrid or ambiguous questions to `private_search_agent` first, which checks the private RAG datastore and transfers to `google_search_agent` whenever live public web information is needed because the local corpus is insufficient.
- **`private_search_agent` (`LlmAgent`)**: Uses `VertexAiSearchTool(data_store_id=..., bypass_multi_tools_limit=True)` over the Cymbal Cloud Discovery Engine datastore (`cymbal-cloud-kb-ds`), grounds every internal claim strictly in retrieved chunks with document/section citations, writes `private_search_findings` to session state, and hands off to `google_search_agent` when external/live context is required.
- **`google_search_agent` (`LlmAgent`)**: Uses `GoogleSearchTool(bypass_multi_tools_limit=True)` to retrieve live public web information, synthesizing `{private_search_findings?}` with live web results (`web_search_findings`) when completing a hybrid/fallback query.

## Synthetic Case Study & Google Cloud RAG Datastore

Generated with Gemini (`gemini-3.8-flash`) via `scripts/setup_rag_datastore.py`, stored in Cloud Storage (`gs://<project-id>-cymbal-rag-docs/`), and indexed with layout-based chunking (`chunk_size=500`, ancestor headings enabled) into Google Cloud **AI Applications / Vertex AI Search** (`cymbal-cloud-kb-ds` + Search Engine `cymbal-cloud-kb-engine`):

1. `data/cymbal-cloud-hr-and-pto-policy.html` — PTO accrual/minimum recharge rules, Cymbal Recharge Week, parental leave, `$1,250` Workspace Launch stipend, `$3,500` learning budget, and sabbatical policy.
2. `data/cymbal-cloud-it-security-and-access-policy.html` — Policy `SEC-402`: mandatory dual FIDO2 YubiKey 5 Series hardware keys, `CymbalGate` Zero-Trust access, 45-day exception API key rotation (60-day hard expiry), JIT SSH access, and incident SLAs.
3. `data/cymbal-cloud-product-faqs-and-slas.html` — `CymbalPulse`, `CymbalVault`, and `CymbalMesh` product specs plus Launch / Scale / Enterprise Plus pricing tiers and support SLAs.
4. `data/cymbal-cloud-expense-and-travel-policy.html` — Policy `FIN-210`: `CymbalSpend` submission window, `$85`/`$65` meal per-diems, airfare cabin thresholds, lodging caps, and approval tiers.

## Agent Playground Verification Screenshots

1. **Private RAG Datastore Search** (`challenge_2_rag` → `private_search_agent` querying `discovery_engine_search` over `cymbal-cloud-kb-ds` with internal policy citations):
   ![Private RAG Datastore Search](./screenshots/01-private-rag-search.png)

2. **Live Google Search Routing** (`challenge_2_rag` → `google_search_agent` retrieving live grounded public web information):
   ![Live Google Search](./screenshots/02-google-search-live.png)

3. **Insufficient Local Corpus / Hybrid Fallback Routing** (`challenge_2_rag` → `private_search_agent` → `google_search_agent` combining internal `SEC-402` FIDO2 rules with external FIDO Alliance & W3C standards):
   ![Hybrid Fallback Routing](./screenshots/03-hybrid-fallback-routing.png)

## Project Structure

```
challenge-2-rag/
├── app/                       # Core agent code
│   ├── agent.py               # Root router + private RAG & Google Search sub-agents
│   ├── tools.py               # VertexAiSearchTool & GoogleSearchTool factories
│   ├── fast_api_app.py        # FastAPI Backend server
│   └── app_utils/             # App utilities and helpers
├── data/                      # Gemini-generated synthetic Cymbal Cloud HTML corpus
├── scripts/
│   └── setup_rag_datastore.py # Reproducible Gemini data gen + GCS + Discovery Engine setup
├── screenshots/               # Agent Playground verification screenshots
├── tests/                     # Unit, integration, and eval suites (basic + holdout)
├── GEMINI.md                  # AI-assisted development guide
└── pyproject.toml             # Project dependencies
```

> 💡 **Tip:** Use [Antigravity CLI](https://antigravity.google/) for AI-assisted development - project context is pre-configured in `GEMINI.md`.

## Requirements

Before you begin, ensure you have:
- **uv**: Python package manager (used for all dependency management in this project) - [Install](https://docs.astral.sh/uv/getting-started/installation/) ([add packages](https://docs.astral.sh/uv/concepts/dependencies/) with `uv add <package>`)
- **agents-cli**: Agents CLI - Install with `uv tool install google-agents-cli`
- **Google Cloud SDK**: For GCP services - [Install](https://cloud.google.com/sdk/docs/install)

## Quick Start

Install `agents-cli` and its skills if not already installed:

```bash
uvx google-agents-cli setup
```

Install required packages:

```bash
agents-cli install
```

(Optional) Provision or re-sync the synthetic Cymbal Cloud GCS bucket and Vertex AI Search datastore:

```bash
uv run python scripts/setup_rag_datastore.py --project <your-project-id>
```

Test the agent with a local web server:

```bash
agents-cli playground
```

You can also use features from the [ADK](https://adk.dev/) CLI with `uv run adk`.

## Commands

| Command              | Description                                                                                 |
| -------------------- | ------------------------------------------------------------------------------------------- |
| `agents-cli install` | Install dependencies using uv                                                               |
| `agents-cli playground` | Launch local development environment                                                     |
| `agents-cli lint`    | Run code quality checks                                                                     |
| `agents-cli eval run` | Evaluate agent behavior (`tests/eval/datasets/basic-dataset.json` & `holdout-dataset.json`) |
| `uv run pytest tests/unit tests/integration` | Run unit and integration tests                                      |

## 🛠️ Project Management

| Command | What It Does |
|---------|--------------|
| `agents-cli scaffold enhance` | Add CI/CD pipelines and Terraform infrastructure |
| `agents-cli infra cicd` | One-command setup of entire CI/CD pipeline + infrastructure |
| `agents-cli scaffold upgrade` | Auto-upgrade to latest version while preserving customizations |

---

## Development

Edit your agent logic in `app/agent.py` and test with `agents-cli playground` - it auto-reloads on save.

## Deployment

```bash
gcloud config set project <your-project-id>
agents-cli deploy
```

To add CI/CD and Terraform, run `agents-cli scaffold enhance`.
To set up your production infrastructure, run `agents-cli infra cicd`.

## Observability

Built-in telemetry exports to Cloud Trace, BigQuery, and Cloud Logging.

## A2A Inspector

This agent supports the [A2A Protocol](https://a2a-protocol.org/). Use the [A2A Inspector](https://github.com/a2aproject/a2a-inspector) to test interoperability.
See the [A2A Inspector docs](https://github.com/a2aproject/a2a-inspector) for details.
