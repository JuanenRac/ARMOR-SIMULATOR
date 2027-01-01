# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
"""The link of the simulated panel to a broker when the broker, the library or the messages misbehave, and the wait for the report of the panels. A stand-in for the MQTT library is put in
its place: nothing here opens a socket."""
from __future__ import annotations

import _paths  # noqa: F401
import json
import sys
import types
import unittest
from typing import Any
from unittest import mock

from armor_simulator.panel_sim import PanelLink, PanelLinkError, SimulatedPanel, _pending_wait


class Reason:
    def __init__(self, failure: bool, text: str = "") -> None:
        self.is_failure, self.text = failure, text

    def __str__(self) -> str:
        return self.text or ("refused" if self.is_failure else "success")


class FakeClient:
    """What the panel link uses of the MQTT client, with the answer of the broker chosen by the test."""

    reason: Reason = Reason(False)
    connect_error: Exception | None = None
    instances: list["FakeClient"] = []

    def __init__(self, *_args: Any, **kwargs: Any) -> None:
        self.client_id = kwargs.get("client_id")
        self.on_connect: Any = None
        self.on_message: Any = None
        self.published: list[tuple[str, str]] = []
        self.subscribed: list[str] = []
        self.credentials: tuple[str, str | None] | None = None
        self.looping = False
        self.disconnected = False
        FakeClient.instances.append(self)

    def username_pw_set(self, user: str, password: str | None) -> None:
        self.credentials = (user, password)

    def connect(self, host: str, port: int, keepalive: int = 0) -> None:
        if FakeClient.connect_error is not None:
            raise FakeClient.connect_error
        self.address = (host, port)

    def loop_start(self) -> None:
        self.looping = True
        self.on_connect(self, None, None, FakeClient.reason, None)

    def loop_stop(self) -> None:
        self.looping = False

    def disconnect(self) -> None:
        self.disconnected = True

    def subscribe(self, topic: str, qos: int = 0) -> None:
        self.subscribed.append(topic)

    def publish(self, topic: str, payload: str, qos: int = 0) -> None:
        self.published.append((topic, payload))


def with_fake_library():
    module = types.ModuleType("paho.mqtt.client")
    module.Client = FakeClient  # type: ignore[attr-defined]
    module.CallbackAPIVersion = types.SimpleNamespace(VERSION2=2)  # type: ignore[attr-defined]
    package = types.ModuleType("paho")
    sub = types.ModuleType("paho.mqtt")
    sub.client = module  # type: ignore[attr-defined]
    package.mqtt = sub  # type: ignore[attr-defined]
    return mock.patch.dict(sys.modules, {"paho": package, "paho.mqtt": sub, "paho.mqtt.client": module})


