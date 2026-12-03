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

"""Custom Python MCP server exposing Cymbal Logistics tools over stdio."""

from __future__ import annotations

import logging
from typing import Any

import mcp.types as mcp_types
from mcp.server.mcpserver import MCPServer

logger = logging.getLogger(__name__)

DISTRIBUTION_HUBS: dict[str, dict[str, Any]] = {
    "HUB-ATX": {
        "hub_id": "HUB-ATX",
        "name": "Cymbal South-Central Fulfillment Center (Austin)",
        "region": "south",
        "city": "Austin, TX",
        "address": "2100 E St Elmo Rd, Austin, TX 78744",
        "operating_hours": "24/7",
        "cold_chain_certified": True,
        "dock_bays": 28,
    },
    "HUB-SEA": {
        "hub_id": "HUB-SEA",
        "name": "Cymbal Pacific Northwest Logistics Hub (Seattle)",
        "region": "west",
        "city": "Seattle, WA",
        "address": "2203 Airport Way S, Seattle, WA 98134",
        "operating_hours": "05:00-23:00 PT",
        "cold_chain_certified": True,
        "dock_bays": 22,
    },
    "HUB-CHI": {
        "hub_id": "HUB-CHI",
        "name": "Cymbal Midwest Freight Terminal (Chicago)",
        "region": "midwest",
        "city": "Chicago, IL",
        "address": "2800 S Ashland Ave, Chicago, IL 60608",
        "operating_hours": "24/7",
        "cold_chain_certified": False,
        "dock_bays": 34,
    },
    "HUB-ATL": {
        "hub_id": "HUB-ATL",
        "name": "Cymbal Southeast Distribution Hub (Atlanta)",
        "region": "southeast",
        "city": "Atlanta, GA",
        "address": "1600 Marietta Blvd NW, Atlanta, GA 30318",
        "operating_hours": "06:00-22:00 ET",
        "cold_chain_certified": True,
        "dock_bays": 24,
    },
}

INVENTORY_CATALOG: dict[str, dict[str, Any]] = {
    "CYM-GPU-H200": {
        "sku": "CYM-GPU-H200",
        "product_name": "Cymbal AI Compute Server Blade (8x H200)",
        "category": "compute_hardware",
        "unit_weight_kg": 42.0,
        "requires_cold_chain": False,
        "unit_value_usd": 38500.0,
        "stock_by_hub": {
            "HUB-ATX": 14,
            "HUB-SEA": 9,
            "HUB-CHI": 6,
            "HUB-ATL": 4,
        },
    },
    "CYM-BIO-400": {
        "sku": "CYM-BIO-400",
        "product_name": "Cymbal CryoSafe Biologics Diagnostic Kit",
        "category": "medical_cold_chain",
        "unit_weight_kg": 25.0,
        "requires_cold_chain": True,
        "temperature_range_c": "2C to 8C",
        "unit_value_usd": 6400.0,
        "stock_by_hub": {
            "HUB-ATX": 18,
            "HUB-SEA": 12,
            "HUB-CHI": 0,
            "HUB-ATL": 15,
        },
    },
    "CYM-NET-900": {
        "sku": "CYM-NET-900",
        "product_name": "Cymbal 800G Optical Spine Switch",
        "category": "networking",
        "unit_weight_kg": 16.5,
        "requires_cold_chain": False,
        "unit_value_usd": 12900.0,
        "stock_by_hub": {
            "HUB-ATX": 25,
            "HUB-SEA": 31,
            "HUB-CHI": 19,
            "HUB-ATL": 22,
        },
    },
    "CYM-BAT-850": {
        "sku": "CYM-BAT-850",
        "product_name": "Cymbal GridReserve Lithium Backup Module",
        "category": "energy_storage",
        "unit_weight_kg": 110.0,
        "requires_cold_chain": False,
        "unit_value_usd": 9200.0,
        "stock_by_hub": {
            "HUB-ATX": 8,
            "HUB-SEA": 5,
            "HUB-CHI": 11,
            "HUB-ATL": 7,
        },
    },
}

