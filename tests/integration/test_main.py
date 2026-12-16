"""App entry point: env fail-fast, lifespan loops, heartbeat, 0 climate calls, summary kv."""

from __future__ import annotations

import asyncio
import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal

import httpx
import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from tests.house import TSTAT, seed_house
from tests.integration.mock_ha import GOOD_TOKEN, MockHA
from thermabot.adapters import db
from thermabot.adapters.notify import Notifier
from thermabot.app.auth import Principal
from thermabot.app.main import ConfigError, Runtime, build, create_app, load_env
from thermabot.app.routes_api import kill
from thermabot.app.routes_ui import SUMMARY_KEY
from thermabot.core.statemachine import Live, Persisted
from thermabot.core.types import KillIn

NOW = datetime(2026, 10, 4, 22, 0, tzinfo=UTC)


def env(tmp: Path, **extra: str) -> dict[str, str]:
    return {
        "HEARTBEAT_WEBHOOK_URL": "http://ha/api/webhook/hb-test",
        "HA_URL": "http://ha",
        "HA_TOKEN": GOOD_TOKEN,
        "DATA_DIR": str(tmp / "data"),
        **extra,
    }


@pytest.mark.brd("NFR-REL-1")
def test_missing_env_fails_fast_and_writes_nothing(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="HA_TOKEN"):
        load_env({"DATA_DIR": str(tmp_path / "data")})
    with pytest.raises(ConfigError, match="non-empty"):
        load_env({"HA_TOKEN": " ", "DATA_DIR": str(tmp_path / "data")})
    assert not (tmp_path / "data").exists()


@pytest.mark.brd("NFR-SAFE-8")
def test_app_starts_kill_off_heartbeat_no_climate_calls(tmp_path: Path) -> None:
    ha = MockHA()
    app = create_app(load_env(env(tmp_path)), ha_transport=httpx.ASGITransport(app=ha.app))
    with TestClient(app) as c:
        deadline = time.monotonic() + 20
        r = c.get("/healthz")
        # The first probe can land before the startup replan finishes. That is
        # "starting", not a stale 503. Wait until the first tick reports DISABLED.
        while r.json().get("state") == "starting" and time.monotonic() < deadline:
            assert r.status_code == 200, r.text
            time.sleep(0.05)
            r = c.get("/healthz")
    assert r.status_code == 200, r.text
    assert r.json()["state"] == "DISABLED"
    beats = [p["body"] for p in ha.webhook_posts]
    assert beats and beats[0]["state"] == "DISABLED"
    assert beats[-1]["state"] == "stopped"  # lifespan shutdown
    assert ha.state_posts == []  # no /api/states publish (token stays non-admin)
    assert {p["auth"] for p in ha.webhook_posts} == {None}  # webhook POST carries no auth
    assert [x for x in ha.calls if x["domain"] == "climate"] == []


