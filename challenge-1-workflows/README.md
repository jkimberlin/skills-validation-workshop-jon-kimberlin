# challenge-1-workflows

Multi-agent Technical & GCP Architecture Advisor built with Google ADK (`SequentialAgent` research → validate → refine workflow, shared session state, and human-in-the-loop adequacy feedback).
Agent generated with `agents-cli` version `1.12.0`

## Architecture & Workflow

- **`challenge_1_workflows` (`root_agent`, `LlmAgent`)**: Greets users, saves incoming architecture questions via `save_request_context`, delegates new questions to `advisory_workflow`, records user adequacy feedback via `record_user_feedback`, and routes revisions to `revision_refiner` (or back to `advisory_workflow` when new research is required).
- **`advisory_workflow` (`SequentialAgent`)**:
  1. **`researcher` (`LlmAgent`)**: Uses `google_search` grounding to research GCP services, reference architectures, limits, and trade-offs; writes `research_findings` and collects grounded web URLs into `sources`.
  2. **`validator` (`LlmAgent`)**: Reviews `{research_findings}` against `{user_request}` for completeness, security/reliability trade-offs, and grounding accuracy; writes `validation_report`.
  3. **`workflow_refiner` (`LlmAgent`)**: Synthesizes `{research_findings}`, `{validation_report}`, `{sources}`, and `{user_feedback}` into a structured architecture recommendation (`refined_recommendation`) and asks the user whether the response is adequate.
- **`revision_refiner` (`LlmAgent`)**: Incorporates follow-up `{user_feedback}` using existing research and validation state without re-running web search unnecessarily.

### Shared Session State Keys
`user_request`, `research_findings`, `sources`, `url_to_short_id`, `validation_report`, `refined_recommendation`, `user_feedback`, and `adequacy_status` (`pending` | `needs_revision` | `adequate`).

## Agent Playground Verification Screenshots

1. **Workflow Graph & Refined Recommendation** (`challenge_1_workflows` → `advisory_workflow`: `researcher` → `validator` → `workflow_refiner`):
   ![Workflow Graph and Recommendation](./screenshots/01-workflow-graph-and-recommendation.png)

2. **Shared Session State Inspection** (`user_request`, `adequacy_status`, `sources`, `research_findings`, `validation_report`, `refined_recommendation`):
   ![Shared Session State](./screenshots/02-shared-session-state.png)

3. **Human-in-the-Loop Adequacy Check & Revision Loop** (`record_user_feedback` → `revision_refiner` → `adequacy_status: "adequate"`):
   ![Adequacy Feedback Loop](./screenshots/03-adequacy-feedback-loop.png)

## Project Structure

```
challenge-1-workflows/
├── app/         # Core agent code
│   ├── agent.py               # Root coordinator & SequentialAgent workflow
│   ├── tools.py               # Session state tools & grounding callback
│   ├── fast_api_app.py        # FastAPI Backend server
│   └── app_utils/             # App utilities and helpers
├── screenshots/               # Agent Playground test screenshots
├── tests/                     # Unit, integration, and eval tests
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

Test the agent with a local web server:

```bash
agents-cli playground
```

You can also use features from the [ADK](https://adk.dev/) CLI with `uv run adk`.

## Commands

| Command              | Description                                                                                 |
| -------------------- | ------------------------------------------------------------------------------------------- |
| `agents-cli install` | Install dependencies using uv                                                         |
| `agents-cli playground` | Launch local development environment                                                  |
| `agents-cli lint`    | Run code quality checks                                                               |
| `agents-cli eval`    | Evaluate agent behavior (generate, grade, analyze, and more — see `agents-cli eval --help`) |
| `uv run pytest tests/unit tests/integration` | Run unit and integration tests                                                        || [A2A Inspector](https://github.com/a2aproject/a2a-inspector) | Launch A2A Protocol Inspector                                                        |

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
