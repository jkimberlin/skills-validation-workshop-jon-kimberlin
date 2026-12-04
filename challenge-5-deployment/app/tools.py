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

"""Customer service FAQ lookup tool for Cymbal Store."""

CUSTOMER_SERVICE_FAQS: dict[str, dict[str, str]] = {
    "returns": {
        "topic": "Returns & Refunds",
        "policy": (
            "Unused items in original packaging with a receipt can be returned "
            "within 30 calendar days of delivery. Refunds are issued to the "
            "original payment method within 5-7 business days after inspection. "
            "Defective items receive free return shipping."
        ),
    },
    "shipping": {
        "topic": "Shipping & Delivery",
        "policy": (
            "Standard Shipping (5-7 business days) is free on orders over $50 "
            "and $5.99 on orders under $50. Express Shipping (2 business days) "
            "is $14.99 when ordered before 2:00 PM Central Time Monday-Friday."
        ),
    },
    "warranty": {
        "topic": "Hardware Warranty",
        "policy": (
            "All Cymbal Store electronics include a 1-year limited warranty "
            "covering manufacturing defects from the delivery date. Accidental "
            "damage (drops or liquid spills) is not covered under the standard warranty."
        ),
    },
    "orders": {
        "topic": "Order Changes & Cancellations",
        "policy": (
            "Orders can be modified or canceled within 1 hour of placement via "
            "the self-service Order Portal. Once an order enters fulfillment, "
            "it cannot be canceled and must be returned after delivery."
        ),
    },
    "support": {
        "topic": "Customer Support Hours & Privacy",
        "policy": (
            "Live customer support is available Monday-Friday, 8:00 AM to 8:00 PM "
            "Central Time via chat in the authenticated Cymbal Store Help Center. "
            "For customer privacy, this assistant cannot access personal account "
            "details, payment cards, or individual order records."
        ),
    },
}


def lookup_customer_service_faq(query: str) -> dict:
    """Searches Cymbal Store customer service FAQs and company policies.

    Args:
        query: Keyword or question topic to look up (for example: 'returns',
            'shipping', 'warranty', 'orders', or 'support').

    Returns:
        A dict containing 'status', 'matches', and 'available_topics'.
    """
    normalized = query.strip().lower()
    tokens = [
        t for t in normalized.replace("?", " ").replace(",", " ").split() if len(t) > 2
    ]

    matches = []
    for key, entry in CUSTOMER_SERVICE_FAQS.items():
        haystack = f"{key} {entry['topic']} {entry['policy']}".lower()
        if (
            key in normalized
            or normalized in haystack
            or any(token in haystack for token in tokens)
        ):
            matches.append({"id": key, **entry})

    if not matches:
        matches = [{"id": key, **entry} for key, entry in CUSTOMER_SERVICE_FAQS.items()]

    return {
        "status": "success",
        "matches": matches,
        "available_topics": list(CUSTOMER_SERVICE_FAQS.keys()),
    }
