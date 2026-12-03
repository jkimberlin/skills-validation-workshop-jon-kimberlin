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

"""Unit and protocol tests for custom MCP server and ADK MCP toolsets."""

from __future__ import annotations

import pytest
from google.adk.tools.mcp_tool.mcp_session_manager import (
    StdioConnectionParams,
    StreamableHTTPConnectionParams,
)

from app.agent import app, logistics_mcp_specialist, maps_specialist, root_agent
from app.custom_mcp.logistics_server import (
    calculate_freight_quote,
    check_warehouse_inventory,
    get_shipment_sla_status,
    list_distribution_hubs,
)
from app.tools import (
    create_custom_logistics_mcp_toolset,
    create_google_maps_mcp_toolset,
)


def test_list_distribution_hubs_all_and_filtered() -> None:
    """Verify hub listing returns expected street addresses and cold-chain flags."""
    all_hubs = list_distribution_hubs("all")
    assert all_hubs["status"] == "success"
    assert all_hubs["count"] == 4

    atx_only = list_distribution_hubs("HUB-ATX")
    assert atx_only["count"] == 1
    assert atx_only["hubs"][0]["hub_id"] == "HUB-ATX"
    assert "Austin, TX" in atx_only["hubs"][0]["address"]


def test_check_warehouse_inventory_valid_and_unknown() -> None:
    """Verify SKU lookup, hub filtering, and unknown SKU handling."""
    bio = check_warehouse_inventory("CYM-BIO-400", hub_id="HUB-ATX")
    assert bio["status"] == "success"
    match = bio["matches"][0]
    assert match["sku"] == "CYM-BIO-400"
    assert match["unit_weight_kg"] == 25.0
    assert match["requires_cold_chain"] is True
    assert match["inventory_by_hub"]["HUB-ATX"]["available_units"] == 18

    missing = check_warehouse_inventory("NON-EXISTENT-SKU")
    assert missing["status"] == "not_found"

    bad_hub = check_warehouse_inventory("CYM-BIO-400", hub_id="HUB-INVALID")
    assert bad_hub["status"] == "error"


def test_calculate_freight_quote_math_and_validation() -> None:
    """Verify deterministic freight rate math, cold-chain surcharge, and validation."""
    quote = calculate_freight_quote(
        distance_miles=162.92,
        total_weight_kg=50.0,
        service_tier="expedited",
        requires_cold_chain=True,
    )
    assert quote["status"] == "success"
    breakdown = quote["breakdown_usd"]
    assert breakdown["tier_multiplier"] == 1.45
    assert breakdown["cold_chain_reefer_surcharge"] > 0
    assert breakdown["total_quote_usd"] > breakdown["tier_adjusted_subtotal"]

    invalid_dist = calculate_freight_quote(distance_miles=-5.0, total_weight_kg=10.0)
    assert invalid_dist["status"] == "error"

    invalid_tier = calculate_freight_quote(
        distance_miles=100.0, total_weight_kg=10.0, service_tier="teleport"
    )
    assert invalid_tier["status"] == "error"


def test_get_shipment_sla_status() -> None:
    """Verify shipment SLA status lookup for single and missing IDs."""
    shp = get_shipment_sla_status("SHP-10042")
    assert shp["status"] == "success"
    assert shp["shipment"]["origin_hub"] == "HUB-ATX"
    assert shp["shipment"]["sla_compliant"] is True

    missing = get_shipment_sla_status("SHP-99999")
    assert missing["status"] == "not_found"


def test_agent_and_toolset_wiring(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify ADK root/sub-agent wiring and HTTP vs stdio Maps MCP configuration."""
    assert app.name == "app"
    assert root_agent.name == "challenge_3_mcp"
    sub_names = [agent.name for agent in root_agent.sub_agents]
    assert sub_names == ["logistics_mcp_specialist", "google_maps_specialist"]
    assert len(logistics_mcp_specialist.tools) == 1
    assert len(maps_specialist.tools) == 1

    monkeypatch.setenv("MAPS_MCP_TRANSPORT", "http")
    http_toolset = create_google_maps_mcp_toolset()
    assert isinstance(http_toolset.connection_params, StreamableHTTPConnectionParams)

    monkeypatch.setenv("MAPS_MCP_TRANSPORT", "stdio")
    monkeypatch.setenv("MAPS_MCP_COMMAND", "npx")
    monkeypatch.setenv("MAPS_MCP_ARGS", "-y @modelcontextprotocol/server-google-maps")
    stdio_toolset = create_google_maps_mcp_toolset()
    assert isinstance(stdio_toolset.connection_params, StdioConnectionParams)


@pytest.mark.asyncio
async def test_custom_logistics_mcp_stdio_discovery() -> None:
    """Verify ADK McpToolset discovers all 4 callable Python tools over stdio."""
    toolset = create_custom_logistics_mcp_toolset()
    try:
        tools = await toolset.get_tools()
        tool_names = sorted(t.name for t in tools)
        assert tool_names == [
            "calculate_freight_quote",
            "check_warehouse_inventory",
            "get_shipment_sla_status",
            "list_distribution_hubs",
        ]
    finally:
        await toolset.close()
