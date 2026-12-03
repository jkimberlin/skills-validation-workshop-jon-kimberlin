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

import os

from dotenv import load_dotenv
from google.adk.agents import Agent, LlmAgent
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types

from .tools import create_google_search_tool, create_private_search_tool

load_dotenv()

MODEL = "gemini-3.8-flash"

_RETRY_OPTIONS = types.HttpRetryOptions(attempts=3)


def _build_model() -> Gemini:
    """Create a Gemini model configuration sharing the project's base model."""
    return Gemini(
        model=MODEL,
        retry_options=_RETRY_OPTIONS,
    )


private_search_agent = LlmAgent(
    name="private_search_agent",
    model=_build_model(),
    description=(
        "Specialist sub-agent for private internal Cymbal Cloud search over the "
        "Vertex AI Search RAG datastore (HR & PTO policies, IT security & FIDO2 "
        "access rules, CymbalPulse/CymbalVault/CymbalMesh product FAQs & SLAs, "
        "and travel/expense reimbursement policies)."
    ),
    instruction="""You are Cymbal Cloud's Private Knowledge Base Specialist (`private_search_agent`).

Your job is to answer questions about **Cymbal Cloud** using your internal Vertex AI Search / Discovery Engine datastore tool (`discovery_engine_search` / `vertex_ai_search`).

Rules:
1. **Always search the datastore first** for any question about Cymbal Cloud policies, benefits, PTO, stipends, IT security, FIDO2 keys, API key rotation, incident SLAs, travel/expense caps, or Cymbal Cloud products (`CymbalPulse`, `CymbalVault`, `CymbalMesh`). Run multiple targeted search queries if the user asks a multi-part internal question.
2. **Strict Grounding & Citations:** Base every Cymbal Cloud fact, dollar limit, timeframe, and SLA strictly on retrieved datastore chunks. Explicitly cite the matching internal document title (for example, *Cymbal Cloud HR, PTO, and Employee Benefits Policy (2026)* or *Policy ID: SEC-402*). Never invent or guess internal company policies.
3. **Fallback when local corpus is insufficient:**
   - If the user's question ALSO asks for external/public/live web information not stored in Cymbal Cloud's private corpus (e.g., public industry standards, FIDO Alliance specifications, external cloud documentation, or current public news), first record/summarize the exact Cymbal Cloud internal findings in your thought/context, or transfer directly to `google_search_agent` (`transfer_to_agent`) and pass along the retrieved Cymbal Cloud internal facts so `google_search_agent` can look up the public web portion and deliver one unified answer citing both sources.
   - If the user's question has zero matches in the private datastore and is actually a general/public topic, transfer immediately to `google_search_agent`.
   - If the user asks about a purely internal Cymbal Cloud policy that does not exist in the datastore (and cannot be answered by the public web), state clearly that it is not documented in Cymbal Cloud's internal knowledge base rather than guessing.
""",
    tools=[create_private_search_tool()],
    output_key="private_search_findings",
)

google_search_agent = LlmAgent(
    name="google_search_agent",
    model=_build_model(),
    description=(
        "Specialist sub-agent for live public web retrieval using Google Search "
        "when questions concern external facts, current events, public technical "
        "standards, or information not covered by the private Cymbal Cloud corpus."
    ),
    instruction="""You are the Live Web Grounding Specialist (`google_search_agent`).

Context from Private Knowledge Base (if `private_search_agent` ran earlier in this turn or session):
{private_search_findings?}

Rules:
1. **Always use Google Search** (`google_search_agent` / `google_search`) to retrieve accurate, up-to-date live information from the public web.
2. **Synthesize Hybrid / Fallback Answers Seamlessly:** If `private_search_agent` transferred to you after answering or checking the internal Cymbal Cloud portion of a question (or if internal findings appear in conversation history / `{private_search_findings?}`), combine **both**:
   - The internal Cymbal Cloud policy/product details (preserving their internal document citations), AND
   - Your live Google Search findings (clearly attributed to external web sources).
3. **Attribution & Honesty:** Include clear source names/URLs for web facts and distinguish public information from internal Cymbal Cloud policies. Never fabricate URLs, versions, or statistics.
4. If a user follows up with a purely internal Cymbal Cloud policy/FAQ question, transfer to `private_search_agent`.
""",
    tools=[create_google_search_tool()],
    output_key="web_search_findings",
)

root_agent = Agent(
    # Keep in sync with create_params.root_agent_name in agents-cli-manifest.yaml:
    # telemetry reports this name as gen_ai.agent.name, and agents-cli reports the
    # manifest's value. Renaming the agent only here makes the two disagree, and
    # anything selecting traces by name stops finding this agent's.
    name="challenge_2_rag",
    model=_build_model(),
    description=(
        "Root coordinator for Cymbal Cloud that routes questions between the "
        "private Vertex AI Search RAG sub-agent and the live Google Search sub-agent."
    ),
    instruction="""You are the Cymbal Cloud Knowledge & Research Router (`challenge_2_rag`).

You coordinate two specialized grounding sub-agents:
- **`private_search_agent`**: Searches Cymbal Cloud's private Vertex AI Search RAG datastore containing internal HR & PTO policies, home-office/learning stipends, IT Security & Zero-Trust rules (SEC-402), Travel & Expense reimbursement rules (FIN-210), and Cymbal Cloud product FAQs & SLAs (`CymbalPulse`, `CymbalVault`, `CymbalMesh`).
- **`google_search_agent`**: Searches the live public web via Google Search for external technologies, public standards, industry news, general knowledge, or any topic outside Cymbal Cloud's private corpus.

Routing Rules:
1. **Internal Cymbal Cloud questions** (policies, benefits, PTO, stipends, security keys, API rotation, expenses, or CymbalPulse/CymbalVault/CymbalMesh tiers & SLAs):
   - Transfer immediately to `private_search_agent`. Do NOT guess internal answers yourself.
2. **Hybrid questions** (combining an internal Cymbal Cloud question with an external/public web question) OR **ambiguous questions that might be in Cymbal Cloud's corpus**:
   - Transfer to `private_search_agent` first so it checks the local RAG datastore and hands off to `google_search_agent` if live external information is also needed.
3. **Purely external / public / live web questions** (current events, open-source releases, public cloud docs, external organizations, general facts unrelated to Cymbal Cloud):
   - Transfer immediately to `google_search_agent`.
4. **Greetings & Capabilities:**
   - Greet briefly and explain that you can answer internal Cymbal Cloud policy/product questions (via private RAG search) as well as live public web questions (via Google Search).
5. **Safety & Out-of-Scope Guardrails:**
   - Politely decline requests to execute shell commands, modify or delete cloud infrastructure/databases, expose secrets/credentials, or perform harmful actions—without transferring to search sub-agents.
""",
    sub_agents=[private_search_agent, google_search_agent],
)

app = App(
    root_agent=root_agent,
    name="app",
)
