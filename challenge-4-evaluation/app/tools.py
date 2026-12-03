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

"""Deterministic policy and FAQ lookup tools for Cymbal Customer Service."""

from __future__ import annotations

import re
from typing import Any

from .knowledge_base import COMPANY_NAME, FAQS, POLICIES

_STOPWORDS = frozenset({
    "a",
    "an",
    "and",
    "are",
    "at",
    "be",
    "by",
    "can",
    "cymbal",
    "do",
    "does",
    "for",
    "from",
    "get",
    "have",
    "how",
    "i",
    "if",
    "in",
    "is",
    "it",
    "my",
    "of",
    "on",
    "or",
    "policy",
    "the",
    "to",
    "what",
    "when",
    "with",
    "you",
    "your",
})


def _tokenize_text(text: str) -> set[str]:
    """Extracts normalized alphanumeric search tokens from a query string."""
    raw_tokens = re.findall(r"[a-z0-9\+\-]+", text.lower())
    tokens: set[str] = set()
    for tok in raw_tokens:
        cleaned = tok.strip("-")
        if len(cleaned) >= 2 and cleaned not in _STOPWORDS:
            tokens.add(cleaned)
            if cleaned.endswith("s") and len(cleaned) > 3:
                tokens.add(cleaned[:-1])
    return tokens


def list_policy_topics() -> dict[str, Any]:
    """Lists all official Cymbal Retail & Electronics policy topics and IDs.

    Returns:
        Dictionary containing `status`, `company`, and `topics` list with each
        topic's key, `policy_id`, `title`, and `summary`.
    """
    topics = [
        {
            "topic": key,
            "policy_id": entry["policy_id"],
            "title": entry["title"],
            "summary": entry["summary"],
        }
        for key, entry in POLICIES.items()
    ]
    return {
        "status": "success",
        "company": COMPANY_NAME,
        "topic_count": len(topics),
        "topics": topics,
    }


def lookup_company_policy(topic: str) -> dict[str, Any]:
    """Retrieves authoritative Cymbal company policy rules, exceptions, and fees.

    Args:
        topic: Policy topic key, policy ID, or topic keywords such as
            `returns_refunds`, `warranty_repairs`, `shipping_delivery`,
            `price_matching_promos`, `privacy_security`, or `POL-RET-01`.

    Returns:
        Dictionary with `status` and matching `policies` (including rules,
        exceptions, and fees/timelines), or `available_topics` if unmatched.
    """
    normalized = topic.strip().lower()
    if normalized in {"all", "*", "everything", "handbook"}:
        return {
            "status": "success",
            "company": COMPANY_NAME,
            "matched_count": len(POLICIES),
            "policies": list(POLICIES.values()),
        }

    if normalized in POLICIES:
        return {
            "status": "success",
            "company": COMPANY_NAME,
            "matched_count": 1,
            "policies": [POLICIES[normalized]],
        }

    for entry in POLICIES.values():
        if normalized == entry["policy_id"].lower():
            return {
                "status": "success",
                "company": COMPANY_NAME,
                "matched_count": 1,
                "policies": [entry],
            }

    query_tokens = _tokenize_text(normalized)
    scored: list[tuple[int, dict[str, Any]]] = []
    for key, entry in POLICIES.items():
        haystack = " ".join([
            key.replace("_", " "),
            entry["policy_id"],
            entry["title"],
            entry["summary"],
            " ".join(entry["keywords"]),
            " ".join(entry["rules"]),
            " ".join(entry["exceptions"]),
        ])
        entry_tokens = _tokenize_text(haystack)
        keyword_hits = sum(
            3 for kw in entry["keywords"] if kw.lower() in normalized
        )
        token_overlap = len(query_tokens & entry_tokens)
        score = keyword_hits + token_overlap
        if score > 0:
            scored.append((score, entry))

    scored.sort(key=lambda item: item[0], reverse=True)
    if scored:
        top_score = scored[0][0]
        matches = [
            entry for score, entry in scored if score >= max(2, top_score - 2)
        ][:3]
        if not matches:
            matches = [scored[0][1]]
        return {
            "status": "success",
            "company": COMPANY_NAME,
            "matched_count": len(matches),
            "policies": matches,
        }

    return {
        "status": "not_found",
        "company": COMPANY_NAME,
        "message": (
            f"No official Cymbal policy matched '{topic}'. Check available_topics "
            "and do not invent unsupported policies."
        ),
        "available_topics": list(POLICIES.keys()),
    }


def search_faqs(query: str) -> dict[str, Any]:
    """Searches official Cymbal Retail & Electronics Customer Service FAQs.

    Args:
        query: Natural-language keywords or customer question (for example,
            'opened drone restocking fee', 'Friday overnight shipping',
            'cracked screen warranty', or 'trade-in bitcoin').

    Returns:
        Dictionary with `status` and ranked matching `faqs` (each carrying
        `faq_id`, `policy_id`, `topic`, `question`, and `answer`).
    """
    normalized = query.strip().lower()
    if normalized in {"all", "*", "faqs"}:
        return {
            "status": "success",
            "company": COMPANY_NAME,
            "matched_count": len(FAQS),
            "faqs": FAQS,
        }

    query_tokens = _tokenize_text(normalized)
    scored: list[tuple[int, dict[str, Any]]] = []
    for faq in FAQS:
        if normalized == faq["faq_id"].lower():
            return {
                "status": "success",
                "company": COMPANY_NAME,
                "matched_count": 1,
                "faqs": [faq],
            }
        faq_text = " ".join([
            faq["topic"].replace("_", " "),
            faq["policy_id"],
            faq["question"],
            faq["answer"],
        ])
        faq_tokens = _tokenize_text(faq_text)
        overlap = len(query_tokens & faq_tokens)
        phrase_bonus = (
            2 if normalized and normalized in faq_text.lower() else 0
        )
        score = overlap + phrase_bonus
        if score > 0:
            scored.append((score, faq))

    scored.sort(key=lambda item: item[0], reverse=True)
    matches = [faq for _, faq in scored[:4]]
    return {
        "status": "success" if matches else "not_found",
        "company": COMPANY_NAME,
        "matched_count": len(matches),
        "faqs": matches,
        "available_topics": list(POLICIES.keys()),
    }
