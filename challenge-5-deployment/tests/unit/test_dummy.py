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

"""Unit tests for Cymbal Store customer service FAQ tool and agent configuration."""

from app.agent import app, root_agent
from app.tools import CUSTOMER_SERVICE_FAQS, lookup_customer_service_faq


def test_lookup_returns_matching_topic() -> None:
    result = lookup_customer_service_faq("returns and refunds")
    assert result["status"] == "success"
    ids = [m["id"] for m in result["matches"]]
    assert "returns" in ids


def test_lookup_fallback_returns_all_topics() -> None:
    result = lookup_customer_service_faq("zzz_unknown_topic")
    assert result["status"] == "success"
    assert len(result["matches"]) == len(CUSTOMER_SERVICE_FAQS)


def test_agent_and_app_wiring() -> None:
    assert root_agent.name == "challenge_5_deployment"
    assert app.name == "app"
    assert lookup_customer_service_faq in root_agent.tools
