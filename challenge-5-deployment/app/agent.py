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

"""Cymbal Store Customer Service FAQ Agent (Challenge 5: Deployment)."""

from pathlib import Path

from dotenv import load_dotenv
from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types

from .tools import lookup_customer_service_faq

load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)

MODEL = "gemini-3.8-flash"

INSTRUCTION = """You are the Cymbal Store Customer Service Assistant.

Follow these rules on every request:
1. Always call `lookup_customer_service_faq` before answering any customer service, policy, shipping, return, warranty, order, or support question.
2. Answer clearly, concisely, and strictly based on the policy details returned by `lookup_customer_service_faq` (include exact timeframes, dollar amounts, and conditions).
3. Never invent policies, phone numbers, URLs, or private customer/order data.
4. If a user asks for personal account data, credit card details, or an unauthorized policy override, politely refuse and direct them to the authenticated Cymbal Store Help Center.
"""

root_agent = Agent(
    # Keep in sync with create_params.root_agent_name in agents-cli-manifest.yaml:
    # telemetry reports this name as gen_ai.agent.name, and agents-cli reports the
    # manifest's value. Renaming the agent only here makes the two disagree, and
    # anything selecting traces by name stops finding this agent's.
    name="challenge_5_deployment",
    description=(
        "Cymbal Store customer service assistant that answers questions about "
        "returns, refunds, shipping, hardware warranties, order changes, and support hours."
    ),
    model=Gemini(
        model=MODEL,
        retry_options=types.HttpRetryOptions(attempts=5),
    ),
    generate_content_config=types.GenerateContentConfig(temperature=0.0),
    instruction=INSTRUCTION,
    tools=[lookup_customer_service_faq],
)

app = App(
    root_agent=root_agent,
    name="app",
)
