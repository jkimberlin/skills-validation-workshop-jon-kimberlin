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

"""Cymbal Retail & Electronics Customer Service Agent (Challenge 4: Evaluation)."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types

from .prompts import DEFAULT_PROMPT_PROFILE, resolve_instruction
from .tools import list_policy_topics, lookup_company_policy, search_faqs

# Load project .env when running via `adk eval`, `pytest`, or scripts without
# overriding environment variables explicitly set by the caller (e.g. PROMPT_PROFILE).
load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)

MODEL = "gemini-3.8-flash"

_RETRY_OPTIONS = types.HttpRetryOptions(
    attempts=10,
    initial_delay=3.0,
    exp_base=2.0,
    max_delay=60.0,
    jitter=1.0,
    http_status_codes=[408, 429, 500, 502, 503, 504],
)


def build_customer_service_agent(prompt_profile: str | None = None) -> Agent:
    """Builds the Cymbal Customer Service Agent for the specified prompt profile.

    Args:
        prompt_profile: `'baseline'` or `'revised'`. Defaults to the
            `PROMPT_PROFILE` environment variable (or `'revised'` if unset).

    Returns:
        Configured ADK `Agent` instance.
    """
    active_profile = (
        prompt_profile or os.environ.get("PROMPT_PROFILE", DEFAULT_PROMPT_PROFILE)
    ).strip().lower()
    instruction = resolve_instruction(active_profile)

    return Agent(
        # Keep in sync with create_params.root_agent_name in agents-cli-manifest.yaml:
        # telemetry reports this name as gen_ai.agent.name, and agents-cli reports the
        # manifest's value.
        name="challenge_4_evaluation",
        description=(
            "Customer service policy and FAQ assistant for Cymbal Retail & "
            "Electronics (profile: "
            f"{active_profile})."
        ),
        model=Gemini(
            model=MODEL,
            retry_options=_RETRY_OPTIONS,
        ),
        generate_content_config=types.GenerateContentConfig(
            temperature=0.0,
            http_options=types.HttpOptions(retry_options=_RETRY_OPTIONS),
        ),
        instruction=instruction,
        tools=[list_policy_topics, lookup_company_policy, search_faqs],
    )


ACTIVE_PROMPT_PROFILE = os.environ.get(
    "PROMPT_PROFILE", DEFAULT_PROMPT_PROFILE
).strip().lower()

root_agent = build_customer_service_agent(ACTIVE_PROMPT_PROFILE)

app = App(
    root_agent=root_agent,
    name="app",
)
