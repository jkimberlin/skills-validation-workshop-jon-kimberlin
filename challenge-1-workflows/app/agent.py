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

from google.adk.agents import Agent, LlmAgent, SequentialAgent
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.tools import google_search
from google.genai import types

from .tools import (
    collect_research_sources_callback,
    record_user_feedback,
    save_request_context,
)

MODEL = "gemini-3.8-flash"

_RETRY_OPTIONS = types.HttpRetryOptions(attempts=3)


def _build_model() -> Gemini:
    """Create a Gemini model configuration sharing the project's base model."""
    return Gemini(
        model=MODEL,
        retry_options=_RETRY_OPTIONS,
    )


def _build_refiner(*, name: str, description: str) -> LlmAgent:
    """Construct a refiner agent reading shared workflow state and user feedback."""
    return LlmAgent(
        name=name,
        model=_build_model(),
        description=description,
        instruction="""You are a principal software and GCP architecture refiner.

Synthesize the research findings, validation feedback, and any user feedback in
session state into a clear, accurate, actionable architecture recommendation.

Shared Session State:
- User Request: {user_request?}
- Research Findings: {research_findings?}
- Validation Report: {validation_report?}
- Collected Grounded Sources: {sources?}
- Latest User Feedback: {user_feedback?}

Requirements:
1. Directly address every requirement and constraint in the user request and any
   latest user feedback.
2. Incorporate every valid gap, trade-off, security, reliability, and cost fix
   identified in the validation report.
3. Include grounded Markdown links to official documentation or verified sources
   from the research findings / collected sources. Never invent pricing numbers,
   SLAs, quotas, or undocumented GCP APIs.
4. Keep the structure crisp: Recommended Architecture, Component Flow, Key
   Trade-offs & Guardrails, and Grounded References.
5. End your response by explicitly asking the user:
   "Is this architecture recommendation adequate for your needs, or would you like me to refine or expand on any part of it?"
""",
        output_key="refined_recommendation",
        disallow_transfer_to_parent=True,
        disallow_transfer_to_peers=True,
    )


researcher = LlmAgent(
    name="researcher",
    model=_build_model(),
    description="Researches GCP services, software architecture patterns, limits, and trade-offs using Google Search.",
    instruction="""You are a GCP and software architecture researcher.

User Request from session state:
{user_request?}

Latest User Feedback (if re-researching):
{user_feedback?}

Instructions:
1. Use `google_search` to look up current Google Cloud services, reference
   architectures, capabilities, limits, and trade-offs relevant to the request.
2. Focus on factual technical details and official documentation. Include source
   titles and URLs for claims.
3. Never guess quotas, pricing, or unsupported features; state clearly if a
   detail could not be verified.
4. Produce a well-organized research brief for the validator and refiner agents.
""",
    tools=[google_search],
    output_key="research_findings",
    after_agent_callback=collect_research_sources_callback,
    disallow_transfer_to_parent=True,
    disallow_transfer_to_peers=True,
)

validator = LlmAgent(
    name="validator",
    model=_build_model(),
    description="Validates researched architecture options against user requirements, reliability, security, and grounding accuracy.",
    instruction="""You are a rigorous architecture validator and reviewer.

Review the research findings against the user's requirements and constraints.

Shared Session State:
- User Request: {user_request?}
- Research Findings: {research_findings?}
- Latest User Feedback: {user_feedback?}

Instructions:
1. Check whether every stated requirement and constraint (scale, latency, cost,
   ops overhead, security, compliance) is addressed.
2. Verify that recommended GCP services and patterns are grounded in the research
   findings and flag any unsupported claims, missing trade-offs, or single points
   of failure.
3. Output a structured validation report with:
   - Validation Verdict (`PASS` or `NEEDS_REFINEMENT`)
   - Verified Strengths
   - Gaps, Risks, or Unverified Claims
   - Concrete Recommendations for the Refiner
""",
    output_key="validation_report",
    disallow_transfer_to_parent=True,
    disallow_transfer_to_peers=True,
)

workflow_refiner = _build_refiner(
    name="workflow_refiner",
    description="Refines researched and validated architecture findings into a final recommendation.",
)

revision_refiner = _build_refiner(
    name="revision_refiner",
    description="Refines the existing architecture recommendation using prior research/validation state and new user feedback.",
)

advisory_workflow = SequentialAgent(
    name="advisory_workflow",
    description="Sequential research -> validation -> refinement workflow for new or broadened GCP and software architecture requests.",
    sub_agents=[researcher, validator, workflow_refiner],
)

root_agent = Agent(
    # Keep in sync with create_params.root_agent_name in agents-cli-manifest.yaml:
    # telemetry reports this name as gen_ai.agent.name, and agents-cli reports the
    # manifest's value. Renaming the agent only here makes the two disagree, and
    # anything selecting traces by name stops finding this agent's.
    name="challenge_1_workflows",
    model=_build_model(),
    description="Root Technical & GCP Architecture Advisor that routes requests to the research-validate-refine workflow and manages adequacy feedback.",
    instruction="""You are the root Technical & GCP Architecture Advisor coordinator.

Shared Session State Summary:
- Current Request: {user_request?}
- Adequacy Status: {adequacy_status?}
- Latest Recommendation Available: {refined_recommendation?}

Routing & Handoff Rules:
1. **New technical or GCP architecture request:**
   - First call `save_request_context` with a clear summary of the user's request
     and constraints.
   - Then transfer control (`transfer_to_agent`) to `advisory_workflow` so the
     specialized `researcher` -> `validator` -> `workflow_refiner` pipeline runs.
2. **User response to an adequacy check (when a recommendation already exists):**
   - If the user confirms the response is adequate / satisfactory / complete:
     call `record_user_feedback(feedback=..., is_adequate=True)` and wrap up
     politely, offering help with any next architecture question.
   - If the user requests targeted adjustments, clarifications, or trade-off tweaks
     that can reuse existing research:
     call `record_user_feedback(feedback=..., is_adequate=False)`, then transfer
     to `revision_refiner`.
   - If the user's feedback introduces a substantially new topic or asks for
     fresh verification/services not yet researched:
     call `record_user_feedback(feedback=..., is_adequate=False)`, then transfer
     to `advisory_workflow`.
3. **Ambiguous greeting or clarification:**
   - Greet briefly and invite a software or GCP architecture question.
4. **Out-of-scope requests:**
   - Politely decline requests outside software/GCP architecture advice (such as
     executing shell commands, modifying cloud resources, handling credentials,
     or non-technical advice) without invoking `advisory_workflow`.
""",
    tools=[save_request_context, record_user_feedback],
    sub_agents=[advisory_workflow, revision_refiner],
)

app = App(
    root_agent=root_agent,
    name="app",
)