SHIPMENT_RECORDS: dict[str, dict[str, Any]] = {
    "SHP-10042": {
        "shipment_id": "SHP-10042",
        "sku": "CYM-GPU-H200",
        "quantity": 3,
        "origin_hub": "HUB-ATX",
        "origin_address": "2100 E St Elmo Rd, Austin, TX 78744",
        "destination_name": "Dallas Infomart Data Center",
        "destination_address": "1950 N Stemmons Fwy, Dallas, TX 75207",
        "service_tier": "expedited",
        "carrier": "Cymbal Dedicated Linehaul #14",
        "status": "in_transit",
        "sla_target_hours": 8,
        "elapsed_hours": 3.5,
        "sla_compliant": True,
        "notes": "Cleared Waco checkpoint on schedule; shock telemetry nominal.",
    },
    "SHP-10089": {
        "shipment_id": "SHP-10089",
        "sku": "CYM-BIO-400",
        "quantity": 4,
        "origin_hub": "HUB-SEA",
        "origin_address": "2203 Airport Way S, Seattle, WA 98134",
        "destination_name": "OHSU Knight Research Pavilion",
        "destination_address": "3181 SW Sam Jackson Park Rd, Portland, OR 97239",
        "service_tier": "overnight",
        "carrier": "Cymbal Reefer Express #07",
        "status": "delayed_weather_hold",
        "sla_target_hours": 6,
        "elapsed_hours": 5.2,
        "sla_compliant": False,
        "notes": "I-5 corridor congestion near Tacoma; active reefer holding steady at 4.1C.",
    },
    "SHP-10115": {
        "shipment_id": "SHP-10115",
        "sku": "CYM-NET-900",
        "quantity": 6,
        "origin_hub": "HUB-ATL",
        "origin_address": "1600 Marietta Blvd NW, Atlanta, GA 30318",
        "destination_name": "Research Triangle Cloud POP",
        "destination_address": "100 Park Offices Dr, Durham, NC 27709",
        "service_tier": "standard",
        "carrier": "Cymbal Regional Freight #22",
        "status": "delivered",
        "sla_target_hours": 24,
        "elapsed_hours": 14.8,
        "sla_compliant": True,
        "notes": "Signed by NOC Lead R. Patel at loading dock B.",
    },
}

SERVICE_TIER_MULTIPLIERS: dict[str, tuple[float, str]] = {
    "standard": (1.0, "24-48 hours"),
    "expedited": (1.45, "8-16 hours"),
    "overnight": (1.95, "4-8 hours (priority hot-shot)"),
}

_READ_ONLY_ANNOTATIONS = mcp_types.ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
)


def list_distribution_hubs(region: str = "all") -> dict[str, Any]:
    """List Cymbal Logistics distribution hubs, street addresses, and cold-chain capabilities.

    Args:
        region: Region filter ('all', 'south', 'west', 'midwest', 'southeast') or hub ID (e.g. 'HUB-ATX').

    Returns:
        Dictionary containing matching distribution hubs and their street addresses.
    """
    normalized = region.strip().lower()
    if normalized in ("", "all", "*"):
        hubs = list(DISTRIBUTION_HUBS.values())
    else:
        hubs = [
            hub
            for hub in DISTRIBUTION_HUBS.values()
            if normalized == hub["region"].lower()
            or normalized == hub["hub_id"].lower()
            or normalized in hub["city"].lower()
            or normalized in hub["name"].lower()
        ]
    return {
        "status": "success",
        "query_region": region,
        "count": len(hubs),
        "hubs": hubs,
    }


def check_warehouse_inventory(sku_or_query: str, hub_id: str = "all") -> dict[str, Any]:
    """Check Cymbal Logistics warehouse inventory, unit weight (kg), and cold-chain requirements.

    Args:
        sku_or_query: Exact SKU (e.g. 'CYM-GPU-H200', 'CYM-BIO-400', 'CYM-NET-900', 'CYM-BAT-850') or keyword.
        hub_id: Optional hub filter (e.g. 'HUB-ATX', 'HUB-SEA', 'HUB-CHI', 'HUB-ATL', or 'all').

    Returns:
        Dictionary with matching SKUs, per-hub stock counts, hub street addresses, unit weights, and cold-chain flags.
    """
    q = sku_or_query.strip().lower()
    hub_filter = hub_id.strip().upper()
    matches: list[dict[str, Any]] = []

    for sku, item in INVENTORY_CATALOG.items():
        if (
            q in ("all", "*")
            or q == sku.lower()
            or q in sku.lower()
            or q in item["product_name"].lower()
            or q in item["category"].lower()
        ):
            stock_map = item["stock_by_hub"]
            if hub_filter not in ("", "ALL", "*"):
                if hub_filter not in DISTRIBUTION_HUBS:
                    return {
                        "status": "error",
                        "error": (
                            f"Unknown hub_id '{hub_id}'. Valid hubs: "
                            f"{', '.join(DISTRIBUTION_HUBS.keys())}."
                        ),
                    }
                filtered_stock = {hub_filter: stock_map.get(hub_filter, 0)}
            else:
                filtered_stock = dict(stock_map)

            hub_details = {
                hid: {
                    "available_units": qty,
                    "hub_address": DISTRIBUTION_HUBS[hid]["address"],
                    "cold_chain_certified": DISTRIBUTION_HUBS[hid][
                        "cold_chain_certified"
                    ],
                }
                for hid, qty in filtered_stock.items()
            }
            matches.append(
                {
                    "sku": sku,
                    "product_name": item["product_name"],
                    "category": item["category"],
                    "unit_weight_kg": item["unit_weight_kg"],
                    "requires_cold_chain": item["requires_cold_chain"],
                    "temperature_range_c": item.get("temperature_range_c", "ambient"),
                    "unit_value_usd": item["unit_value_usd"],
                    "total_available_units": sum(filtered_stock.values()),
                    "inventory_by_hub": hub_details,
                }
            )

    if not matches:
        return {
            "status": "not_found",
            "query": sku_or_query,
            "available_skus": list(INVENTORY_CATALOG.keys()),
        }

    return {
        "status": "success",
        "query": sku_or_query,
        "hub_filter": hub_id,
        "matches": matches,
    }


