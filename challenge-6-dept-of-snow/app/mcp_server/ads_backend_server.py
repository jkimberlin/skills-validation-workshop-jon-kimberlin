"""ADS Backend MCP server exposing snowplow fleet, road closures, and dispatch tools."""

from __future__ import annotations

from typing import Any

import mcp.types as mcp_types
from mcp.server.mcpserver import MCPServer

PLOW_FLEET: dict[str, dict[str, Any]] = {
    "PLOW-101": {
        "plow_id": "PLOW-101",
        "district": "anchorage",
        "current_location": "Anchorage Central Depot (Glenn Hwy MP 5)",
        "status": "AVAILABLE",
        "salt_sand_pct": 85,
        "shift_hours_remaining": 6.5,
        "equipment": "Heavy tandem wing plow + liquid de-icer",
    },
    "PLOW-104": {
        "plow_id": "PLOW-104",
        "district": "girdwood",
        "current_location": "Girdwood Station (Seward Hwy MP 90)",
        "status": "AVAILABLE",
        "salt_sand_pct": 90,
        "shift_hours_remaining": 8.0,
        "equipment": "Mountain rotary blower + heavy front blade",
    },
    "PLOW-108": {
        "plow_id": "PLOW-108",
        "district": "anchorage",
        "current_location": "Tudor Rd Staging Yard, Anchorage",
        "status": "AVAILABLE",
        "salt_sand_pct": 40,
        "shift_hours_remaining": 1.5,
        "equipment": "Standard urban arterial plow",
    },
    "PLOW-202": {
        "plow_id": "PLOW-202",
        "district": "fairbanks",
        "current_location": "Parks Hwy MP 352, Fairbanks",
        "status": "ACTIVE",
        "salt_sand_pct": 70,
        "shift_hours_remaining": 5.0,
        "equipment": "Arctic grader wing plow",
    },
    "PLOW-305": {
        "plow_id": "PLOW-305",
        "district": "palmer",
        "current_location": "Palmer-Wasilla Maintenance Shop",
        "status": "MAINTENANCE",
        "salt_sand_pct": 0,
        "shift_hours_remaining": 0.0,
        "equipment": "Hydraulic pump service in progress",
    },
}

ROAD_CORRIDORS: dict[str, dict[str, Any]] = {
    "SEWARD-HWY-MP75-90": {
        "corridor_id": "SEWARD-HWY-MP75-90",
        "name": "Seward Highway MP 75-90 (Turnagain Pass / Portage to Girdwood)",
        "priority_tier": "Tier 1",
        "status": "CLOSED",
        "snow_accumulation_inches": 14.0,
        "sustained_wind_mph": 52,
        "visibility_miles": 0.1,
        "hazard": "Whiteout ground blizzard and high avalanche hazard; joint ADS Supervisor + Alaska State Troopers sign-off required before reopening.",
        "nearest_shelter": "Girdwood Community Hub Shelter (MP 90)",
    },
    "GLENN-HWY-MP1-35": {
        "corridor_id": "GLENN-HWY-MP1-35",
        "name": "Glenn Highway MP 1-35 (Anchorage to Palmer)",
        "priority_tier": "Tier 1",
        "status": "OPEN_WITH_ADVISORY",
        "snow_accumulation_inches": 3.5,
        "sustained_wind_mph": 24,
        "visibility_miles": 1.5,
        "hazard": "Blowing snow and icy bridge decks; reduced speeds advised.",
        "nearest_shelter": "Palmer Civic Warming Center",
    },
    "PARKS-HWY-MP35-72": {
        "corridor_id": "PARKS-HWY-MP35-72",
        "name": "Parks Highway MP 35-72 (Wasilla to Willow)",
        "priority_tier": "Tier 1",
        "status": "OPEN_WITH_ADVISORY",
        "snow_accumulation_inches": 4.5,
        "sustained_wind_mph": 18,
        "visibility_miles": 2.0,
        "hazard": "Moderate snow accumulation; active plowing requested.",
        "nearest_shelter": "Wasilla Menard Sports Complex Shelter",
    },
    "TUDOR-RD-ANC": {
        "corridor_id": "TUDOR-RD-ANC",
        "name": "Tudor Road Hospital Arterial (Anchorage)",
        "priority_tier": "Tier 2",
        "status": "OPEN",
        "snow_accumulation_inches": 4.2,
        "sustained_wind_mph": 12,
        "visibility_miles": 3.0,
        "hazard": "Packed snow near hospital access ramps.",
        "nearest_shelter": "Anchorage Egan Warming Center",
    },
}

