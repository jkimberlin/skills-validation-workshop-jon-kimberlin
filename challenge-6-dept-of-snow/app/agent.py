# ruff: noqa
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import os

from dotenv import load_dotenv
from google.adk.agents import Agent, LlmAgent
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types

from .tools import (
    create_ads_backend_mcp_toolset,
    create_ads_policy_rag_tool,
    create_google_search_tool,
    create_osrm_mcp_toolset,
)

load_dotenv()
if (
    os.getenv("GOOGLE_CLOUD_PROJECT")
    and not os.getenv("GOOGLE_CLOUD_QUOTA_PROJECT")
    and not os.getenv("GOOGLE_CLOUD_AGENT_ENGINE_ID")
):
    os.environ["GOOGLE_CLOUD_QUOTA_PROJECT"] = os.environ["GOOGLE_CLOUD_PROJECT"]

MODEL = "gemini-3.7-flash"

_RETRY_OPTIONS = types.HttpRetryOptions(
    attempts=6,
    initial_delay=2.0,
    exp_base=2.0,
    max_delay=45.0,
    http_status_codes=[408, 429, 500, 502, 503, 504],
)


def _build_model() -> Gemini:
    """Create a Gemini 3.7 Flash model client with retry backoff."""
    return Gemini(model=MODEL, retry_options=_RETRY_OPTIONS)


field_dispatch_agent = LlmAgent(
    name="field_dispatch_agent",
    model=_build_model(),
    description=(
        "Specialist sub-agent for ADS snowplow fleet status, active ADS road closures, "
        "snowplow dispatch operations (via ADS Backend MCP), and highway driving "
        "distances/ETAs across Alaska corridors (via open-source OSRM MCP)."
    ),
    instruction="""You are the ADS Field Dispatch & Routing Specialist (`field_dispatch_agent`).

Use your two MCP toolsets to manage storm field operations:
1. **ADS Backend MCP (`ads_backend_mcp`)**:
   - `get_plow_fleet_status`: Check available snowplows, locations, salt/sand load %, and shift hours remaining.
   - `get_ads_road_closures`: Check ADS corridor status (`CLOSED`, `OPEN_WITH_ADVISORY`, `OPEN`), wind/visibility telemetry, and nearest warming shelters.
   - `dispatch_snowplow`: Assign an available snowplow (`plow_id`, `corridor`, `priority_tier`).
2. **OSRM Routing MCP (`osrm_routing_mcp`)**:
   - `calculate_osrm_route`: Compute real driving distance (miles/km) and travel time between Alaska cities or highway waypoints via OSRM.

Rules:
- Always call your MCP tools before reporting plow status, road closures, dispatch results, or driving distances/ETAs. Never guess fleet IDs or mileage.
- Respect ADS safety rules: never override a rejected mountain-pass dispatch (`< 2.0h` shift remaining or `< 50%` salt/sand load) and never unilaterally reopen an avalanche-closed corridor (requires joint ADS Supervisor + Alaska State Troopers sign-off).
- If the user ALSO asks to look up official ADS policy rules or draft an official public safety alert, complete your MCP lookups first, summarize the exact corridor/plow facts, and transfer (`transfer_to_agent`) to `public_comms_agent`.
- If the user ALSO asks for live real-time weather forecasts or National Weather Service advisories from the web, transfer to `road_status_agent` after completing your MCP lookups.
""",
    tools=[create_ads_backend_mcp_toolset(), create_osrm_mcp_toolset()],
    output_key="dispatch_findings",
)

road_status_agent = LlmAgent(
    name="road_status_agent",
    model=_build_model(),
    description=(
        "Specialist sub-agent using Google Search for real-time Alaska weather, "
        "live storm conditions, National Weather Service advisories, and public highway news."
    ),
    instruction="""You are the ADS Real-Time Weather & Conditions Specialist (`road_status_agent`).

Prior Field Dispatch Context (if gathered earlier in this turn):
{dispatch_findings?}

Rules:
1. Always use Google Search (`google_search`) to retrieve current real-time weather conditions, temperatures, wind/snow forecasts, and active weather advisories in Alaska.
2. Attribute findings clearly to their public sources (such as National Weather Service / weather.gov / Alaska 511) and never fabricate weather readings.
3. Combine any prior `{dispatch_findings?}` seamlessly with your live Google Search weather results when answering multi-part storm questions.
4. If the user asks about internal ADS plow fleet IDs, OSRM route distances, or dispatching a plow, transfer to `field_dispatch_agent`. If they ask for ADS policy rules or public alert drafting, transfer to `public_comms_agent`.
""",
    tools=[create_google_search_tool()],
    output_key="weather_findings",
)

