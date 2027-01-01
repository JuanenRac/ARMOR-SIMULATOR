# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
"""The driver of a real server when the server answers wrongly: bodies that are not JSON, a wrong clock, alarms that are damaged, a closed port and a refused definition of the modes.

The server is a stand-in on the loopback whose answers the test chooses, so every case is the same on every machine.
"""

from __future__ import annotations

import _paths  # noqa: F401
import socket
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from armor_simulator.alarm_scenarios import parse_scenario
from armor_simulator.publisher import DeliveryError
from armor_simulator.server_driver import DriverError, Refusal, Session, _observed, _seconds, drive

T0 = 1_000_000.0


class Answers:
    """One scripted answer: a status, the raw body and, when given, the value of the Date header (None leaves the header out)."""

    def __init__(self, status: int = 200, body: bytes = b"{}", date: str | None = None) -> None:
        self.status, self.body, self.date = status, body, date


class ScriptedServer:
    def __init__(self, routes: dict[tuple[str, str], Answers]) -> None:
        self.routes = routes
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args: Any) -> None:
                pass

            def _serve(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                if length:
                    self.rfile.read(length)
                answer = owner.routes.get((self.command, self.path), Answers(404))
                self.send_response_only(answer.status)
                if answer.date is not None:
                    self.send_header("Date", answer.date)
                self.send_header("Content-Length", str(len(answer.body)))
                self.end_headers()
                self.wfile.write(answer.body)

            do_GET = do_POST = do_PUT = _serve  # noqa: N815 - the names the server class looks for

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.origin = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


def served(routes: dict[tuple[str, str], Answers]) -> ScriptedServer:
    server = ScriptedServer(routes)
    return server


class CallTests(unittest.TestCase):
    def setUp(self) -> None:
        self.servers: list[ScriptedServer] = []

    def tearDown(self) -> None:
        for server in self.servers:
            server.close()

    def session(self, routes: dict[tuple[str, str], Answers], **options: Any) -> Session:
        server = served(routes)
        self.servers.append(server)
        return Session(server.origin, timeout=3.0, **options)

    def test_a_refusal_whose_body_is_not_json_has_no_code_and_no_text(self):
        session = self.session({("GET", "/x"): Answers(500, b"<html>boom</html>")})
        with self.assertRaises(Refusal) as caught:
            session.call("GET", "/x")
        self.assertEqual((caught.exception.status, caught.exception.code, caught.exception.text), (500, "", ""))

    def test_a_refusal_whose_body_is_empty_or_not_an_object_has_no_code(self):
        for body in (b"", b"[1, 2]", b'"text"', b"null"):
            with self.subTest(body=body):
                session = self.session({("GET", "/x"): Answers(403, body)})
                with self.assertRaises(Refusal) as caught:
                    session.call("GET", "/x")
                self.assertEqual((caught.exception.status, caught.exception.code, caught.exception.text), (403, "", ""))

    def test_a_refusal_with_a_code_that_is_not_text_is_read_as_text(self):
        session = self.session({("GET", "/x"): Answers(429, b'{"code": 7, "error": null}')})
        with self.assertRaises(Refusal) as caught:
            session.call("GET", "/x")
        self.assertEqual((caught.exception.code, caught.exception.text), ("7", "None"))

    def test_an_answer_that_is_not_json_is_told_with_its_route(self):
        session = self.session({("GET", "/api/v1/alarms"): Answers(200, b"not json at all")})
        with self.assertRaises(DriverError) as caught:
            session.call("GET", "/api/v1/alarms")
        self.assertIn("/api/v1/alarms", str(caught.exception))
        self.assertIn("not JSON", str(caught.exception))

    def test_an_empty_answer_is_an_empty_object(self):
        session = self.session({("POST", "/x"): Answers(200, b"")})
        self.assertEqual(session.call("POST", "/x", {"a": 1}), {})

    def test_a_closed_port_is_told_as_a_server_that_cannot_be_reached(self):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        with self.assertRaises(DriverError) as caught:
            Session(f"http://127.0.0.1:{port}", timeout=2.0).call("GET", "/x")
        self.assertIn("could not be reached", str(caught.exception))

    def test_a_valid_date_header_sets_the_offset_of_the_clock(self):
        session = self.session({("GET", "/x"): Answers(200, b"{}", "Thu, 01 Jan 2099 00:00:00 GMT")})
        session.call("GET", "/x")
        self.assertGreater(session.server_offset_ms, 1_000_000)

    def test_a_date_header_that_is_not_a_date_leaves_the_offset_alone(self):
        for date in ("yesterday", "Thu, 99 Foo 2099 99:99:99 GMT", "\u00e9"):
            with self.subTest(date=date):
                session = self.session({("GET", "/x"): Answers(200, b"{}", date.encode("latin-1").decode("latin-1"))})
                session.call("GET", "/x")
                self.assertEqual(session.server_offset_ms, 0)

    def test_without_a_date_header_or_when_the_clock_is_not_followed_the_offset_stays_zero(self):
        session = self.session({("GET", "/x"): Answers(200, b"{}", None)})
        session.call("GET", "/x")
        self.assertEqual(session.server_offset_ms, 0)
        session = self.session({("GET", "/x"): Answers(200, b"{}", "Thu, 01 Jan 2099 00:00:00 GMT")}, track_clock=False)
        session.call("GET", "/x")
        self.assertEqual(session.server_offset_ms, 0)


class LoginTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server: ScriptedServer | None = None

    def tearDown(self) -> None:
        if self.server:
            self.server.close()

    def login(self, answer: Answers) -> None:
        self.server = served({("POST", "/api/v1/studio/session"): answer})
        Session(self.server.origin, timeout=3.0, track_clock=False).login("tester", "secret-pw")

    def test_a_second_factor_to_set_up_is_told_and_the_password_is_not(self):
        with self.assertRaises(DriverError) as caught:
            self.login(Answers(403, b'{"code": "totp_setup_required", "error": "set it up"}'))
        self.assertIn("second factor is required", str(caught.exception))
        self.assertNotIn("secret-pw", str(caught.exception))

    def test_a_refusal_without_a_code_is_told_without_the_second_factor_hint(self):
        with self.assertRaises(DriverError) as caught:
            self.login(Answers(401, b"nope"))
        self.assertIn("HTTP 401", str(caught.exception))
        self.assertNotIn("second factor", str(caught.exception))

    def test_an_account_that_asks_for_a_code_is_refused(self):
        with self.assertRaises(DriverError) as caught:
            self.login(Answers(200, b'{"totp_required": true}'))
        self.assertIn("second factor", str(caught.exception))

    def test_an_answer_that_is_not_an_object_is_taken_as_a_signed_in_session(self):
        self.login(Answers(200, b"[true]"))


class ObservedTests(unittest.TestCase):
    T0_MS = T0 * 1000

    def stamp(self, second: float) -> str:
        from datetime import datetime, timezone

        return datetime.fromtimestamp(T0 + second, tz=timezone.utc).isoformat().replace("+00:00", "Z")

    def test_entries_that_are_damaged_are_left_out_and_the_rest_is_kept(self):
        alarms: dict[str, Any] = {
            "active": [
                "text", 7, None, ["x"],
                {"id": "no-time", "code": "intrusion"},
                {"id": "number-time", "code": "intrusion", "raised_at": 12345},
                {"id": "bad-time", "code": "intrusion", "raised_at": "not a time"},
                {"id": "ok", "code": "intrusion", "raised_at": self.stamp(5), "source": "node:n1", "severity": ""},
            ],
            "recent": [],
        }
        self.assertEqual(_observed(alarms, self.T0_MS), [{"t_s": 5.0, "code": "intrusion"}])

    def test_the_source_is_read_only_when_it_is_a_node_with_an_id(self):
        alarms: dict[str, Any] = {"active": [
            {"id": "a", "code": "c1", "raised_at": self.stamp(1), "source": {"type": "node", "id": "n1"}, "severity": "high"},
            {"id": "b", "code": "c2", "raised_at": self.stamp(2), "source": {"type": "node", "id": ""}},
            {"id": "c", "code": "c3", "raised_at": self.stamp(3), "source": {"type": "camera", "id": "cam"}},
            {"id": "d", "code": "c4", "raised_at": self.stamp(4), "source": {"type": "node"}},
        ], "recent": []}
        self.assertEqual(_observed(alarms, self.T0_MS), [
            {"t_s": 1.0, "code": "c1", "node": "n1", "severity": "high"}, {"t_s": 2.0, "code": "c2"}, {"t_s": 3.0, "code": "c3"}, {"t_s": 4.0, "code": "c4"}])

    def test_an_alarm_in_both_lists_counts_once_and_one_before_the_run_is_left_out(self):
        item = {"id": "same", "code": "intrusion", "raised_at": self.stamp(3)}
        old = {"id": "old", "code": "intrusion", "raised_at": self.stamp(-30)}
        edge = {"id": "edge", "code": "intrusion", "raised_at": self.stamp(-1)}
        self.assertEqual([entry["t_s"] for entry in _observed({"active": [item, old], "recent": [item, edge]}, self.T0_MS)], [-1.0, 3.0])

    def test_alarms_without_an_id_are_all_kept_and_an_empty_answer_gives_nothing(self):
        alarms: dict[str, Any] = {"active": [{"code": "a", "raised_at": self.stamp(2)}, {"code": "b", "raised_at": self.stamp(1)}]}
        self.assertEqual([entry["code"] for entry in _observed(alarms, self.T0_MS)], ["b", "a"])
        self.assertEqual(_observed({}, self.T0_MS), [])

    def test_the_time_may_carry_an_offset_instead_of_a_z(self):
        alarms: dict[str, Any] = {"active": [{"id": "z", "code": "c", "raised_at": "1970-01-12T13:46:42+00:00"}]}
        self.assertEqual(_observed(alarms, 1_000_000_000.0)[0]["t_s"], 2.0)


class SecondsTests(unittest.TestCase):
    def test_an_empty_stream_gives_no_second(self):
        self.assertEqual(list(_seconds(iter([]))), [])

    def test_messages_are_grouped_by_second_and_a_missing_stamp_is_second_zero(self):
        stream = iter([("a/b", {"timestamp_ms": 1999}), ("a/c", {}), ("a/d", {"timestamp_ms": 2000})])
        self.assertEqual([(second, [topic for topic, _ in batch]) for second, batch in _seconds(stream)], [(1, ["a/b"]), (0, ["a/c"]), (2, ["a/d"])])


def scenario_with_modes() -> Any:
    return parse_scenario({
        "schema": "armor-alarm-scenario/1", "name": "t", "duration_s": 10, "nodes": ["n1"], "seed": 1,
        "zones": [{"id": "a", "node": "n1", "sensor_id": 2, "armed_in": ["home", "away"]}],
        "events": [{"type": "mode", "at_s": 1, "mode": "home"}],
        "expect": {"alarms": [], "forbidden": []},
    })


class DriveFailureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server: ScriptedServer | None = None
        self.now = T0

    def tearDown(self) -> None:
        if self.server:
            self.server.close()

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds

    def run_drive(self, routes: dict[tuple[str, str], Answers], send: Any, **options: Any) -> Any:
        self.server = served({("GET", "/api/v1/status"): Answers(200, b'{"mode": "disarmed"}'), **routes})
        session = Session(self.server.origin, timeout=3.0, track_clock=False)
        return drive(scenario_with_modes(), session, ingest_url=self.server.origin, ingest_token="tok", clock=self.clock, sleep=self.sleep, send=send, settle_s=0, **options)

    MODES_ON = Answers(200, b'{"enabled": true, "revision": 1, "modes": {"away": {}, "home": {"defends": ["node:n1"]}, "night": {}}}')

    def test_a_refused_definition_of_the_modes_is_told_and_nothing_is_sent(self):
        sent: list[Any] = []
        routes = {("GET", "/api/v1/alarm/modes"): self.MODES_ON, ("PUT", "/api/v1/alarm/modes"): Answers(403, b'{"code": "forbidden", "error": "admin only"}')}
        with self.assertRaises(DriverError) as caught:
            self.run_drive(routes, lambda *a, **k: sent.append(a) or 202, apply_modes=True)
        self.assertIn("HTTP 403 forbidden", str(caught.exception))
        self.assertEqual(sent, [])

    def test_a_definition_of_the_modes_that_is_not_an_object_is_taken_as_empty(self):
        routes = {("GET", "/api/v1/alarm/modes"): Answers(200, b"null")}
        with self.assertRaises(DriverError) as caught:
            self.run_drive(routes, lambda *a, **k: 202)
        self.assertIn("arming modes are off", str(caught.exception))

    def test_modes_that_are_damaged_in_the_server_are_a_difference_not_a_crash(self):
        routes = {("GET", "/api/v1/alarm/modes"): Answers(200, b'{"enabled": true, "modes": {"home": {"defends": []}}}')}
        with self.assertRaises(DriverError) as caught:
            self.run_drive(routes, lambda *a, **k: 202)
        self.assertIn("add --apply-modes", str(caught.exception))

    def test_a_delivery_that_fails_stops_the_run_with_its_own_text(self):
        def failing(*args: Any, **kwargs: Any) -> int:
            raise DeliveryError("the ingest said no")

        routes = {("GET", "/api/v1/alarm/modes"): self.MODES_ON, ("POST", "/api/v1/mode"): Answers(200, b"{}")}
        with self.assertRaises(DriverError) as caught:
            self.run_drive(routes, failing)
        self.assertEqual(str(caught.exception), "the ingest said no")

    def test_a_refusal_of_a_mode_with_another_code_has_no_pin_hint(self):
        routes = {("GET", "/api/v1/alarm/modes"): self.MODES_ON, ("POST", "/api/v1/mode"): Answers(409, b'{"code": "busy"}')}
        with self.assertRaises(DriverError) as caught:
            self.run_drive(routes, lambda *a, **k: 202)
        self.assertIn("HTTP 409 busy", str(caught.exception))
        self.assertNotIn("PIN", str(caught.exception))

    def test_an_answer_of_the_alarms_that_is_not_json_stops_the_run(self):
        routes = {
            ("GET", "/api/v1/alarm/modes"): self.MODES_ON, ("POST", "/api/v1/mode"): Answers(200, b"{}"),
            ("GET", "/api/v1/alarms"): Answers(200, b"<html>"),
        }
        with self.assertRaises(DriverError) as caught:
            self.run_drive(routes, lambda *a, **k: 202)
        self.assertIn("not JSON", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