class LinkFaults(unittest.TestCase):
    def setUp(self) -> None:
        FakeClient.reason = Reason(False)
        FakeClient.connect_error = None
        FakeClient.instances.clear()
        patcher = with_fake_library()
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_without_the_mqtt_library_the_link_says_what_to_install(self) -> None:
        with mock.patch.dict(sys.modules, {"paho.mqtt.client": None}), self.assertRaisesRegex(PanelLinkError, "needs paho-mqtt"):
            PanelLink(SimulatedPanel(), "mqtt://broker").start()

    def test_an_address_that_is_not_a_broker_is_refused_before_connecting(self) -> None:
        for url in ("http://broker", "broker", "", "mqtt://", "ftp://broker:21", "mqtt:///path"):
            with self.subTest(url=url), self.assertRaisesRegex(PanelLinkError, "mqtt://host"):
                PanelLink(SimulatedPanel(), url).start()
        self.assertEqual(FakeClient.instances, [])

    def test_a_broker_that_cannot_be_reached_is_said_with_the_reason(self) -> None:
        FakeClient.connect_error = ConnectionRefusedError("connection refused")
        with self.assertRaisesRegex(PanelLinkError, "could not be reached: connection refused"):
            PanelLink(SimulatedPanel(), "mqtt://broker").start()

    def test_a_broker_that_refuses_the_login_says_so_and_the_loop_is_stopped(self) -> None:
        FakeClient.reason = Reason(True, "Not authorized")
        with self.assertRaisesRegex(PanelLinkError, r"did not accept the panel \(Not authorized\)"):
            PanelLink(SimulatedPanel(), "mqtt://broker", username="u", password="p").start(timeout_s=0.05)
        client = FakeClient.instances[0]
        self.assertFalse(client.looping)
        self.assertEqual(client.credentials, ("u", "p"))

    def test_a_good_connection_subscribes_to_the_commands_publishes_the_state_and_closes_cleanly(self) -> None:
        link = PanelLink(SimulatedPanel(node_id="panel-7"), "tcp://broker:1999", every_s=0.01)
        link.start(timeout_s=1)
        client = FakeClient.instances[0]
        self.assertEqual((client.address, client.subscribed, client.client_id), (("broker", 1999), ["armor/alarm/panel-7/command"], "sim-panel-7"))
        self.assertIsNone(client.credentials)
        deadline = __import__("time").time() + 5
        while not client.published and __import__("time").time() < deadline:
            __import__("time").sleep(0.01)
        link.stop()
        self.assertTrue(client.published and client.published[0][0] == "armor/alarm/panel-7/state")
        self.assertTrue(client.disconnected and not client.looping)

    def test_a_message_that_is_not_text_is_ignored_and_a_command_gets_its_answer(self) -> None:
        panel = SimulatedPanel(node_id="panel-8")
        link = PanelLink(panel, "mqtt://broker", every_s=60)
        link.start(timeout_s=1)
        self.addCleanup(link.stop)
        client = FakeClient.instances[0]
        before = len(client.published)
        client.on_message(client, None, types.SimpleNamespace(payload=b"\xff\xfe\x00"))
        self.assertEqual(len(client.published), before, "bytes that are not UTF-8 get no answer")
        with mock.patch.object(panel, "handle_raw", return_value={"ok": True}):
            client.on_message(client, None, types.SimpleNamespace(payload=b'{"action": "arm"}'))
        self.assertIn(("armor/alarm/panel-8/result", json.dumps({"ok": True})), client.published)
        with mock.patch.object(panel, "handle_raw", return_value=None):
            count = len(client.published)
            client.on_message(client, None, types.SimpleNamespace(payload=b"not json"))
        self.assertEqual(len(client.published), count, "a message that needs no answer gets none")

    def test_stopping_a_link_that_never_started_is_harmless(self) -> None:
        PanelLink(SimulatedPanel(), "mqtt://broker").stop()


class PendingWait(unittest.TestCase):
    class Session:
        def __init__(self, answers: list[Any]) -> None:
            self.answers, self.calls = answers, 0

        def call(self, method: str, path: str, body: Any = None) -> Any:
            answer = self.answers[min(self.calls, len(self.answers) - 1)]
            self.calls += 1
            return answer

    def test_it_waits_while_the_report_is_pending_and_returns_the_state_when_it_is_not(self) -> None:
        session = self.Session([{"panel_sync": {"status": "pending"}}, {"panel_sync": {"status": "pending"}}, {"panel_sync": {"status": "confirmed"}}])
        slept: list[float] = []
        state = _pending_wait(session, 9.0, lambda: 0.0, slept.append)
        self.assertEqual(state["panel_sync"]["status"], "confirmed")
        self.assertEqual(slept, [0.25, 0.25])

    def test_it_gives_up_when_the_time_is_over_and_returns_what_it_has(self) -> None:
        times = iter([0.0, 1.0, 2.0, 100.0])
        state = _pending_wait(self.Session([{"panel_sync": {"status": "pending"}}]), 5.0, lambda: next(times), lambda _s: None)
        self.assertEqual(state["panel_sync"]["status"], "pending")

    def test_a_state_without_a_report_or_an_empty_answer_ends_the_wait_at_once(self) -> None:
        for answer in ({}, None, {"panel_sync": None}, {"panel_sync": "pending"}, {"panel_sync": {}}, {"panel_sync": {"status": "failed"}}):
            with self.subTest(answer=answer):
                slept: list[float] = []
                state = _pending_wait(self.Session([answer]), 9.0, lambda: 0.0, slept.append)
                self.assertEqual(slept, [])
                self.assertIsInstance(state, dict)


if __name__ == "__main__":
    unittest.main()
