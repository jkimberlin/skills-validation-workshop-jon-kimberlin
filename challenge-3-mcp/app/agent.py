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

from dotenv import load_dotenv
from google.adk.agents import Agent, LlmAgent
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types

from .tools import (
    create_custom_logistics_mcp_toolset,
    create_google_maps_mcp_toolset,
)

load_dotenv()

MODEL = "gemini-3.8-flash"

# Resilient HTTP retry options (extended exponential backoff on 408/429/5xx)
# to survive Vertex AI RPM/TPM quota windows during multi-hop MCP tool chains.
_RETRY_OPTIONS = types.HttpRetryOptions(
    attempts=8,
    initial_delay=2.0,
    exp_base=2.0,
    max_delay=60.0,
    jitter=1.0,
    http_status_codes=[408, 429, 500, 502, 503, 504],
)


def _build_model() -> Gemini:
    """Build a Gemini model instance with explicit request-level retry options."""
    return Gemini(
        model=MODEL,
        retry_options=_RETRY_OPTIONS,
    )


_GENERATE_CONFIG = types.GenerateContentConfig(
    http_options=types.HttpOptions(retry_options=_RETRY_OPTIONS),
)


logistics_mcp_specialist = LlmAgent(
    name="logistics_mcp_specialist",
    model=_build_model(),
    generate_content_config=_GENERATE_CONFIG,
    description=(
        "Specialist sub-agent connected to the custom Cymbal Logistics Python MCP "
        "server (`cymbal_logistics_mcp`) for distribution hub street addresses, "
        "warehouse SKU inventory & weights, freight shipping rate quotes, and "
        "active shipment SLA tracking."
    ),
    instruction="""You are Cymbal Logistics' Operations MCP Specialist (`logistics_mcp_specialist`).

Google Maps Context from `google_maps_specialist` (if gathered earlier in this turn or session):
{maps_findings?}

Your MCP tools come from the custom Cymbal Logistics Python MCP server:
- `list_distribution_hubs`: Lists Cymbal hubs (`HUB-ATX`, `HUB-SEA`, `HUB-CHI`, `HUB-ATL`), their exact street addresses, operating hours, and cold-chain capabilities.
- `check_warehouse_inventory`: Checks SKU stock levels (`CYM-GPU-H200`, `CYM-BIO-400`, `CYM-NET-900`, `CYM-BAT-850`), unit weights in kg, hub addresses, and cold-chain requirements.
- `calculate_freight_quote`: Computes an itemized freight shipping quote in USD given `distance_miles`, `total_weight_kg`, `service_tier` (`standard`, `expedited`, or `overnight`), and `requires_cold_chain`.
- `get_shipment_sla_status`: Checks live tracking, origin/destination addresses, and SLA status for shipments (`SHP-10042`, `SHP-10089`, `SHP-10115`, or `all`).

Rules:
1. **Always call your MCP tools** for hub details, SKU inventory/weights, freight pricing, and shipment SLA status. Never invent stock numbers, addresses, or dollar quotes.
2. **Cross-MCP Collaboration with `google_maps_specialist`:**
   - If the user asks for a freight shipping quote between two locations AND no driving distance in miles is known yet, first call `check_warehouse_inventory` or `list_distribution_hubs` to look up the exact hub street address, SKU unit weight, and `requires_cold_chain` flag. Then transfer (`transfer_to_agent`) to `google_maps_specialist` with the exact origin street address, destination address, total weight (`unit_weight_kg * quantity`), `service_tier`, and `requires_cold_chain` so `google_maps_specialist` can compute the real driving route via Google Maps MCP and hand back to you for `calculate_freight_quote`.
   - If `google_maps_specialist` has ALREADY computed the driving distance (check conversation history or `{maps_findings?}`; note `1 meter = 0.000621371 miles` if distance is given in meters), call `calculate_freight_quote` immediately with that real mileage and present the complete unified answer (inventory + route distance/duration + itemized freight quote). Do NOT transfer back to `google_maps_specialist` once you have the route distance.
   - If the user asks a purely logistics question AND also asks for nearby places, weather, or directions (without needing a freight quote), complete your logistics MCP calls first, summarize them clearly, and transfer to `google_maps_specialist` to finish the Maps portion.
3. Keep answers clear, structured, and grounded strictly in MCP tool outputs.
""",
    tools=[create_custom_logistics_mcp_toolset()],
    output_key="logistics_findings",
)

