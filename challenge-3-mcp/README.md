# challenge-3-mcp

Multi-agent **Cymbal Logistics & Geospatial Operations Assistant** built with Google ADK and the **Model Context Protocol (MCP)**, combining a **custom Python MCP server** (`cymbal_logistics_mcp` via `StdioConnectionParams`) and **Google's official managed Google Maps MCP server** (`https://mapstools.googleapis.com/mcp` via `McpToolset`) behind a root routing coordinator.
Agent generated with `agents-cli` version `1.12.0`

## Architecture & MCP Servers

- **`challenge_3_mcp` (`root_agent`, `Agent`)**: Root coordinator that receives user requests, enforces scope and secret-protection guardrails, and delegates via `sub_agents=[logistics_mcp_specialist, maps_specialist]`:
  - Routes internal Cymbal Logistics questions (distribution hubs, SKU warehouse inventory & weights, freight shipping rate calculations, and shipment SLA tracking) to `logistics_mcp_specialist`.
  - Routes real-world place search, geocoding, driving route distances/times, and weather queries to `google_maps_specialist`.
  - Routes combined logistics + geospatial workflows across both specialists via shared session state (`logistics_findings`, `maps_findings`) and `transfer_to_agent` handoffs.
- **`logistics_mcp_specialist` (`LlmAgent` — Custom Python MCP Sub-Agent)**:
  - Connects via `McpToolset(connection_params=StdioConnectionParams(server_params=StdioServerParameters(command=sys.executable, args=[...])))` to [`app/custom_mcp/logistics_server.py`](./app/custom_mcp/logistics_server.py) (`mcp.server.mcpserver.MCPServer("cymbal_logistics_mcp")`), exposing 4 callable Python tools:
    1. `list_distribution_hubs` — Cymbal Logistics hubs (`HUB-ATX`, `HUB-SEA`, `HUB-CHI`, `HUB-ATL`) with street addresses, hours, and cold-chain certification.
    2. `check_warehouse_inventory` — Live stock levels, unit weights (kg), and cold-chain flags (`CYM-GPU-H200`, `CYM-BIO-400`, `CYM-NET-900`, `CYM-BAT-850`).
    3. `calculate_freight_quote` — Deterministic itemized freight shipping cost calculator (base dispatch fee + mileage rate + weight handling + service tier multiplier + cold-chain reefer surcharge + 8% fuel surcharge).
    4. `get_shipment_sla_status` — Active Cymbal shipment tracking & SLA compliance (`SHP-10042`, `SHP-10089`, `SHP-10115`).
- **`google_maps_specialist` (`LlmAgent` — Google-Provided Maps MCP Sub-Agent)**:
  - Connects via `McpToolset` to **Google's official Google Maps MCP server** (`https://mapstools.googleapis.com/mcp` via `StreamableHTTPConnectionParams` with scoped GCP OAuth credentials `maps-platform.mapstools` or `GOOGLE_MAPS_API_KEY`; also supports `MAPS_MCP_TRANSPORT=stdio` via `StdioConnectionParams` & `StdioServerParameters`), exposing `search_places`, `compute_routes`, `search_along_route`, `lookup_weather`, `resolve_names`, and `resolve_maps_urls`.
- **Rate-Limit Resilience**: Configures explicit request-level `GenerateContentConfig(http_options=HttpOptions(retry_options=HttpRetryOptions(attempts=8, initial_delay=2.0, exp_base=2.0, max_delay=60.0, jitter=1.0, http_status_codes=[408, 429, 500, 502, 503, 504])))` alongside `tool_list_cache_ttl_seconds=300.0` so multi-hop MCP tool chains stay resilient under Vertex AI RPM/TPM bursts while preserving `gemini-3.8-flash`.

## Agent Playground Verification Screenshots

1. **Custom Python MCP Sub-Agent (`logistics_mcp_specialist`)** — `challenge_3_mcp` → `logistics_mcp_specialist` invoking `check_warehouse_inventory` (`CYM-GPU-H200`) and `get_shipment_sla_status` (`SHP-10042`) on the custom Python MCP server:
   ![Custom Logistics MCP Server](./screenshots/01-custom-logistics-mcp.png)

2. **Google-Provided Maps MCP Sub-Agent (`google_maps_specialist`)** — `challenge_3_mcp` → `google_maps_specialist` invoking `compute_routes` and `search_places` on Google's official Maps MCP server:
   ![Google Maps MCP Server](./screenshots/02-google-maps-mcp.png)

3. **Cross-MCP Multi-Agent Handoff (`logistics_mcp_specialist` → `google_maps_specialist` → `logistics_mcp_specialist`)** — Verifying `CYM-BIO-400` cold-chain stock & weight at `HUB-ATX`, computing the real 162.92-mile driving route to Houston Methodist Hospital via Google Maps MCP, and calculating the `$962.17 USD` expedited cold-chain freight quote via the custom Python MCP server:
   ![Cross-MCP Freight Quote Workflow](./screenshots/03-cross-mcp-freight-quote.png)

## Project Structure

```
challenge-3-mcp/
├── app/                       # Core agent code
│   ├── agent.py               # Root router + Custom Logistics & Google Maps MCP sub-agents
│   ├── tools.py               # McpToolset factories (stdio custom MCP + Google Maps MCP)
│   ├── custom_mcp/
│   │   └── logistics_server.py # Custom Python MCPServer exposing 4 logistics tool functions
│   ├── fast_api_app.py        # FastAPI Backend server
│   └── app_utils/             # App utilities and helpers
├── scripts/
│   └── setup_maps_mcp.sh      # Enables mapstools.googleapis.com & IAM token permissions
├── screenshots/               # Agent Playground verification screenshots
├── tests/                     # Unit, integration, and eval suites (basic + holdout)
├── GEMINI.md                  # AI-assisted development guide
└── pyproject.toml             # Project dependencies (includes google-adk[mcp])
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

Enable Google Maps MCP (`mapstools.googleapis.com`) and scoped token permissions in your GCP project (if not already configured):

```bash
./scripts/setup_maps_mcp.sh <your-project-id>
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