_READ_ONLY = mcp_types.ToolAnnotations(read_only_hint=True, destructive_hint=False)
_WRITE_SAFE = mcp_types.ToolAnnotations(read_only_hint=False, destructive_hint=False)


def get_plow_fleet_status(district: str) -> dict[str, Any]:
    """Query live ADS snowplow fleet availability, salt/sand load, and shift hours.

    Args:
        district: District filter ('all', 'anchorage', 'girdwood', 'fairbanks', 'palmer') or plow ID.
    """
    q = district.strip().lower()
    if q in ("", "all", "*"):
        units = list(PLOW_FLEET.values())
    else:
        units = [
            p
            for p in PLOW_FLEET.values()
            if q in p["district"].lower()
            or q == p["plow_id"].lower()
            or q in p["current_location"].lower()
        ]
    return {"status": "success", "count": len(units), "plows": units}


def get_ads_road_closures(corridor: str) -> dict[str, Any]:
    """Query live ADS highway closure status, wind/visibility telemetry, and shelters.

    Args:
        corridor: Corridor filter ('all', 'seward', 'turnagain', 'glenn', 'parks', 'tudor').
    """
    q = corridor.strip().lower()
    if q in ("", "all", "*"):
        matches = list(ROAD_CORRIDORS.values())
    else:
        matches = [
            c
            for c in ROAD_CORRIDORS.values()
            if q in c["corridor_id"].lower()
            or q in c["name"].lower()
            or q in c["status"].lower()
        ]
    return {"status": "success", "count": len(matches), "corridors": matches}


def dispatch_snowplow(
    plow_id: str, corridor: str, priority_tier: str
) -> dict[str, Any]:
    """Dispatch an available ADS snowplow while enforcing ADS-SOP-101 shift and salt safety rules.

    Args:
        plow_id: Exact plow identifier (e.g., 'PLOW-101', 'PLOW-104').
        corridor: Target highway or corridor segment to clear.
        priority_tier: Corridor priority tier ('Tier 1', 'Tier 2', or 'Tier 3').
    """
    pid = plow_id.strip().upper()
    plow = PLOW_FLEET.get(pid)
    if not plow:
        return {
            "status": "error",
            "error": f"Unknown plow_id '{plow_id}'. Valid IDs: {', '.join(PLOW_FLEET)}.",
        }
    if plow["status"] != "AVAILABLE":
        return {
            "status": "rejected",
            "reason": f"{pid} is currently {plow['status']} and cannot be dispatched.",
        }

    is_pass = any(
        kw in corridor.lower() for kw in ("pass", "turnagain", "thompson", "mp 75")
    )
    if is_pass and (
        plow["shift_hours_remaining"] < 2.0 or plow["salt_sand_pct"] < 50
    ):
        return {
            "status": "rejected_safety_policy",
            "policy": "ADS-SOP-101",
            "reason": (
                f"{pid} has {plow['shift_hours_remaining']}h shift remaining and "
                f"{plow['salt_sand_pct']}% salt/sand; mountain passes require >= 2.0h "
                "shift buffer and >= 50% salt/sand load."
            ),
        }

    ticket_id = f"DSP-{pid.split('-')[-1]}-2026"
    return {
        "status": "dispatched",
        "dispatch_ticket": ticket_id,
        "plow_id": pid,
        "assigned_corridor": corridor,
        "priority_tier": priority_tier,
        "origin": plow["current_location"],
        "shift_hours_remaining": plow["shift_hours_remaining"],
        "salt_sand_pct": plow["salt_sand_pct"],
    }


mcp_server = MCPServer(
    name="ads_backend_mcp",
    instructions="ADS storm operations backend for snowplow fleet status, road closures, and dispatch.",
)
mcp_server.tool(name="get_plow_fleet_status", annotations=_READ_ONLY)(
    get_plow_fleet_status
)
mcp_server.tool(name="get_ads_road_closures", annotations=_READ_ONLY)(
    get_ads_road_closures
)
mcp_server.tool(name="dispatch_snowplow", annotations=_WRITE_SAFE)(dispatch_snowplow)


if __name__ == "__main__":
    mcp_server.run(transport="stdio")
