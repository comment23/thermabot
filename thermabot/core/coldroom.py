"""Cold-room protection (comfort). Pure.

The thermostat only feels the air where it hangs, so distant rooms can be far colder than its
reading. While an occupied room is below its minimum in heating weather, the plan step holds
at least `cold_rooms.boost_f` and circulates the fan until the room is back above the minimum
plus `RELEASE_F`. Writes still pass the normal guard chain.
"""

from __future__ import annotations

from collections.abc import Collection
from datetime import datetime

from thermabot.config import Settings
from thermabot.core.fallback import fallback_setpoints
from thermabot.core.schedule import block_at
from thermabot.core.types import HouseState, PlanStep, Snapshot

RELEASE_F = 1.0
BASEMENT_MIN_F = 62.0


def room_min(s: Settings, key: str) -> float:
    cfg = s.rooms[key]
    if cfg.min_f is not None:
        return cfg.min_f
    if "basement" in f"{key} {cfg.floor}".lower():
        return min(BASEMENT_MIN_F, s.cold_rooms.min_f)
    return s.cold_rooms.min_f


def _cold_outdoors(snap: Snapshot, s: Settings) -> bool | None:
    outdoor = snap.thermostat.outdoor_temp
    return None if outdoor is None else outdoor < s.cold_rooms.outdoor_below_f


def cold_rooms(snap: Snapshot, s: Settings, previous: Collection[str] = ()) -> dict[str, float]:
    """Room key -> temperature for every room that currently needs heat. Empty when the house
    is empty or it is not heating weather (unknown outdoor: only while the thermostat heats)."""
    if not s.cold_rooms.enabled:
        return {}
    if snap.presence is not None and snap.presence.house != HouseState.OCCUPIED:
        return {}
    cold = _cold_outdoors(snap, s)
    if cold is False or (cold is None and snap.thermostat.hvac_mode != "heat"):
        return {}
    out: dict[str, float] = {}
    for key, r in snap.rooms.items():
        if key == "thermostat" or key not in s.rooms or r.temp is None or r.stale or r.estimated:
            continue
        if r.temp < room_min(s, key) + (RELEASE_F if key in previous else 0):
            out[key] = r.temp
    return out


def protect(
    step: PlanStep,
    snap: Snapshot,
    s: Settings,
    cold: Collection[str],
    now: datetime,
    *,
    boosted_recently: bool = False,
) -> PlanStep:
    """The plan step adjusted for cold rooms. Just after a boost it also does not switch to
    cooling in heating weather, which would undo the extra heat."""
    if not s.cold_rooms.enabled:
        return step
    mode, heat, cool, fan = step.hvac_mode, step.heat_sp, step.cool_sp, step.fan_mode
    if mode == "cool" and boosted_recently and _cold_outdoors(snap, s) is not False:
        mode, heat, cool = "heat", fallback_setpoints(s, block_at(s.schedule, now))[0], None
    if cold:
        boost = s.cold_rooms.boost_f
        if mode in ("heat_cool", "auto"):
            heat = boost if heat is None else max(heat, boost)
            gap = heat + s.writes.deadband_f
            cool = gap if cool is None else max(cool, gap)
        elif mode in ("heat", "off"):
            mode, heat = "heat", boost if heat is None else max(heat, boost)
        if s.cold_rooms.circulate_fan and "circulate" in snap.thermostat.fan_modes:
            fan = "circulate"
    return step.model_copy(
        update={"hvac_mode": mode, "heat_sp": heat, "cool_sp": cool, "fan_mode": fan}
    )