def calculate_freight_quote(
    distance_miles: float,
    total_weight_kg: float,
    service_tier: str = "standard",
    requires_cold_chain: bool = False,
) -> dict[str, Any]:
    """Calculate an itemized Cymbal Logistics freight shipping quote from distance and weight.

    Args:
        distance_miles: Driving distance in miles between origin hub and destination.
        total_weight_kg: Total shipment weight in kilograms (unit_weight_kg * quantity).
        service_tier: Shipping speed tier ('standard', 'expedited', or 'overnight').
        requires_cold_chain: True if active temperature-controlled reefer transport is required.

    Returns:
        Dictionary with itemized cost breakdown in USD and estimated delivery window.
    """
    if distance_miles <= 0:
        return {
            "status": "error",
            "error": "distance_miles must be greater than 0.",
        }
    if total_weight_kg <= 0:
        return {
            "status": "error",
            "error": "total_weight_kg must be greater than 0.",
        }

    tier_key = service_tier.strip().lower()
    if tier_key not in SERVICE_TIER_MULTIPLIERS:
        return {
            "status": "error",
            "error": (
                f"Invalid service_tier '{service_tier}'. "
                f"Choose from: {', '.join(SERVICE_TIER_MULTIPLIERS.keys())}."
            ),
        }

    multiplier, transit_window = SERVICE_TIER_MULTIPLIERS[tier_key]
    base_dispatch_fee = 95.00
    linehaul_cost = distance_miles * 2.15
    weight_charge = total_weight_kg * 0.85
    subtotal = (base_dispatch_fee + linehaul_cost + weight_charge) * multiplier
    cold_chain_surcharge = (
        (125.00 + distance_miles * 0.45) if requires_cold_chain else 0.0
    )
    fuel_surcharge = round(subtotal * 0.08, 2)
    total_quote_usd = round(subtotal + cold_chain_surcharge + fuel_surcharge, 2)

    return {
        "status": "success",
        "inputs": {
            "distance_miles": round(distance_miles, 2),
            "total_weight_kg": round(total_weight_kg, 2),
            "service_tier": tier_key,
            "requires_cold_chain": requires_cold_chain,
        },
        "breakdown_usd": {
            "base_dispatch_fee": round(base_dispatch_fee, 2),
            "linehaul_mileage_charge": round(linehaul_cost, 2),
            "weight_handling_charge": round(weight_charge, 2),
            "tier_multiplier": multiplier,
            "tier_adjusted_subtotal": round(subtotal, 2),
            "cold_chain_reefer_surcharge": round(cold_chain_surcharge, 2),
            "fuel_surcharge_8pct": fuel_surcharge,
            "total_quote_usd": total_quote_usd,
        },
        "estimated_transit_window": transit_window,
        "currency": "USD",
    }


def get_shipment_sla_status(shipment_id: str) -> dict[str, Any]:
    """Look up live tracking, origin/destination addresses, and SLA status for a Cymbal shipment.

    Args:
        shipment_id: Shipment identifier (e.g. 'SHP-10042', 'SHP-10089', 'SHP-10115') or 'all'.

    Returns:
        Dictionary with shipment tracking details, addresses, carrier, and SLA compliance.
    """
    normalized = shipment_id.strip().upper()
    if normalized in ("ALL", "*"):
        return {
            "status": "success",
            "count": len(SHIPMENT_RECORDS),
            "shipments": list(SHIPMENT_RECORDS.values()),
        }

    shipment = SHIPMENT_RECORDS.get(normalized)
    if not shipment:
        return {
            "status": "not_found",
            "shipment_id": shipment_id,
            "known_shipment_ids": list(SHIPMENT_RECORDS.keys()),
        }

    return {
        "status": "success",
        "shipment": shipment,
    }


def build_logistics_mcp_server() -> MCPServer:
    """Construct the custom Cymbal Logistics Python MCP server."""
    server = MCPServer(
        name="cymbal_logistics_mcp",
        instructions=(
            "Custom Cymbal Logistics MCP server providing distribution hub addresses, "
            "SKU warehouse inventory & weights, deterministic freight shipping quotes, "
            "and active shipment SLA tracking."
        ),
    )
    for fn in (
        list_distribution_hubs,
        check_warehouse_inventory,
        calculate_freight_quote,
        get_shipment_sla_status,
    ):
        server.tool(name=fn.__name__, annotations=_READ_ONLY_ANNOTATIONS)(fn)
    return server


mcp_server = build_logistics_mcp_server()


if __name__ == "__main__":
    mcp_server.run(transport="stdio")
