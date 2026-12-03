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

"""Integration tests for Cymbal Customer Service streaming and tool invocation."""

from __future__ import annotations

from pathlib import Path

import pytest
from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.evaluation.agent_evaluator import AgentEvaluator
from google.adk.evaluation.eval_config import EvalConfig
from google.adk.evaluation.eval_metrics import BaseCriterion, ToolTrajectoryCriterion
from google.adk.evaluation.eval_set import EvalSet
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from app.agent import app, build_customer_service_agent, root_agent

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_agent_stream_invokes_policy_lookup_tool() -> None:
    """Verifies SSE streaming produces tool calls, tool responses, and text output."""
    session_service = InMemorySessionService()
    session = session_service.create_session_sync(
        user_id="test_user", app_name="app"
    )
    runner = Runner(
        agent=root_agent, session_service=session_service, app_name="app"
    )

    message = types.Content(
        role="user",
        parts=[
            types.Part.from_text(
                text=(
                    "What is the return policy on an opened Cymbal AeroPro drone "
                    "bought 15 days ago?"
                )
            )
        ],
    )

    events = list(
        runner.run(
            new_message=message,
            user_id="test_user",
            session_id=session.id,
            run_config=RunConfig(streaming_mode=StreamingMode.SSE),
        )
    )
    assert len(events) > 0, "Expected at least one event from Runner"

    called_tools: list[str] = []
    tool_responses: list[str] = []
    has_text_content = False

    for event in events:
        if not event.content or not event.content.parts:
            continue
        for part in event.content.parts:
            if part.function_call and part.function_call.name:
                called_tools.append(part.function_call.name)
            if part.function_response and part.function_response.name:
                tool_responses.append(part.function_response.name)
            if part.text:
                has_text_content = True

    assert any(
        name in {"lookup_company_policy", "search_faqs"} for name in called_tools
    ), f"Expected policy/FAQ lookup tool call, got {called_tools}"
    assert len(tool_responses) >= 1, "Expected structured tool response event"
    assert has_text_content, "Expected final text response from agent"


@pytest.mark.asyncio
async def test_agent_evaluator_smoke_on_holdout_case() -> None:
    """Verifies programmatic `AgentEvaluator.evaluate_eval_set` contract."""
    holdout_path = PROJECT_ROOT / "tests" / "eval" / "adk_holdout.evalset.json"
    full_holdout = EvalSet.model_validate_json(
        holdout_path.read_text(encoding="utf-8")
    )
    single_case_set = EvalSet(
        eval_set_id="integration_smoke_evalset",
        name="Integration Smoke EvalSet",
        eval_cases=[full_holdout.eval_cases[0]],
    )
    eval_config = EvalConfig(
        criteria={
            "tool_trajectory_avg_score": ToolTrajectoryCriterion(
                threshold=0.8,
                match_type=ToolTrajectoryCriterion.MatchType.ANY_ORDER,
                ignore_args=True,
            ),
            "response_match_score": BaseCriterion(threshold=0.15),
        },
        parallelism=1,
    )
    revised_app = app.__class__(
        root_agent=build_customer_service_agent("revised"), name="app"
    )
    await AgentEvaluator.evaluate_eval_set(
        agent_module=revised_app,
        eval_set=single_case_set,
        eval_config=eval_config,
        num_runs=1,
        print_detailed_results=False,
        app_name="app",
        parallelism=1,
    )
