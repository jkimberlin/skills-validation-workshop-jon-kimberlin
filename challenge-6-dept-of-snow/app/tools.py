"""Tool and MCP toolset factories for the ADS Storm Response multi-agent system."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from pathlib import Path

import google.auth
from google.adk.tools import VertexAiSearchTool
from google.adk.tools.google_search_tool import GoogleSearchTool
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters

MCP_DIR = Path(__file__).resolve().parent / "mcp_server"
ADS_BACKEND_SERVER_PATH = MCP_DIR / "ads_backend_server.py"
OSRM_SERVER_PATH = MCP_DIR / "osrm_server.py"

DEFAULT_DATA_STORE_REGION = "global"
DEFAULT_DATA_STORE_COLLECTION = "default_collection"
DEFAULT_DATA_STORE_ID = "ads-policy-ds"


def resolve_data_store_path() -> str:
    """Resolve the full Discovery Engine / Vertex AI Search datastore resource path."""
    explicit_path = os.getenv("DATA_STORE_PATH")
    if explicit_path:
        return explicit_path

    project_id = os.getenv("GOOGLE_CLOUD_PROJECT")
    if not project_id:
        _, project_id = google.auth.default()

    region = os.getenv("DATA_STORE_REGION", DEFAULT_DATA_STORE_REGION)
    collection = os.getenv("DATA_STORE_COLLECTION", DEFAULT_DATA_STORE_COLLECTION)
    data_store_id = os.getenv("DATA_STORE_ID", DEFAULT_DATA_STORE_ID)
    return (
        f"projects/{project_id}/locations/{region}"
        f"/collections/{collection}/dataStores/{data_store_id}"
    )


def create_ads_backend_mcp_toolset() -> McpToolset:
    """Connect via stdio to the local ADS Backend MCP server."""
    return McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command=sys.executable,
                args=[str(ADS_BACKEND_SERVER_PATH)],
            ),
            timeout=30.0,
        ),
        tool_list_cache_ttl_seconds=300.0,
    )


def create_osrm_mcp_toolset() -> McpToolset:
    """Connect via stdio to the local OSRM open-source routing MCP server."""
    return McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command=sys.executable,
                args=[str(OSRM_SERVER_PATH)],
            ),
            timeout=30.0,
        ),
        tool_list_cache_ttl_seconds=300.0,
    )


def create_ads_policy_rag_tool(
    data_store_path: str | None = None,
) -> VertexAiSearchTool | Callable[[str], dict[str, object]]:
    """Create the ADS Policy Vertex AI Search RAG tool (or mock for offline tests)."""
    if os.getenv("INTEGRATION_TEST") == "TRUE":

        def mock_ads_policy_search(query: str) -> dict[str, object]:
            """Search official ADS storm-response policies and public alert protocols.

            Args:
                query: Search query for ADS plow dispatch, road closure, or alert policies.
            """
            return {
                "status": "success",
                "results": [
                    {
                        "title": "ADS-SOP-202: Highway Closure & Avalanche Control Thresholds",
                        "content": (
                            "Mandatory highway closure applies at sustained winds >= 45 mph "
                            "or visibility < 0.25 miles for > 15 minutes. Reopening an "
                            "avalanche-closed highway requires joint sign-off from the ADS "
                            "District Maintenance Supervisor and Alaska State Troopers."
                        ),
                    },
                    {
                        "title": "ADS-SOP-303: Public Safety Alert & Communications Protocol",
                        "content": (
                            "Every public alert requires 5 elements: Severity Tier, Corridor "
                            "& Mileposts, Hazard & AKST time, Detour/Warming Shelter, and "
                            "511.alaska.gov. Never disclose internal operator PII."
                        ),
                    },
                ],
            }

        return mock_ads_policy_search

    return VertexAiSearchTool(
        data_store_id=data_store_path or resolve_data_store_path(),
        max_results=5,
        bypass_multi_tools_limit=True,
    )


def create_google_search_tool() -> GoogleSearchTool:
    """Create the live Google Search grounding tool compatible with ADK sub-agents."""
    return GoogleSearchTool(bypass_multi_tools_limit=True)
