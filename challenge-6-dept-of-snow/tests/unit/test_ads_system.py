"""Deterministic unit tests for ADS MCP tools, OSRM routing, and multi-agent config."""

from __future__ import annotations

from app.agent import MODEL, app, root_agent
from app.mcp_server.ads_backend_server import (
    dispatch_snowplow,
    get_ads_road_closures,
    get_plow_fleet_status,
)
from app.mcp_server.osrm_server import _resolve_coordinates, calculate_osrm_route


def test_agent_wiring_and_model_compliance() -> None:
    assert app.name == "app"
    assert root_agent.name == "challenge_6_dept_of_snow"
    assert MODEL == "gemini-3.7-flash"
    assert root_agent.model.model == "gemini-3.7-flash"

    sub_names = [a.name for a in root_agent.sub_agents]
    assert sub_names == [
        "field_dispatch_agent",
        "road_status_agent",
        "public_comms_agent",
    ]
    for sub in root_agent.sub_agents:
        assert sub.model.model == "gemini-3.7-flash"


def test_ads_backend_fleet_and_closures() -> None:
    fleet = get_plow_fleet_status("anchorage")
    assert fleet["status"] == "success"
    ids = {p["plow_id"] for p in fleet["plows"]}
    assert {"PLOW-101", "PLOW-108"}.issubset(ids)

    closures = get_ads_road_closures("seward")
    assert closures["status"] == "success"
    assert closures["corridors"][0]["status"] == "CLOSED"


def test_ads_dispatch_enforces_mountain_pass_safety() -> None:
    rejected = dispatch_snowplow("PLOW-108", "Turnagain Pass (Seward Hwy)", "Tier 1")
    assert rejected["status"] == "rejected_safety_policy"
    assert rejected["policy"] == "ADS-SOP-101"

    approved = dispatch_snowplow("PLOW-104", "Turnagain Pass (Seward Hwy)", "Tier 1")
    assert approved["status"] == "dispatched"
    assert approved["dispatch_ticket"] == "DSP-104-2026"


def test_osrm_waypoint_resolution_and_route() -> None:
    assert _resolve_coordinates("Anchorage, AK") == (61.2181, -149.9003)
    assert _resolve_coordinates("Girdwood, AK") == (60.9431, -149.1664)

    route = calculate_osrm_route("Anchorage, AK", "Girdwood, AK")
    assert route["status"] == "success"
    assert 25.0 <= route["distance_miles"] <= 55.0
    assert route["clear_road_duration_minutes"] > 20.0