@pytest.mark.brd("FR-MODE-2")
@pytest.mark.parametrize(
    ("kill", "mode"),
    [("on", "active"), ("on", "shadow"), ("off", "active"), ("off", "shadow")],
)
def test_restart_preserves_operating_state(
    tmp_path: Path, kill: Literal["on", "off"], mode: Literal["shadow", "active"]
) -> None:
    data = tmp_path / "data"
    seed_house(data)
    conn = db.open_db(data / "thermabot.db", now=NOW)
    saved = Persisted(
        kill_switch=kill,
        run_mode=mode,
        shadow_started_at=NOW - timedelta(days=8) if mode == "shadow" else None,
    )
    db.write_bot_state(conn, saved, by="test", now=NOW)
    conn.close()
    ha = MockHA()
    ha.states["input_boolean.thermabot_enabled"]["state"] = "on"
    ha.states[TSTAT]["state"] = "off"
    ha.states[TSTAT]["attributes"]["current_temperature"] = 50
    ha.states[TSTAT]["last_reported"] = NOW.isoformat()
    alerts: list[dict[str, object]] = []

    def notify(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        if body["kind"] == "alert":
            alerts.append(body)
        return httpx.Response(200)

    app = create_app(
        load_env(env(tmp_path, ALERT_WEBHOOK_URL="http://ha/api/webhook/alerts-test")),
        clock=lambda: NOW,
        ha_transport=httpx.ASGITransport(app=ha.app),
        notify_transport=httpx.MockTransport(notify),
        nws_transport=httpx.MockTransport(lambda _: httpx.Response(503)),
        open_meteo_transport=httpx.MockTransport(lambda _: httpx.Response(503)),
    )
    with TestClient(app):
        rt = app.state.runtime
        deadline = time.monotonic() + 20
        while (
            rt.conn.execute("SELECT COUNT(*) FROM samples").fetchone()[0] == 0
            and time.monotonic() < deadline
        ):
            time.sleep(0.05)
        assert rt.conn.execute("SELECT COUNT(*) FROM samples").fetchone()[0] > 0
        assert db.read_bot_state(rt.conn) == saved
        assert db.read_kv(rt.conn, "restart_shadow_notice") is None
        calls = [call for call in ha.calls if call["domain"] == "climate"]
        assert bool(calls) == (kill == "on" and mode == "active")
    assert alerts == []


@pytest.mark.brd("FR-MODE-2")
@pytest.mark.brd("FR-KILL-1")
@pytest.mark.parametrize(
    "blocker", ["stop_pending", "corrupt_warning", "mirror_off", "thermostat_unavailable", "setup"]
)
async def test_restart_keeps_writes_blocked_until_safe(tmp_path: Path, blocker: str) -> None:
    data = tmp_path / "data"
    data.mkdir()
    if blocker != "setup":
        seed_house(data)
    conn = db.open_db(data / "thermabot.db", now=NOW)
    db.write_bot_state(
        conn,
        Persisted(kill_switch="on", run_mode="active"),
        by="test",
        now=NOW,
    )
    if blocker in ("stop_pending", "corrupt_warning"):
        db.write_kv(conn, "stop_handoff_warning", "Comfort handoff is in progress.", now=NOW)
        if blocker == "corrupt_warning":
            conn.execute("UPDATE bot_kv SET checksum='tampered' WHERE key='stop_handoff_warning'")
    conn.close()
    ha = MockHA()
    ha.states["input_boolean.thermabot_enabled"]["state"] = (
        "off" if blocker == "mirror_off" else "on"
    )
    ha.states[TSTAT]["state"] = "unavailable" if blocker == "thermostat_unavailable" else "off"
    ha.states[TSTAT]["attributes"]["current_temperature"] = 50
    ha.states[TSTAT]["last_reported"] = NOW.isoformat()
    paths: list[str] = []
    inner = httpx.ASGITransport(app=ha.app)

    async def record(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        return await inner.handle_async_request(request)

    rt = build(
        load_env(env(tmp_path)),
        clock=lambda: NOW,
        ha_transport=httpx.MockTransport(record),
    )
    try:
        assert not rt.ctx.eff().plan_writes and not rt.ctx.eff().restore_writes
        await rt.tick(NOW)
        assert not rt.ctx.eff().plan_writes and not rt.ctx.eff().restore_writes
        assert rt.ctx.stop_unpersisted == (blocker in ("stop_pending", "corrupt_warning"))
        state = db.read_bot_state(rt.conn)
        assert state is not None and state.run_mode == "active"
        assert not [call for call in ha.calls if call["domain"] == "climate"]
        if blocker == "setup":
            assert not [path for path in paths if "climate." in path]
    finally:
        await rt.aclose()


@pytest.mark.brd("FR-ALR-2")
async def test_summary_send_writes_summary_latest(tmp_path: Path) -> None:
    hook = httpx.MockTransport(lambda req: httpx.Response(200))
    rt = build(
        load_env(env(tmp_path, ALERT_WEBHOOK_URL="http://hook/x")),
        clock=lambda: NOW,
        ha_transport=httpx.ASGITransport(app=MockHA().app),
        notify_transport=hook,
    )
    assert await rt.send_summary("Last week\n  hello", NOW) == "ok"
    assert db.read_kv(rt.conn, SUMMARY_KEY) == "Last week\n  hello"
    await rt.aclose()


@pytest.mark.brd("FR-ALR-2")
async def test_summary_not_written_when_delivery_fails(tmp_path: Path) -> None:
    rt = build(
        load_env(env(tmp_path)),
        clock=lambda: NOW,
        ha_transport=httpx.ASGITransport(app=MockHA().app),
    )  # no webhook url
    assert (await rt.send_summary("x", NOW)).startswith("failed")
    assert db.read_kv(rt.conn, SUMMARY_KEY) is None
    await rt.aclose()


@pytest.mark.brd("FR-ALR-2")
async def test_summary_job_renders_and_sends(tmp_path: Path) -> None:
    seen: list[dict[str, object]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        import json

        seen.append(json.loads(req.content))
        return httpx.Response(200)

    rt = build(
        load_env(env(tmp_path, ALERT_WEBHOOK_URL="http://hook/x")),
        clock=lambda: NOW,
        ha_transport=httpx.ASGITransport(app=MockHA().app),
        notify_transport=httpx.MockTransport(handler),
    )
    await rt.summary(NOW)
    for t in list(rt.pending):
        await t
    assert seen and seen[0]["kind"] == "weekly_summary"
    assert "Last week" in str(db.read_kv(rt.conn, SUMMARY_KEY))
    await rt.aclose()


def notifying_runtime(
    tmp: Path, mode: str = "active"
) -> tuple[Runtime, MockHA, list[dict[str, object]]]:
    data = tmp / "data"
    seed_house(data)
    conn = db.open_db(data / "thermabot.db", now=NOW)
    db.write_bot_state(
        conn,
        Persisted.model_validate({"kill_switch": "on", "run_mode": mode}),
        by="test",
        now=NOW,
    )
    conn.close()
    ha = MockHA()
    ha.states["input_boolean.thermabot_enabled"]["state"] = "on"
    ha.states[TSTAT]["state"] = "heat_cool"
    alerts: list[dict[str, object]] = []

    def notify(req: httpx.Request) -> httpx.Response:
        alerts.append(json.loads(req.content))
        return httpx.Response(200)

    rt = build(
        load_env(env(tmp, ALERT_WEBHOOK_URL="http://ha/api/webhook/alerts-test")),
        clock=lambda: NOW,
        ha_transport=httpx.ASGITransport(app=ha.app),
        notify_transport=httpx.MockTransport(notify),
    )
    return rt, ha, alerts


@pytest.mark.brd("FR-ALR-1")
@pytest.mark.parametrize("mode", ["active", "shadow"])
async def test_stop_notifies_only_after_active_and_never_repeats(tmp_path: Path, mode: str) -> None:
    rt, ha, alerts = notifying_runtime(tmp_path, mode)
    request = Request({"type": "http", "method": "POST", "path": "/api/kill", "headers": []})
    owner = Principal(user_id=1, username="alex", role="owner")
    for _ in range(2):
        response = await kill(KillIn(enabled=False), request, rt.ctx, owner)
        assert response.state == "DISABLED"
        await asyncio.gather(*list(rt.pending))
    assert len(alerts) == (1 if mode == "active" else 0)
    if alerts:
        assert alerts[0]["severity"] == "warning"
        assert alerts[0]["title"] == "thermabot Active control stopped"
        assert "Check the thermostat" in str(alerts[0]["text"])
        row = rt.conn.execute("SELECT delivery FROM alerts WHERE key='control_stopped'").fetchone()
        assert row["delivery"] == "ok"
    assert not [call for call in ha.calls if call["domain"] == "climate"]
    await rt.aclose()


@pytest.mark.brd("FR-ALR-1")
async def test_mirror_stop_notifies_but_degraded_and_override_do_not(tmp_path: Path) -> None:
    rt, ha, alerts = notifying_runtime(tmp_path)
    for live in (Live(weather_stale=True), Live(tstat_unavailable=True), Live()):
        rt.ctx.live = live
        rt.control_state_changed()
    rt.conn.execute(
        "INSERT INTO overrides (kind, source, payload_json, started_at, expires_at)"
        " VALUES ('ui_pause', 'test', '{}', ?, ?)",
        (NOW.isoformat(), (NOW + timedelta(hours=1)).isoformat()),
    )
    rt.control_state_changed()
    await asyncio.gather(*list(rt.pending))
    assert alerts == []
    ha.states["input_boolean.thermabot_enabled"]["state"] = "off"
    await rt.tick(NOW)
    await rt.tick(NOW + timedelta(minutes=1))
    await asyncio.gather(*list(rt.pending))
    assert len(alerts) == 1 and "DISABLED" in str(alerts[0]["text"])
    assert not [call for call in ha.calls if call["domain"] == "climate"]
    await rt.aclose()


@pytest.mark.brd("FR-ALR-1")
async def test_stop_notification_retries_without_delaying_stop(tmp_path: Path) -> None:
    rt, _, alerts = notifying_runtime(tmp_path)
    entered, release = asyncio.Event(), asyncio.Event()
    attempts = 0

    async def notify(req: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            entered.set()
            await release.wait()
            return httpx.Response(503)
        alerts.append(json.loads(req.content))
        return httpx.Response(200)

    delays: list[float] = []

    async def sleep(delay: float) -> None:
        delays.append(delay)

    await rt.notifier.aclose()
    rt.notifier = Notifier(
        rt.env.ALERT_WEBHOOK_URL, None, transport=httpx.MockTransport(notify), sleep=sleep
    )
    request = Request({"type": "http", "method": "POST", "path": "/api/kill", "headers": []})
    owner = Principal(user_id=1, username="alex", role="owner")
    response = await kill(KillIn(enabled=False), request, rt.ctx, owner)
    assert response.state == "DISABLED"
    await asyncio.wait_for(entered.wait(), 1)
    assert alerts == []
    release.set()
    await asyncio.gather(*list(rt.pending))
    assert delays == [60.0] and len(alerts) == 1
    await rt.aclose()


@pytest.mark.brd("FR-ALR-1")
async def test_pending_stop_notification_survives_restart(tmp_path: Path) -> None:
    rt, _, _ = notifying_runtime(tmp_path)
    db.write_bot_state(rt.conn, Persisted(kill_switch="off", run_mode="active"), by="test", now=NOW)
    rt.control_state_changed()
    for task in list(rt.pending):
        task.cancel()
    await asyncio.gather(*list(rt.pending), return_exceptions=True)
    await rt.aclose()
    alerts: list[dict[str, object]] = []

    def notify(req: httpx.Request) -> httpx.Response:
        alerts.append(json.loads(req.content))
        return httpx.Response(200)

    app = create_app(
        load_env(env(tmp_path, ALERT_WEBHOOK_URL="http://ha/api/webhook/alerts-test")),
        clock=lambda: NOW,
        ha_transport=httpx.ASGITransport(app=MockHA().app),
        notify_transport=httpx.MockTransport(notify),
    )
    with TestClient(app):
        pass
    assert len(alerts) == 1 and alerts[0]["key"] == "control_stopped"


@pytest.mark.brd("FR-ALR-1")
async def test_stop_notification_failure_is_saved_and_logged(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    rt, _, _ = notifying_runtime(tmp_path)
    rt.notifier.url = None
    request = Request({"type": "http", "method": "POST", "path": "/api/kill", "headers": []})
    owner = Principal(user_id=1, username="alex", role="owner")
    response = await kill(KillIn(enabled=False), request, rt.ctx, owner)
    await asyncio.gather(*list(rt.pending))
    assert response.state == "DISABLED"
    row = rt.conn.execute("SELECT delivery FROM alerts WHERE key='control_stopped'").fetchone()
    assert row["delivery"] == "failed:no webhook url"
    assert "control stop notification not delivered" in caplog.text
    await rt.aclose()
