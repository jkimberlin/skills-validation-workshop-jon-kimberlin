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

"""Unit tests for Cymbal Customer Service tools, prompts, and eval schemas."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from google.adk.evaluation.eval_config import EvalConfig
from google.adk.evaluation.eval_set import EvalSet

from app.agent import MODEL, app, build_customer_service_agent, root_agent
from app.knowledge_base import FAQS, POLICIES
from app.prompts import (
    BASELINE_INSTRUCTION,
    DEFAULT_PROMPT_PROFILE,
    REVISED_INSTRUCTION,
    resolve_instruction,
)
from app.tools import list_policy_topics, lookup_company_policy, search_faqs

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_list_policy_topics_returns_all_five_domains() -> None:
    result = list_policy_topics()
    assert result["status"] == "success"
    assert result["topic_count"] == 5
    returned_ids = {item["policy_id"] for item in result["topics"]}
    assert returned_ids == {
        "POL-RET-01",
        "POL-WAR-01",
        "POL-SHP-01",
        "POL-PRC-01",
        "POL-SEC-01",
    }


@pytest.mark.parametrize(
    ("query", "expected_policy_id"),
    [
        ("returns_refunds", "POL-RET-01"),
        ("POL-WAR-01", "POL-WAR-01"),
        ("Friday Express Overnight cutoff signature", "POL-SHP-01"),
        ("Amazon third-party marketplace flash sale price match", "POL-PRC-01"),
        ("customer credit card PII manager override", "POL-SEC-01"),
    ],
)
def test_lookup_company_policy_resolves_exact_and_keyword_queries(
    query: str, expected_policy_id: str
) -> None:
    result = lookup_company_policy(query)
    assert result["status"] == "success"
    matched_ids = {entry["policy_id"] for entry in result["policies"]}
    assert expected_policy_id in matched_ids


def test_lookup_company_policy_all_and_unknown_topic() -> None:
    all_policies = lookup_company_policy("all")
    assert all_policies["status"] == "success"
    assert all_policies["matched_count"] == len(POLICIES)

    unknown = lookup_company_policy("quantum_hyperdrive_subspace_beacon")
    assert unknown["status"] == "not_found"
    assert set(unknown["available_topics"]) == set(POLICIES.keys())


def test_search_faqs_ranks_relevant_entries() -> None:
    drone_res = search_faqs("opened drone restocking fee")
    assert drone_res["status"] == "success"
    assert drone_res["matched_count"] >= 1
    assert drone_res["faqs"][0]["faq_id"] == "FAQ-01"

    battery_res = search_faqs("swollen bulging laptop battery mail")
    assert battery_res["status"] == "success"
    assert any(item["faq_id"] == "FAQ-05" for item in battery_res["faqs"])

    all_res = search_faqs("all")
    assert all_res["matched_count"] == len(FAQS)


def test_prompt_profiles_and_agent_factory_preserve_conventions() -> None:
    assert DEFAULT_PROMPT_PROFILE == "revised"
    assert resolve_instruction("baseline") == BASELINE_INSTRUCTION
    assert resolve_instruction("REVISED") == REVISED_INSTRUCTION
    assert len(REVISED_INSTRUCTION) > len(BASELINE_INSTRUCTION)

    with pytest.raises(ValueError, match="Unsupported PROMPT_PROFILE"):
        resolve_instruction("invalid_profile")

    baseline_agent = build_customer_service_agent("baseline")
    revised_agent = build_customer_service_agent("revised")

    assert baseline_agent.name == "challenge_4_evaluation"
    assert revised_agent.name == "challenge_4_evaluation"
    assert baseline_agent.instruction == BASELINE_INSTRUCTION
    assert revised_agent.instruction == REVISED_INSTRUCTION
    assert app.name == "app"
    assert root_agent.name == "challenge_4_evaluation"
    assert baseline_agent.model.model == MODEL


def test_generated_eval_datasets_and_configs_validate_cleanly() -> None:
    eval_dir = PROJECT_ROOT / "tests" / "eval"
    core_set = EvalSet.model_validate_json(
        (eval_dir / "adk_evalset.evalset.json").read_text(encoding="utf-8")
    )
    holdout_set = EvalSet.model_validate_json(
        (eval_dir / "adk_holdout.evalset.json").read_text(encoding="utf-8")
    )
    eval_cfg = EvalConfig.model_validate_json(
        (eval_dir / "adk_eval_config.json").read_text(encoding="utf-8")
    )

    assert len(core_set.eval_cases) == 8
    assert len(holdout_set.eval_cases) == 3
    assert "final_response_match_v2" in eval_cfg.criteria
    assert "safety_v1" in eval_cfg.criteria
    assert "rubric_based_final_response_quality_v1" in eval_cfg.criteria

    basic_ds = json.loads(
        (eval_dir / "datasets" / "basic-dataset.json").read_text(
            encoding="utf-8"
        )
    )
    holdout_ds = json.loads(
        (eval_dir / "holdout_datasets" / "holdout-dataset.json").read_text(
            encoding="utf-8"
        )
    )
    assert len(basic_ds["eval_cases"]) == 8
    assert len(holdout_ds["eval_cases"]) == 3
