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

"""Deterministic unit tests for agent structure and state tool contracts."""

from types import SimpleNamespace

from app.agent import (
    advisory_workflow,
    app,
    researcher,
    revision_refiner,
    root_agent,
    validator,
    workflow_refiner,
)
from app.tools import (
    collect_research_sources_callback,
    record_user_feedback,
    save_request_context,
)


def test_agent_hierarchy_and_names() -> None:
    """Verify root_agent, SequentialAgent workflow, and unique parent wiring."""
    assert app.name == "app"
    assert root_agent.name == "challenge_1_workflows"
    assert [a.name for a in root_agent.sub_agents] == [
        "advisory_workflow",
        "revision_refiner",
    ]
    assert [a.name for a in advisory_workflow.sub_agents] == [
        "researcher",
        "validator",
        "workflow_refiner",
    ]
    assert researcher.output_key == "research_findings"
    assert validator.output_key == "validation_report"
    assert workflow_refiner.output_key == "refined_recommendation"
    assert revision_refiner.output_key == "refined_recommendation"


def test_save_request_context_initializes_state() -> None:
    """Verify save_request_context sets user_request and default adequacy keys."""
    ctx = SimpleNamespace(state={})
    result = save_request_context(
        "Design an event-driven ingestion pipeline on GCP.",
        ctx,  # type: ignore[arg-type]
    )
    assert result["status"] == "saved"
    assert (
        ctx.state["user_request"] == "Design an event-driven ingestion pipeline on GCP."
    )
    assert ctx.state["user_feedback"] == "None yet."
    assert ctx.state["adequacy_status"] == "pending"
    assert ctx.state["sources"] == {}
    assert ctx.state["url_to_short_id"] == {}


def test_record_user_feedback_updates_adequacy_status() -> None:
    """Verify record_user_feedback updates adequacy_status for both outcomes."""
    ctx = SimpleNamespace(state={})

    revise = record_user_feedback("Focus on lower cost", False, ctx)  # type: ignore[arg-type]
    assert revise["adequacy_status"] == "needs_revision"
    assert ctx.state["adequacy_status"] == "needs_revision"
    assert ctx.state["user_feedback"] == "Focus on lower cost"

    approve = record_user_feedback("Looks great", True, ctx)  # type: ignore[arg-type]
    assert approve["adequacy_status"] == "adequate"
    assert ctx.state["adequacy_status"] == "adequate"
    assert ctx.state["user_feedback"] == "Looks great"


def test_collect_research_sources_callback_extracts_web_chunks() -> None:
    """Verify grounding chunks are deduplicated into session state sources."""
    chunk_a = SimpleNamespace(
        web=SimpleNamespace(
            uri="https://cloud.google.com/pubsub/docs/overview",
            title="Pub/Sub overview",
            domain="cloud.google.com",
        )
    )
    chunk_dup = SimpleNamespace(
        web=SimpleNamespace(
            uri="https://cloud.google.com/pubsub/docs/overview",
            title="Pub/Sub overview",
            domain="cloud.google.com",
        )
    )
    chunk_b = SimpleNamespace(
        web=SimpleNamespace(
            uri="https://cloud.google.com/bigquery/docs/streaming-data-into-bigquery",
            title="cloud.google.com",
            domain="cloud.google.com",
        )
    )
    event = SimpleNamespace(
        grounding_metadata=SimpleNamespace(
            grounding_chunks=[chunk_a, chunk_dup, chunk_b]
        )
    )
    ctx = SimpleNamespace(
        state={},
        _invocation_context=SimpleNamespace(session=SimpleNamespace(events=[event])),
    )

    collect_research_sources_callback(ctx)  # type: ignore[arg-type]

    assert len(ctx.state["sources"]) == 2
    assert ctx.state["sources"]["src-1"]["title"] == "Pub/Sub overview"
    assert ctx.state["sources"]["src-2"]["title"] == "cloud.google.com"
