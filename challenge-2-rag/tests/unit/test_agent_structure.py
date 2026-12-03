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

"""Deterministic unit tests for challenge-2-rag agent structure and tool wiring."""

import os

import pytest
from google.adk.tools import VertexAiSearchTool
from google.adk.tools.google_search_tool import GoogleSearchTool

from app.agent import (
    app,
    google_search_agent,
    private_search_agent,
    root_agent,
)
from app.tools import (
    create_google_search_tool,
    create_private_search_tool,
    resolve_data_store_path,
)


def test_agent_hierarchy_and_names() -> None:
    """Verify root_agent, private RAG sub-agent, and Google Search sub-agent wiring."""
    assert app.name == "app"
    assert root_agent.name == "challenge_2_rag"
    assert [agent.name for agent in root_agent.sub_agents] == [
        "private_search_agent",
        "google_search_agent",
    ]
    assert private_search_agent.output_key == "private_search_findings"
    assert google_search_agent.output_key == "web_search_findings"


def test_subagent_grounding_tools_configured() -> None:
    """Verify each sub-agent uses its dedicated grounding tool with multi-tool bypass."""
    assert len(private_search_agent.tools) == 1
    priv_tool = private_search_agent.tools[0]
    if os.getenv("INTEGRATION_TEST") == "TRUE":
        assert callable(priv_tool)
    else:
        assert isinstance(priv_tool, VertexAiSearchTool)
        assert priv_tool.bypass_multi_tools_limit is True
        assert priv_tool.data_store_id is not None
        assert "/dataStores/" in priv_tool.data_store_id

    assert len(google_search_agent.tools) == 1
    web_tool = google_search_agent.tools[0]
    assert isinstance(web_tool, GoogleSearchTool)
    assert web_tool.bypass_multi_tools_limit is True


def test_resolve_data_store_path_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify resolve_data_store_path constructs full Discovery Engine path from env."""
    monkeypatch.delenv("DATA_STORE_PATH", raising=False)
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "demo-proj")
    monkeypatch.setenv("DATA_STORE_REGION", "global")
    monkeypatch.setenv("DATA_STORE_COLLECTION", "default_collection")
    monkeypatch.setenv("DATA_STORE_ID", "custom-ds")

    assert resolve_data_store_path() == (
        "projects/demo-proj/locations/global"
        "/collections/default_collection/dataStores/custom-ds"
    )


def test_private_search_tool_mock_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify INTEGRATION_TEST=TRUE returns a deterministic mock search callable."""
    monkeypatch.setenv("INTEGRATION_TEST", "TRUE")
    mock_tool = create_private_search_tool(
        "projects/p/locations/global/collections/default_collection/dataStores/ds"
    )
    assert callable(mock_tool)
    res = mock_tool("pto policy")
    assert res["status"] == "success"

    google_tool = create_google_search_tool()
    assert isinstance(google_tool, GoogleSearchTool)
    assert google_tool.bypass_multi_tools_limit is True
