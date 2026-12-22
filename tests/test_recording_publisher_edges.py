# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
"""Exact limits and wrong values of a recording file and of the delivery to a server."""
import io
import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from armor_simulator import recording
from armor_simulator.publisher import DeliveryError, check_server_url, explain_refusal, kind_of, node_token, post
from armor_simulator.recording import RecordingError, load_recording, open_for_recording, tee

GOOD = '{"topic":"armor/node/n1/health","payload":{"a":1}}'


class Folder(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)

    def write(self, text, name="rec.jsonl", raw=None):
        path = self.dir / name
        path.write_bytes(raw if raw is not None else text.encode("utf-8"))
        return path

    def refused(self, text, fragment):
        with self.assertRaises(RecordingError) as caught:
            load_recording(self.write(text))
        self.assertIn(fragment, str(caught.exception))


class RecordingLimits(Folder):
    def test_a_reason_of_exactly_the_limit_is_kept_and_one_more_character_is_refused(self):
        line = '{"topic":"armor/a/b","payload":{},"reason":"%s"}'
        self.assertEqual(len(load_recording(self.write(line % ("x" * recording.MAX_REASON)))), 1)
        self.refused(line % ("x" * (recording.MAX_REASON + 1)), "reason must be a text")

    def test_the_optional_fields_must_have_their_type(self):
        for bad in ('"reason":null', '"reason":5', '"reason":true', '"reason":["a"]'):
            self.refused('{"topic":"armor/a/b","payload":{},%s}' % bad, "reason must be a text")
        for bad in ('"accepted":1', '"accepted":0', '"accepted":"true"', '"accepted":null'):
            self.refused('{"topic":"armor/a/b","payload":{},%s}' % bad, "accepted must be true or false")
        for bad in ('"at":5', '"at":null', '"at":true', '"at":{}'):
            self.refused('{"topic":"armor/a/b","payload":{},%s}' % bad, "at must be a text")

    def test_a_record_that_is_not_an_object_or_has_other_keys_is_refused_with_its_line_number(self):
        for bad in ("[]", '"text"', "null", "7", "true", '{"topic":"armor/a/b"}', '{"payload":{}}',
                    '{"topic":"armor/a/b","payload":{},"extra":1}'):
            self.refused(GOOD + "\n" + bad, "line 2: must be an object")

    def test_the_topic_and_the_payload_must_be_what_the_simulator_prints(self):
        for bad in ('{"topic":"armor","payload":{}}', '{"topic":"Armor/a","payload":{}}', '{"topic":"","payload":{}}',
                    '{"topic":5,"payload":{}}', '{"topic":null,"payload":{}}', '{"topic":"armor/a","payload":[]}',
                    '{"topic":"armor/a","payload":null}', '{"topic":"armor/a","payload":"x"}'):
            self.refused(bad, "line 1: topic must be an armor/")

    def test_values_that_are_not_json_are_refused(self):
        for value in ("NaN", "Infinity", "-Infinity"):
            self.refused('{"topic":"armor/a/b","payload":{"v":%s}}' % value, "is not allowed in a recording")
            self.refused('{"topic":"armor/a/b","payload":{"v":[1,{"w":%s}]}}' % value, "is not allowed in a recording")

    def test_a_number_too_large_for_a_float_is_refused_as_infinity_is(self):
        for value in ("1e999", "-1e999"):
            with self.assertRaises(RecordingError):
                load_recording(self.write('{"topic":"armor/a/b","payload":{"v":%s}}' % value))

    def test_a_payload_nested_too_deep_is_a_refusal_not_a_crash(self):
        deep = "[" * 100000 + "]" * 100000
        with self.assertRaises(RecordingError):
            load_recording(self.write('{"topic":"armor/a/b","payload":{"v":%s}}' % deep))

    def test_the_size_limit_is_exact(self):
        path = self.write(GOOD + "\n")
        size = path.stat().st_size
        self.assertEqual(len(load_recording(path, max_bytes=size)), 1)
        with self.assertRaises(RecordingError) as caught:
            load_recording(path, max_bytes=size - 1)
        self.assertIn("is over", str(caught.exception))

    def test_the_limit_of_messages_is_exact(self):
        two, three = self.write("\n".join([GOOD] * 2), "two"), self.write("\n".join([GOOD] * 3), "three")
        with mock.patch.object(recording, "MAX_MESSAGES", 2):
            self.assertEqual(len(load_recording(two)), 2)
            with self.assertRaises(RecordingError) as caught:
                load_recording(three)
            self.assertIn("more than 2 messages", str(caught.exception))

    def test_the_messages_that_were_refused_do_not_count_when_only_the_accepted_are_asked_for(self):
        refused = '{"topic":"armor/a/b","payload":{},"accepted":false}'
        path = self.write("\n".join([GOOD, refused, refused, GOOD]))
        with mock.patch.object(recording, "MAX_MESSAGES", 2):
            self.assertEqual(len(load_recording(path, accepted_only=True)), 2)
            with self.assertRaises(RecordingError):
                load_recording(path)
        only_refused = self.write("\n".join([refused, refused]), "refused")
        with self.assertRaises(RecordingError) as caught:
            load_recording(only_refused, accepted_only=True)
        self.assertIn("has no messages", str(caught.exception))
        self.assertEqual(len(load_recording(only_refused)), 2)


