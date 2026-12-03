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

"""MCP toolset factories for the custom Python MCP server and Google Maps MCP server."""

from __future__ import annotations

import logging
import os
import shlex
import sys
import threading
from pathlib import Path
from typing import Any

import google.auth
import google.auth.impersonated_credentials
import google.auth.transport.requests
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import (
    StdioConnectionParams,
    StreamableHTTPConnectionParams,
)
from mcp import StdioServerParameters

logger = logging.getLogger(__name__)

CUSTOM_LOGISTICS_SERVER_PATH = (
    Path(__file__).resolve().parent / "custom_mcp" / "logistics_server.py"
)

GOOGLE_MAPS_MCP_URL_DEFAULT = "https://mapstools.googleapis.com/mcp"
MAPS_TOOLS_OAUTH_SCOPE = "https://www.googleapis.com/auth/maps-platform.mapstools"
CLOUD_PLATFORM_SCOPE = "https://www.googleapis.com/auth/cloud-platform"

_AUTH_LOCK = threading.Lock()
_CACHED_MAPS_CREDS: Any = None
_CACHED_PROJECT_ID: str | None = None


def _resolve_project_id() -> str:
    """Resolve the active GCP project ID from environment or ADC."""
    env_project = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
    if env_project:
        return env_project
    _, adc_project = google.auth.default(scopes=[CLOUD_PLATFORM_SCOPE])
    return adc_project or ""


def _get_maps_mcp_headers(_readonly_context: Any = None) -> dict[str, str]:
    """Build dynamic authentication headers for Google's managed Maps MCP server.

    Supports either:
    1. ``GOOGLE_MAPS_API_KEY`` (passed via ``X-Goog-Api-Key``), or
    2. Google Cloud OAuth credentials scoped to ``maps-platform.mapstools``
       (automatically minting a scoped service-account token when user ADC lacks
       the Maps Tools scope).
    """
    global _CACHED_MAPS_CREDS, _CACHED_PROJECT_ID

    api_key = os.getenv("GOOGLE_MAPS_API_KEY", "").strip()
    project_id = _resolve_project_id()

    if api_key:
        headers = {"X-Goog-Api-Key": api_key}
        if project_id:
            headers["x-goog-user-project"] = project_id
        return headers

    with _AUTH_LOCK:
        request = google.auth.transport.requests.Request()
        if _CACHED_MAPS_CREDS is None or _CACHED_PROJECT_ID != project_id:
            source_creds, detected_project = google.auth.default(
                scopes=[CLOUD_PLATFORM_SCOPE, MAPS_TOOLS_OAUTH_SCOPE]
            )
            effective_project = project_id or (detected_project or "")
            sa_email = os.getenv(
                "MAPS_MCP_SERVICE_ACCOUNT",
                f"{effective_project}@{effective_project}.iam.gserviceaccount.com"
                if effective_project
                else "",
            ).strip()

            # User OAuth tokens from `gcloud auth application-default login` only
            # carry `cloud-platform` scope, whereas Google's Maps MCP endpoint
            # (`mapstools.googleapis.com/mcp`) requires `maps-platform.mapstools`.
            # Service Account / Compute credentials accept arbitrary target scopes.
            cred_scopes = getattr(source_creds, "scopes", None) or ()
            if sa_email and not hasattr(source_creds, "service_account_email"):
                _CACHED_MAPS_CREDS = google.auth.impersonated_credentials.Credentials(
                    source_credentials=source_creds,
                    target_principal=sa_email,
                    target_scopes=[
                        CLOUD_PLATFORM_SCOPE,
                        MAPS_TOOLS_OAUTH_SCOPE,
                    ],
                )
            else:
                _CACHED_MAPS_CREDS = source_creds
                if not cred_scopes and hasattr(source_creds, "with_scopes"):
                    _CACHED_MAPS_CREDS = source_creds.with_scopes(
                        [CLOUD_PLATFORM_SCOPE, MAPS_TOOLS_OAUTH_SCOPE]
                    )
            _CACHED_PROJECT_ID = effective_project

        if not _CACHED_MAPS_CREDS.valid or _CACHED_MAPS_CREDS.expired:
            _CACHED_MAPS_CREDS.refresh(request)

        headers = {"Authorization": f"Bearer {_CACHED_MAPS_CREDS.token}"}
        if _CACHED_PROJECT_ID:
            headers["x-goog-user-project"] = _CACHED_PROJECT_ID
        return headers


def create_custom_logistics_mcp_toolset() -> McpToolset:
    """Create the McpToolset connected via stdio to our custom Python MCP server."""
    server_script = str(CUSTOM_LOGISTICS_SERVER_PATH)
    return McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command=sys.executable,
                args=[server_script],
            ),
            timeout=30.0,
        ),
        tool_list_cache_ttl_seconds=300.0,
    )


def create_google_maps_mcp_toolset() -> McpToolset:
    """Create the McpToolset for Google's Maps MCP server (HTTP or stdio).

    - Default (`MAPS_MCP_TRANSPORT=http`): Connects to Google's official managed
      Maps MCP endpoint (`https://mapstools.googleapis.com/mcp`) via
      `StreamableHTTPConnectionParams` and dynamic auth headers.
    - Optional (`MAPS_MCP_TRANSPORT=stdio`): Connects via `StdioConnectionParams`
      and `StdioServerParameters(command=MAPS_MCP_COMMAND, args=MAPS_MCP_ARGS,
      env=maps_mcp_env)` matching the workshop slide snippet.
    """
    transport = os.getenv("MAPS_MCP_TRANSPORT", "http").strip().lower()
    if transport == "stdio":
        maps_mcp_command = os.getenv("MAPS_MCP_COMMAND", "npx").strip()
        raw_args = os.getenv(
            "MAPS_MCP_ARGS", "-y @modelcontextprotocol/server-google-maps"
        )
        maps_mcp_args = shlex.split(raw_args)
        maps_mcp_env: dict[str, str] = {}
        api_key = os.getenv("GOOGLE_MAPS_API_KEY", "").strip()
        if api_key:
            maps_mcp_env["GOOGLE_MAPS_API_KEY"] = api_key
        return McpToolset(
            connection_params=StdioConnectionParams(
                server_params=StdioServerParameters(
                    command=maps_mcp_command,
                    args=maps_mcp_args,
                    env=maps_mcp_env or None,
                ),
                timeout=30.0,
            ),
            tool_list_cache_ttl_seconds=300.0,
        )

    maps_mcp_url = os.getenv("MAPS_MCP_URL", GOOGLE_MAPS_MCP_URL_DEFAULT).strip()
    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=maps_mcp_url,
            timeout=30.0,
        ),
        header_provider=_get_maps_mcp_headers,
        tool_list_cache_ttl_seconds=300.0,
    )
