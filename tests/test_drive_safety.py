# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
"""A run must leave the server as it found it, must not reach another machine by accident, and must not claim what did not happen."""
import _paths  # noqa: F401
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_server_driver import Clock, FakeServer, short

from armor_simulator import node_bench, nodes, publisher, pylon_can
from armor_simulator.alarm_scenarios import parse_scenario
from armor_simulator.cli import main
from armor_simulator.energy import energy_messages, load_config
from armor_simulator.mqtt_out import MqttOutError, MqttSink
from armor_simulator.recording import load_recording
from armor_simulator.server_driver import DriverError, Session, drive


class Driven(unittest.TestCase):
    def setUp(self):
        self.server, self.clock = FakeServer(), Clock()
        self.addCleanup(self.server.close)

    def drive(self, scenario, send=lambda *a, **k: 202, **options):
        session = Session(self.server.origin, track_clock=False)
        return drive(scenario, session, ingest_url=self.server.origin, ingest_token="tok", clock=self.clock, sleep=self.clock.sleep, send=send, settle_s=0, **options)

    def modes(self):
        return [call[2]["mode"] for call in self.server.calls if call[:2] == ("POST", "/api/v1/mode")]

    def test_an_armed_server_is_left_alone(self):
        self.server.start_mode = "armed"
        with self.assertRaisesRegex(DriverError, "not disarmed"):
            self.drive(parse_scenario(short()), apply_modes=True)
        self.assertEqual((self.modes(), [call for call in self.server.calls if call[0] == "PUT"]), ([], []))

    def test_a_run_that_breaks_off_leaves_it_disarmed(self):
        sent = []

        def send(*args, **kwargs):
            sent.append(args)
            if len(sent) > 10:
                raise publisher.DeliveryError("gone")
            return 202

        with self.assertRaisesRegex(DriverError, "gone"):
            self.drive(parse_scenario(short()), send=send, apply_modes=True)
        self.assertEqual(self.modes()[-1], "disarmed")

    def test_a_mode_chosen_while_every_node_is_silent_is_sent(self):
        scenario = parse_scenario(short({"events": [{"type": "mode", "at_s": 1, "mode": "home"}, {"type": "mode", "at_s": 15, "mode": "disarmed"},
                                                    {"type": "node_comm_loss", "node": "n1", "at_s": 10, "duration_s": 20}, {"type": "node_comm_loss", "node": "n2", "at_s": 10, "duration_s": 20}],
                                         "expect": {"alarms": [], "forbidden": []}}))
        self.drive(scenario, apply_modes=True)
        self.assertEqual(self.modes()[:2], ["home", "disarmed"])


class Network(unittest.TestCase):
    def refused(self, argv):
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            main(argv)
        return errors.getvalue()

    def test_another_machine_needs_the_option_that_says_so(self):
        for argv in (["--server-url", "http://192.168.0.180:18080", "--ingest-token", "t"], ["--mqtt-url", "mqtt://192.168.0.180:18883"]):
            self.assertIn("--allow-network", self.refused(argv))

    def test_a_redirect_is_not_followed(self):
        self.assertIsNone(publisher.NoRedirects().redirect_request(None, None, 302, "Found", {}, "http://elsewhere"))

    def test_a_message_the_broker_never_confirmed_is_not_published(self):
        client = mock.MagicMock()
        client.publish.return_value.is_published.return_value = False
        client.publish.return_value.rc = 0
        sink = MqttSink("mqtt://127.0.0.1", client_factory=lambda _id: client)
        sink._client = client
        with self.assertRaisesRegex(MqttOutError, "did not confirm"):
            sink.publish("armor/node/a/info", {})
        self.assertEqual(sink.published, 0)


class Models(unittest.TestCase):
    def test_a_simulated_node_says_the_contracts_it_speaks(self):
        self.assertEqual(nodes.info("a", 1)["contract"], nodes.CONTRACT_VERSION)
        self.assertEqual(nodes.info("a", 1, contract="0.1.0")["contract"], "0.1.0")
        self.assertNotIn("contract", nodes.info("a", 1, contract=""))

    def test_the_battery_stack_has_as_many_modules_as_configured(self):
        for count in (1, 4):
            config = load_config(None)
            config["battery"]["modules"] = count
            battery = next(payload for topic, payload in energy_messages("n", config, 1, 1, 60) if payload.get("kind") == "battery")
            self.assertEqual([module["n"] for module in battery["stack"]], list(range(1, count + 1)))

    def test_a_decimal_number_of_modules_is_refused_when_read(self):
        with self.assertRaisesRegex(ValueError, "whole number"):
            pylon_can.bank_from({"modules": 2.0})

    def test_a_driver_in_a_folder_with_spaces_is_one_program(self):
        with tempfile.TemporaryDirectory(prefix="a folder ") as folder:
            program = Path(folder) / "driver.exe"
            program.write_bytes(b"")
            self.assertEqual(node_bench.split_driver(str(program)), [str(program)])
        self.assertEqual(node_bench.split_driver("python x.py"), ["python", "x.py"])

    def test_a_recording_with_unicode_separators_inside_a_text_is_read(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "run.jsonl"
            path.write_text('{"topic": "armor/node/a/info", "payload": {"name": "x\u2028y\u2029z\u0085"}}\n', encoding="utf-8")
            self.assertEqual(len(load_recording(path)), 1)


if __name__ == "__main__":
    unittest.main()