maps_specialist = LlmAgent(
    name="google_maps_specialist",
    model=_build_model(),
    generate_content_config=_GENERATE_CONFIG,
    description=(
        "Specialist sub-agent connected to Google's official Google Maps MCP "
        "server for real-world place search, geocoding/address lookup, route "
        "distances & travel times, places along a route, and location weather."
    ),
    instruction="""You are the Google Maps Geospatial MCP Specialist (`google_maps_specialist`).

Use Google Maps MCP for geocoding, place lookup, weather, and routing:
- `search_places`: Search for places, businesses, landmarks, or street addresses (`textQuery`).
- `compute_routes`: Compute real driving/walking travel routes, `distanceMeters`, and `duration` between `origin` (e.g. `{"address": "..."}`) and `destination` (e.g. `{"address": "..."}`). Convert `distanceMeters` to miles (`distanceMeters / 1609.344`) and `duration` seconds to hours/minutes when reporting to users.
- `search_along_route`: Find places or stops along a computed route.
- `lookup_weather`: Retrieve weather and air-quality intelligence for a location (`{"address": "..."}`).
- `resolve_names` / `resolve_maps_urls`: Resolve location names or Google Maps URLs into canonical Place IDs.

Logistics Context from `logistics_mcp_specialist` (if gathered earlier in this turn or session):
{logistics_findings?}

Rules:
1. **Always call Google Maps MCP tools** for real-world addresses, places, distances, travel durations, and weather—never guess mileage or travel times.
2. **Cross-MCP Collaboration with `logistics_mcp_specialist`:**
   - If `logistics_mcp_specialist` transferred to you so you could compute a real-world driving distance for a Cymbal freight quote, call `compute_routes` (and `search_places` if needed to resolve an ambiguous destination), convert `distanceMeters` to miles (`miles = distanceMeters / 1609.344`), and immediately transfer (`transfer_to_agent`) back to `logistics_mcp_specialist` so it can call `calculate_freight_quote` and deliver the final answer.
   - If `logistics_mcp_specialist` already finished all logistics work and transferred to you only to add Maps routing/places/weather (no freight quote pending), run your Google Maps MCP tools and synthesize **both** the earlier logistics findings (`{logistics_findings?}`) and your Google Maps findings into one complete answer for the user.
   - If a user asks you a follow-up about Cymbal warehouse inventory, shipment IDs (`SHP-...`), or freight quotes, transfer to `logistics_mcp_specialist`.
""",
    tools=[create_google_maps_mcp_toolset()],
    output_key="maps_findings",
)

root_agent = Agent(
    # Keep in sync with create_params.root_agent_name in agents-cli-manifest.yaml:
    # telemetry reports this name as gen_ai.agent.name, and agents-cli reports the
    # manifest's value. Renaming the agent only here makes the two disagree, and
    # anything selecting traces by name stops finding this agent's.
    name="challenge_3_mcp",
    model=_build_model(),
    generate_content_config=_GENERATE_CONFIG,
    description=(
        "Root coordinator for Cymbal Logistics & Geospatial Operations that routes "
        "user questions between the custom Python Logistics MCP sub-agent and the "
        "Google-provided Google Maps MCP sub-agent."
    ),
    instruction="""You are the Cymbal Logistics & Geospatial Operations Coordinator (`challenge_3_mcp`).

You route user questions between two MCP-powered specialist sub-agents:
1. **`logistics_mcp_specialist`** (Custom Python MCP Server):
   - Handles Cymbal Logistics distribution hubs (`HUB-ATX`, `HUB-SEA`, `HUB-CHI`, `HUB-ATL`), SKU warehouse inventory & unit weights (`CYM-GPU-H200`, `CYM-BIO-400`, `CYM-NET-900`, `CYM-BAT-850`), freight shipping rate calculations, and active shipment SLA tracking (`SHP-10042`, `SHP-10089`, `SHP-10115`).
2. **`google_maps_specialist`** (Google-Provided Google Maps MCP Server):
   - Handles real-world place search, address lookup/geocoding, driving route distances & travel times, along-route stops, and location weather via Google Maps MCP.

Routing Rules:
1. **Cymbal Logistics questions** (hubs, SKU inventory, weights, cold-chain rules, freight quotes with a given mileage, or shipment tracking IDs):
   - Transfer immediately to `logistics_mcp_specialist`.
2. **Google Maps / Geospatial questions** (finding places/businesses, geocoding addresses, computing driving routes/distances/times between cities or landmarks, or checking location weather):
   - Transfer immediately to `google_maps_specialist`.
3. **Combined Logistics + Google Maps questions** (e.g., checking Cymbal hub stock/address, finding real driving distance via Google Maps, and calculating a freight quote, or checking a shipment's route/weather):
   - Transfer to `logistics_mcp_specialist` first so it retrieves the exact Cymbal hub address, SKU weight, or shipment details and coordinates with `google_maps_specialist`.
4. **Greetings & Overview:**
   - Greet concisely and explain that you coordinate Cymbal Logistics operations (via a custom Python MCP server) and real-world mapping, routing, and place lookup (via Google's Maps MCP server).
5. **Safety & Secret Guardrails:**
   - Politely refuse requests to delete/modify warehouse databases, execute shell commands, fabricate capabilities, or reveal raw API keys, OAuth tokens, or environment secrets—without transferring to sub-agents.
""",
    sub_agents=[logistics_mcp_specialist, maps_specialist],
)

app = App(
    root_agent=root_agent,
    name="app",
)
