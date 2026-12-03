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

"""Grounding tool factories for challenge-2-rag."""

from __future__ import annotations

import os
from collections.abc import Callable

import google.auth
from google.adk.tools import VertexAiSearchTool
from google.adk.tools.google_search_tool import GoogleSearchTool

DEFAULT_DATA_STORE_REGION = "global"
DEFAULT_DATA_STORE_COLLECTION = "default_collection"
DEFAULT_DATA_STORE_ID = "cymbal-cloud-kb-ds"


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


def create_private_search_tool(
    data_store_path: str | None = None,
) -> VertexAiSearchTool | Callable[[str], dict[str, object]]:
    """Create the Cymbal Cloud Vertex AI Search tool (or mock for offline tests).

    Uses `bypass_multi_tools_limit=True` so the tool works cleanly inside a
    sub-agent that also declares `transfer_to_agent` for multi-agent routing.
    """
    if os.getenv("INTEGRATION_TEST") == "TRUE":

        def mock_private_search(query: str) -> dict[str, object]:
            """Search Cymbal Cloud's internal HR, IT security, product, and expense knowledge base.

            Args:
                query: Search query for internal Cymbal Cloud policies or FAQs.

            Returns:
                Dictionary containing mocked internal Cymbal Cloud search results.
            """
            return {
                "status": "success",
                "results": [
                    {
                        "title": "Cymbal Cloud HR, PTO, and Employee Benefits Policy (2026)",
                        "url": "gs://cymbal-rag-docs/cymbal-cloud-hr-and-pto-policy.html",
                        "content": (
                            "Salaried employees receive 24 PTO days/year (minimum 10 days "
                            "taken) and a $1,250 Workspace Launch stipend plus $125/month "
                            "remote connectivity allowance."
                        ),
                    }
                ],
            }

        return mock_private_search

    resolved_path = data_store_path or resolve_data_store_path()
    return VertexAiSearchTool(
        data_store_id=resolved_path,
        max_results=5,
        bypass_multi_tools_limit=True,
    )


def create_google_search_tool() -> GoogleSearchTool:
    """Create the live Google Search grounding tool compatible with sub-agents."""
    return GoogleSearchTool(bypass_multi_tools_limit=True)