class RecordingFiles(Folder):
    def test_the_last_line_needs_no_line_break_and_either_kind_of_break_is_read(self):
        for text in (GOOD, GOOD + "\n", GOOD + "\r\n" + GOOD, "\n\n" + GOOD + "\r\n   \r\n\t\n" + GOOD + "\n\n"):
            self.assertGreaterEqual(len(load_recording(self.write(text))), 1)
        self.assertEqual(len(load_recording(self.write("\n\n" + GOOD + "\r\n   \r\n\t\n" + GOOD + "\n\n"))), 2)

    def test_a_file_with_no_message_is_refused(self):
        for text in ("", "\n", "  \n\t\r\n"):
            self.refused(text, "has no messages")

    def test_the_line_number_counts_the_blank_lines(self):
        self.refused(GOOD + "\n\n\nnot json", "line 4: not JSON")

    def test_bytes_that_are_not_text_a_missing_file_and_a_folder_are_refusals(self):
        with self.assertRaises(RecordingError) as caught:
            load_recording(self.write("", raw=b"\xff\xfe\x00bad"))
        self.assertIn("is not UTF-8 text", str(caught.exception))
        with self.assertRaises(RecordingError) as caught:
            load_recording(self.dir / "missing.jsonl")
        self.assertIn("cannot read", str(caught.exception))
        with self.assertRaises(RecordingError) as caught:
            load_recording(self.dir)
        self.assertIn("cannot read", str(caught.exception))

    def test_a_mark_at_the_start_of_the_file_is_a_refusal_naming_the_line(self):
        self.refused("\ufeff" + GOOD, "line 1: not JSON")

    def test_a_recording_is_never_written_over_another_one(self):
        path = self.write("keep me")
        with self.assertRaises(RecordingError) as caught:
            open_for_recording(path)
        self.assertIn("already exists", str(caught.exception))
        self.assertEqual(path.read_text(), "keep me")
        with self.assertRaises(RecordingError) as caught:
            open_for_recording(self.dir / "no-such-folder" / "x.jsonl")
        self.assertIn("cannot write", str(caught.exception))

    def test_what_is_written_is_one_sorted_compact_line_per_message_with_a_final_break(self):
        out = io.StringIO()
        passed = list(tee(iter([("armor/a/b", {"z": 1, "a": [1, 2]}), ("armor/c/d", {})]), out))
        self.assertEqual(passed, [("armor/a/b", {"z": 1, "a": [1, 2]}), ("armor/c/d", {})])
        self.assertEqual(out.getvalue(), '{"payload":{"a":[1,2],"z":1},"topic":"armor/a/b"}\n{"payload":{},"topic":"armor/c/d"}\n')
        self.assertEqual(list(tee(iter([]), io.StringIO())), [])

    def test_what_is_written_is_read_back_the_same(self):
        path = self.dir / "round.jsonl"
        messages = [("armor/a/b", {"n": 1.5, "t": "ñ", "l": [None, True]}), ("armor/c/d", {})]
        with open_for_recording(path) as handle:
            list(tee(iter(messages), handle))
        self.assertEqual(load_recording(path), messages)


class Answers(BaseHTTPRequestHandler):
    status = 202
    posts = 0
    seen: list = []

    def do_POST(self):  # noqa: N802
        self.rfile.read(int(self.headers["Content-Length"]))
        type(self).posts += 1
        type(self).seen.append((self.path, self.headers["Authorization"]))
        self.send_response(type(self).status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args):
        pass


