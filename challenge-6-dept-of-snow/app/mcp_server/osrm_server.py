"""Open-source OSRM routing MCP server for Alaska highway corridors."""

from __future__ import annotations

import math
from typing import Any

import httpx
import mcp.types as mcp_types
from mcp.server.mcpserver import MCPServer

OSRM_BASE_URL = "https://router.project-osrm.org/route/v1/driving"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"

# Known Alaska hubs & storm-response waypoints: (latitude, longitude)
ALASKA_WAYPOINTS: dict[str, tuple[float, float]] = {
    "anchorage": (61.2181, -149.9003),
    "tudor": (61.1808, -149.8394),
    "eagle river": (61.3267, -149.5678),
    "girdwood": (60.9431, -149.1664),
    "portage": (60.8319, -148.9844),
    "turnagain pass": (60.7914, -149.1908),
    "whittier": (60.7747, -148.6836),
    "seward": (60.1042, -149.4422),
    "palmer": (61.5997, -149.1128),
    "wasilla": (61.5814, -149.4394),
    "willow": (61.7472, -150.0375),
    "fairbanks": (64.8378, -147.7164),
    "valdez": (61.1308, -146.3483),
    "thompson pass": (61.1322, -145.7336),
    "homer": (59.6425, -151.5483),
}

_READ_ONLY = mcp_types.ToolAnnotations(read_only_hint=True, destructive_hint=False)


def _resolve_coordinates(place: str) -> tuple[float, float] | None:
    """Resolve an Alaska place name to (lat, lon) via table or OSM Nominatim."""
    normalized = place.strip().lower().replace(", ak", "").replace(" alaska", "").strip()
    if normalized in ALASKA_WAYPOINTS:
        return ALASKA_WAYPOINTS[normalized]
    for key, coords in ALASKA_WAYPOINTS.items():
        if key in normalized:
            return coords

    try:
        resp = httpx.get(
            NOMINATIM_URL,
            params={"q": place, "format": "json", "limit": 1},
            headers={"User-Agent": "ADS-Storm-Response-ADK/1.0"},
            timeout=6.0,
        )
        resp.raise_for_status()
        items = resp.json()
        if items:
            return float(items[0]["lat"]), float(items[0]["lon"])
    except Exception:
        return None
    return None


def _haversine_road_estimate(
    origin_coords: tuple[float, float], dest_coords: tuple[float, float]
) -> tuple[float, float]:
    """Fallback road distance (km) and duration (minutes) if public OSRM is unreachable."""
    lat1, lon1 = map(math.radians, origin_coords)
    lat2, lon2 = map(math.radians, dest_coords)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    )
    great_circle_km = 6371.0 * 2 * math.asin(math.sqrt(a))
    road_km = great_circle_km * 1.25
    minutes = (road_km / 80.0) * 60.0
    return road_km, minutes


def calculate_osrm_route(origin: str, destination: str) -> dict[str, Any]:
    """Calculate driving distance and travel time between two Alaska locations via OSRM.

    Args:
        origin: Starting city, depot, or corridor waypoint (e.g., 'Anchorage, AK').
        destination: Target city, pass, or highway waypoint (e.g., 'Girdwood, AK').
    """
    orig_coords = _resolve_coordinates(origin)
    dest_coords = _resolve_coordinates(destination)
    if not orig_coords or not dest_coords:
        return {
            "status": "error",
            "error": (
                f"Could not geocode '{origin}' or '{destination}'. "
                f"Known waypoints: {', '.join(sorted(ALASKA_WAYPOINTS))}."
            ),
        }

    lat1, lon1 = orig_coords
    lat2, lon2 = dest_coords
    osrm_url = f"{OSRM_BASE_URL}/{lon1},{lat1};{lon2},{lat2}"

    try:
        resp = httpx.get(
            osrm_url,
            params={"overview": "false"},
            headers={"User-Agent": "ADS-Storm-Response-ADK/1.0"},
            timeout=10.0,
        )
        resp.raise_for_status()
        payload = resp.json()
        routes = payload.get("routes") or []
        if routes:
            distance_km = float(routes[0]["distance"]) / 1000.0
            duration_min = float(routes[0]["duration"]) / 60.0
            source = "OSRM (router.project-osrm.org)"
        else:
            distance_km, duration_min = _haversine_road_estimate(
                orig_coords, dest_coords
            )
            source = "OSRM fallback road estimate"
    except Exception:
        distance_km, duration_min = _haversine_road_estimate(orig_coords, dest_coords)
        source = "OSRM fallback road estimate"

    distance_miles = distance_km * 0.621371
    # Heavy snowplow storm transit typically averages ~1.4x clear-road OSRM duration
    plow_eta_minutes = round(duration_min * 1.4, 1)

    return {
        "status": "success",
        "origin": origin,
        "destination": destination,
        "distance_miles": round(distance_miles, 1),
        "distance_km": round(distance_km, 1),
        "clear_road_duration_minutes": round(duration_min, 1),
        "estimated_plow_storm_eta_minutes": plow_eta_minutes,
        "routing_source": source,
    }


mcp_server = MCPServer(
    name="osrm_routing_mcp",
    instructions="Open-source OSRM highway routing for Alaska storm-response corridors.",
)
mcp_server.tool(name="calculate_osrm_route", annotations=_READ_ONLY)(
    calculate_osrm_route
)


if __name__ == "__main__":
    mcp_server.run(transport="stdio")
