"""Cold-room protection: hold heat for distant rooms the thermostat cannot feel."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from tests.house import house_dict, house_settings
from thermabot.config import Settings
from thermabot.core.coldroom import cold_rooms, protect
from thermabot.core.fallback import fallback_plan
from thermabot.core.types import (
    HouseState,
    PlanStep,
    Presence,
    RoomReading,
    Snapshot,
    ThermostatState,
)

NOW = datetime(2026, 12, 28, 18, 0, tzinfo=UTC)
S = house_settings()


def snap(
    outdoor: float | None = 30,
    house: HouseState = HouseState.OCCUPIED,
    mode: str = "heat",
    **rooms: float,
) -> Snapshot:
    return Snapshot(
        t=NOW,
        thermostat=ThermostatState(
            hvac_mode=mode,
            current_temp=72,
            outdoor_temp=outdoor,
            fan_modes=["auto", "on", "circulate"],
        ),
        rooms={k: RoomReading(key=k, temp=v) for k, v in rooms.items()},
        presence=Presence(house=house, since=NOW),
    )


def basement_settings(**room: Any) -> Settings:
    data = house_dict()
    data["rooms"]["basement"] = {"temp": "sensor.basement_temperature", **room}
    return Settings.model_validate(data)


@pytest.mark.brd("FR-CMF-3")
def test_room_below_minimum_is_held_until_it_recovers_past_the_minimum() -> None:
    assert cold_rooms(snap(study=64.9, den=66), S) == {"study": 64.9}
    assert cold_rooms(snap(study=65.5), S) == {}
    assert cold_rooms(snap(study=65.5), S, previous=["study"]) == {"study": 65.5}
    assert cold_rooms(snap(study=66), S, previous=["study"]) == {}


@pytest.mark.brd("FR-CMF-3")
def test_basements_default_lower_and_a_room_minimum_wins() -> None:
    assert cold_rooms(snap(basement=63), basement_settings()) == {}
    assert cold_rooms(snap(basement=61), basement_settings()) == {"basement": 61}
    assert cold_rooms(snap(basement=63), basement_settings(min_f=64)) == {"basement": 63}


@pytest.mark.brd("FR-CMF-3")
def test_no_boost_in_an_empty_house_or_mild_weather() -> None:
    assert cold_rooms(snap(study=60, house=HouseState.EMPTY), S) == {}
    assert cold_rooms(snap(study=60, outdoor=75), S) == {}
    assert cold_rooms(snap(study=60, outdoor=None, mode="cool"), S) == {}
    assert cold_rooms(snap(study=60, outdoor=None), S) == {"study": 60}


@pytest.mark.brd("FR-CMF-3")
def test_boost_raises_heat_and_circulates_without_lowering_a_higher_target() -> None:
    s = snap(study=62)
    cold = cold_rooms(s, S)
    step = protect(PlanStep(t=NOW, hvac_mode="heat", heat_sp=68), s, S, cold, NOW)
    assert (step.hvac_mode, step.heat_sp, step.fan_mode) == ("heat", 74, "circulate")
    dual = PlanStep(t=NOW, hvac_mode="heat_cool", heat_sp=68, cool_sp=76)
    step = protect(dual, s, S, cold, NOW)
    assert (step.heat_sp, step.cool_sp) == (74, 77)
    high = PlanStep(t=NOW, hvac_mode="heat", heat_sp=75)
    assert protect(high, s, S, cold, NOW).heat_sp == 75


@pytest.mark.brd("FR-CMF-3")
def test_recent_boost_is_not_undone_by_cooling_in_cold_weather() -> None:
    cool = PlanStep(t=NOW, hvac_mode="cool", cool_sp=71)
    step = protect(cool, snap(), S, {}, NOW, boosted_recently=True)
    assert step.hvac_mode == "heat" and step.cool_sp is None
    assert protect(cool, snap(), S, {}, NOW).hvac_mode == "cool"
    assert protect(cool, snap(outdoor=80), S, {}, NOW, boosted_recently=True).hvac_mode == "cool"


@pytest.mark.brd("FR-PLN-7")
def test_fallback_does_not_keep_holding_the_boost_setpoint() -> None:
    plan = fallback_plan(S, NOW, "test", current=("heat_cool", 74, 77))
    assert plan.steps[0].heat_sp != 74