class Delivery(unittest.TestCase):
    def serve(self, status):
        handler = type("Handler", (Answers,), {"status": status, "posts": 0, "seen": []})
        server = HTTPServer(("127.0.0.1", 0), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(lambda: (server.shutdown(), server.server_close(), thread.join(5)))
        return handler, f"http://127.0.0.1:{server.server_port}"

    def test_only_202_is_a_delivery_and_any_other_success_code_is_not_retried(self):
        for status in (200, 201, 204):
            handler, url = self.serve(status)
            with self.assertRaises(DeliveryError) as caught:
                post(url, "tok", "health", {"node_id": "n"}, pause_s=0)
            self.assertIn(f"server returned {status}", str(caught.exception))
            self.assertEqual(handler.posts, 1)

    def test_a_refusal_below_500_is_sent_once_and_names_its_code(self):
        for status in (400, 401, 404, 429, 499):
            handler, url = self.serve(status)
            with self.assertRaises(DeliveryError) as caught:
                post(url, "tok", "health", {"node_id": "n"}, pause_s=0)
            self.assertIn(f"HTTP {status}", str(caught.exception))
            self.assertEqual(handler.posts, 1)

    def test_a_server_error_is_sent_exactly_as_many_times_as_the_attempts(self):
        for attempts in (1, 2, 4):
            handler, url = self.serve(503)
            with mock.patch("armor_simulator.publisher.time.sleep") as sleep:
                with self.assertRaises(DeliveryError) as caught:
                    post(url, "tok", "health", {"node_id": "n"}, attempts=attempts, pause_s=0.25)
            self.assertEqual(handler.posts, attempts)
            self.assertIn(f"HTTP 503 after {attempts} attempts", str(caught.exception))
            self.assertEqual(sleep.call_count, attempts - 1)

    def test_no_attempt_at_all_is_said_so(self):
        handler, url = self.serve(202)
        for attempts in (0, -1):
            with self.assertRaises(DeliveryError) as caught:
                post(url, "tok", "health", {"node_id": "n"}, attempts=attempts)
            self.assertIn("no attempt was made after", str(caught.exception))
        self.assertEqual(handler.posts, 0)

    def test_an_unknown_kind_is_refused_before_anything_is_sent(self):
        handler, url = self.serve(202)
        for kind in ("", "info", "Telemetry", None):
            with self.assertRaises(ValueError):
                post(url, "tok", kind, {})
        self.assertEqual(handler.posts, 0)

    def test_the_route_and_the_token_of_the_message(self):
        handler, url = self.serve(202)
        self.assertEqual(post(url + "/", "tok", "alarm", {"node_id": "n1"}), 202)
        self.assertEqual(post(url, "tok", "alarm", {"node_id": "n1"}, per_node=True), 202)
        self.assertEqual(post(url, "tok", "alarm", {}, per_node=True), 202)
        self.assertEqual(handler.seen[0], ("/api/v1/alarm/state", "Bearer tok"))
        self.assertEqual(handler.seen[1][1], "Bearer " + node_token("tok", "n1"))
        self.assertEqual(handler.seen[2][1], "Bearer " + node_token("tok", ""))
        self.assertNotEqual(node_token("tok", "n1"), node_token("tok", "n2"))
        self.assertNotEqual(node_token("tok", "n1"), node_token("tok2", "n1"))

    def test_a_closed_port_is_unreachable_after_all_the_attempts(self):
        server = HTTPServer(("127.0.0.1", 0), Answers)
        url = f"http://127.0.0.1:{server.server_port}"
        server.server_close()
        with self.assertRaises(DeliveryError) as caught:
            post(url, "tok", "health", {"node_id": "n"}, attempts=2, pause_s=0, timeout=2)
        self.assertIn("after 2 attempts", str(caught.exception))


class Addresses(unittest.TestCase):
    def test_only_a_plain_origin_is_accepted(self):
        for good, expected in (("http://127.0.0.1:8080", "http://127.0.0.1:8080"), ("https://host.example/", "https://host.example"),
                               ("HTTP://Host:1", "http://Host:1"), ("http://[::1]:8080", "http://[::1]:8080")):
            self.assertEqual(check_server_url(good), expected)
        for bad in ("", "http://", "http:///x", "host:8080", "127.0.0.1:8080", "ftp://h", "file:///etc", "ws://h", "http://u@h", "http://:p@h",
                    "http://u:p@h", "http://h/a", "http://h//", "http://h?q", "http://h/#f", "http://h/;p", "http://h@evil/"):
            with self.assertRaises(ValueError, msg=bad):
                check_server_url(bad)

    def test_the_topics_that_are_not_posted_and_the_codes_that_have_no_explanation(self):
        self.assertIsNone(kind_of("armor/node/n/info"))
        self.assertEqual(kind_of("armor/node/n/telemetry"), "telemetry")
        self.assertEqual(kind_of("armor/electrical/x"), "electrical")
        for code in (0, 399, 400, 402, 500):
            self.assertIsInstance(explain_refusal(code), str)
        self.assertEqual(explain_refusal(401), explain_refusal(403))
        self.assertEqual(explain_refusal(400), explain_refusal(422))
        self.assertIn("larger", explain_refusal(413))


if __name__ == "__main__":
    unittest.main()