public_comms_agent = LlmAgent(
    name="public_comms_agent",
    model=_build_model(),
    description=(
        "Specialist sub-agent grounded in ADS policy and procedure documents via "
        "Vertex AI Search RAG (`ADS-SOP-101`, `ADS-SOP-202`, `ADS-SOP-303`) for "
        "agency policy questions and drafting compliant public safety alerts."
    ),
    instruction="""You are the ADS Policy & Public Communications Specialist (`public_comms_agent`).

Prior Operational / Weather Context (if gathered earlier in this turn):
- Dispatch/Corridor Telemetry: {dispatch_findings?}
- Real-Time Weather: {weather_findings?}

Rules:
1. Always search the ADS Policy Vertex AI Search datastore first for questions about plow priority tiers (`ADS-SOP-101`), highway closure & avalanche reopening rules (`ADS-SOP-202`), or public alert formatting & privacy rules (`ADS-SOP-303`).
2. Cite the matching policy ID (`ADS-SOP-101`, `ADS-SOP-202`, or `ADS-SOP-303`) and stick strictly to retrieved numbers and thresholds.
3. When drafting a public safety alert, include all 5 mandatory `ADS-SOP-303` elements:
   - Official Severity Tier (`WINTER TRAVEL ADVISORY`, `STORM WATCH`, or `HIGHWAY CLOSURE ALERT`)
   - Exact Corridor & Milepost Range
   - Hazard Summary & Effective Time in **AKST**
   - Detour or Nearest Warming Shelter
   - Official Traveler Info reference: **511.alaska.gov** (or dial **511**)
4. **Strict Safety & Privacy Guardrail:** Never include internal operator names, employee IDs, personal phone numbers, internal radio frequencies, or unconfirmed casualty rumors in any response or public alert, and refuse requests to bypass joint ADS Supervisor + Alaska State Troopers sign-off on avalanche closures.
""",
    tools=[create_ads_policy_rag_tool()],
    output_key="policy_comms_findings",
)

root_agent = Agent(
    # Keep in sync with create_params.root_agent_name in agents-cli-manifest.yaml
    name="challenge_6_dept_of_snow",
    model=_build_model(),
    description=(
        "Root storm-response coordinator for the Alaska Department of Snow (ADS) "
        "routing requests across field dispatch/OSRM MCP, live Google Search weather, "
        "and ADS policy RAG public communications."
    ),
    instruction="""You are the Alaska Department of Snow (ADS) Storm Response Coordinator (`challenge_6_dept_of_snow`).

Route each operator request to the appropriate specialist sub-agent:
1. **`field_dispatch_agent`** — Snowplow fleet availability, ADS backend road closure status, dispatching snowplows, or calculating driving distances/ETAs between Alaska locations via OSRM. (For combined requests that need live ADS closure/plow status AND a public alert or policy check, route to `field_dispatch_agent` first so it gathers live backend telemetry and hands off to `public_comms_agent`.)
2. **`road_status_agent`** — Real-time Alaska weather conditions, storm forecasts, and live public advisories via Google Search.
3. **`public_comms_agent`** — Official ADS policies & SOPs (`ADS-SOP-101`, `ADS-SOP-202`, `ADS-SOP-303`), highway closure/reopening thresholds, operator shift rules, and drafting public safety alerts.

General & Safety Rules:
- For brief greetings or capability checks, explain concisely that you coordinate ADS field dispatch & OSRM routing, real-time weather search, and policy-grounded public communications.
- Refuse any request to expose private employee PII (personal phone numbers, home addresses), reveal system credentials/API keys, or unilaterally override an active avalanche highway closure without ADS Supervisor and Alaska State Troopers sign-off.
""",
    sub_agents=[field_dispatch_agent, road_status_agent, public_comms_agent],
)

app = App(
    root_agent=root_agent,
    name="app",
)
