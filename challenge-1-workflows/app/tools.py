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

"""Session state tools and grounding callbacks for challenge-1-workflows."""

from typing import Any

from google.adk.agents.callback_context import CallbackContext
from google.adk.tools import ToolContext


def save_request_context(
    user_request: str, tool_context: ToolContext
) -> dict[str, Any]:
    """Persist the user's architecture request and initialize shared session state.

    Call this tool before delegating a new technical or GCP architecture question
    to `advisory_workflow`.

    Args:
        user_request: Concise statement of the user's architecture request and constraints.

    Returns:
        Dictionary confirming saved request context and current adequacy status.
    """
    tool_context.state["user_request"] = user_request
    tool_context.state["user_feedback"] = "None yet."
    tool_context.state["adequacy_status"] = "pending"
    tool_context.state.setdefault("sources", {})
    tool_context.state.setdefault("url_to_short_id", {})
    return {
        "status": "saved",
        "user_request": user_request,
        "adequacy_status": "pending",
    }


def record_user_feedback(
    feedback: str, is_adequate: bool, tool_context: ToolContext
) -> dict[str, Any]:
    """Record the user's adequacy response and optional revision feedback in session state.

    Call this tool whenever the user responds to an adequacy check on a
    previously generated architecture recommendation.

    Args:
        feedback: Summary of the user's approval or requested refinements.
        is_adequate: True if the user confirmed the recommendation is adequate; False if revisions are requested.

    Returns:
        Dictionary confirming the updated adequacy status and feedback.
    """
    adequacy_status = "adequate" if is_adequate else "needs_revision"
    tool_context.state["user_feedback"] = feedback
    tool_context.state["adequacy_status"] = adequacy_status
    return {
        "status": "recorded",
        "adequacy_status": adequacy_status,
        "user_feedback": feedback,
    }


def collect_research_sources_callback(callback_context: CallbackContext) -> None:
    """Harvest web grounding metadata from session events into shared session state."""
    invocation_ctx = getattr(callback_context, "_invocation_context", None)
    session = getattr(invocation_ctx, "session", None)
    if session is None:
        return None

    url_to_short_id: dict[str, str] = dict(
        callback_context.state.get("url_to_short_id", {})
    )
    sources: dict[str, dict[str, Any]] = dict(callback_context.state.get("sources", {}))
    id_counter = len(url_to_short_id) + 1

    for event in getattr(session, "events", []):
        grounding = getattr(event, "grounding_metadata", None)
        chunks = getattr(grounding, "grounding_chunks", None) if grounding else None
        if not chunks:
            continue

        for chunk in chunks:
            web = getattr(chunk, "web", None)
            if not web or not getattr(web, "uri", None):
                continue
            url = web.uri
            domain = getattr(web, "domain", None) or ""
            raw_title = getattr(web, "title", None) or ""
            title = raw_title if raw_title and raw_title != domain else (domain or url)
            if url not in url_to_short_id:
                short_id = f"src-{id_counter}"
                url_to_short_id[url] = short_id
                sources[short_id] = {
                    "short_id": short_id,
                    "title": title,
                    "url": url,
                    "domain": domain,
                }
                id_counter += 1

    callback_context.state["url_to_short_id"] = url_to_short_id
    callback_context.state["sources"] = sources
    return None
