# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
"""The bench of the bus faults against a driver and reports that misbehave: a driver that stops, answers noise or never ends, and reports that are damaged or of another kind."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from armor_simulator import buses, node_bench


def write_driver(folder: Path, body: str) -> list[str]:
    script = folder / "driver.py"
    script.write_text(body, encoding="utf-8")
    return [sys.executable, str(script)]


class RunDriverTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cases = buses.cases_for("pzem", 1)

    def test_a_driver_that_stops_with_an_error_is_told_with_its_own_complaint(self):
        with tempfile.TemporaryDirectory() as folder:
            driver = write_driver(Path(folder), "import sys\nsys.stderr.write('x' * 1000 + ' boom')\nsys.exit(3)\n")
            with self.assertRaises(buses.BusError) as caught:
                node_bench.run_driver(driver, self.cases)
        text = str(caught.exception)
        self.assertIn("status 3", text)
        self.assertLessEqual(len(text), 400)

    def test_lines_without_an_identifier_are_dropped_and_the_answer_may_be_empty(self):
        first = self.cases[0].id
        with tempfile.TemporaryDirectory() as folder:
            driver = write_driver(Path(folder), f"print('\\tno identifier')\nprint('')\nprint({first!r} + '\\t')\nprint('loose text without a tab')\n")
            answers = node_bench.run_driver(driver, self.cases)
        self.assertEqual(answers, {first: "", "loose text without a tab": ""})

    def test_a_driver_that_never_answers_runs_out_of_time(self):
        with tempfile.TemporaryDirectory() as folder:
            driver = write_driver(Path(folder), "import time\ntime.sleep(30)\n")
            with self.assertRaises(subprocess.TimeoutExpired):
                node_bench.run_driver(driver, self.cases, timeout=0.5)

    def test_answers_that_are_not_text_are_read_with_a_replacement(self):
        first = self.cases[0].id
        with tempfile.TemporaryDirectory() as folder:
            driver = write_driver(Path(folder), f"import sys\nsys.stdout.buffer.write({first!r}.encode() + b'\\t\\xff\\xfe\\n')\n")
            answers = node_bench.run_driver(driver, self.cases)
        self.assertEqual(answers[first], "\ufffd\ufffd")

    def test_a_driver_that_gives_the_same_id_twice_keeps_the_last_answer(self):
        first = self.cases[0].id
        with tempfile.TemporaryDirectory() as folder:
            driver = write_driver(Path(folder), f"print({first!r} + '\\tone')\nprint({first!r} + '\\ttwo')\n")
            self.assertEqual(node_bench.run_driver(driver, self.cases)[first], "two")


class MergeTests(unittest.TestCase):
    def report(self, folder: Path, name: str, content: str) -> Path:
        path = folder / name
        path.write_text(content, encoding="utf-8")
        return path

    def test_a_report_that_is_damaged_or_of_another_kind_is_refused_with_its_path(self):
        bus = buses.BUSES[0]
        for name, content in (
            ("empty.json", ""), ("text.json", "not json"), ("list.json", "[]"), ("nokey.json", "{}"),
            ("badbus.json", json.dumps({"bus": "nothing", "faults": {}})),
            ("badfaults.json", json.dumps({"bus": bus, "faults": ["a"]})),
            ("nullfaults.json", json.dumps({"bus": bus, "faults": None})),
            ("unhashable.json", json.dumps({"bus": ["x"], "faults": {}})),
        ):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                path = self.report(Path(folder), name, content)
                with self.assertRaises(buses.BusError) as caught:
                    node_bench.merge([path])
                self.assertIn(str(path), str(caught.exception))

    def test_a_missing_file_is_refused(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(buses.BusError):
            node_bench.merge([Path(folder) / "none.json"])

    def test_a_fault_that_failed_anywhere_is_failed_and_one_played_anywhere_is_passed(self):
        bus = buses.BUSES[0]
        with tempfile.TemporaryDirectory() as folder:
            one = self.report(Path(folder), "one.json", json.dumps({"bus": bus, "faults": {"a": "passed", "b": "not-run", "c": "failed", "d": "not-run"}}))
            two = self.report(Path(folder), "two.json", json.dumps({"bus": bus, "faults": {"a": "failed", "b": "passed", "c": "passed", "d": "not-run"}}))
            self.assertEqual(node_bench.merge([one, two]), f"{bus}: a=failed, b=passed, c=failed, d=not-run")
            self.assertEqual(node_bench.merge([two, one]), f"{bus}: a=failed, b=passed, c=failed, d=not-run")

    def test_nothing_to_merge_gives_an_empty_matrix(self):
        self.assertEqual(node_bench.merge([]), "")


class MainTests(unittest.TestCase):
    def run_main(self, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = node_bench.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_a_report_that_exists_is_never_overwritten(self):
        cases = buses.cases_for("pzem", 1)
        table = {case.id: case.expect for case in cases}
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)
            driver = write_driver(tmp, f"import sys, json\ntable = json.loads({json.dumps(table)!r})\nfor line in sys.stdin:\n    f = line.rstrip('\\n').split('\\t')\n    print(f[1] + '\\t' + table[f[1]])\n")
            report = tmp / "report.json"
            report.write_text("keep me", encoding="utf-8")
            code, _, err = self.run_main(["--bus", "pzem", "--driver", " ".join(driver), "--report", str(report)])
            self.assertEqual(code, 2)
            self.assertIn("never overwritten", err)
            self.assertEqual(report.read_text(encoding="utf-8"), "keep me")

    def test_a_driver_that_stops_is_an_error_of_the_run_not_a_failed_case(self):
        with tempfile.TemporaryDirectory() as folder:
            driver = write_driver(Path(folder), "import sys\nsys.exit(5)\n")
            code, out, err = self.run_main(["--bus", "pzem", "--driver", " ".join(driver)])
        self.assertEqual(code, 2)
        self.assertIn("status 5", err)
        self.assertNotIn("NODE_BENCH=", out)

    def test_a_driver_that_answers_nothing_fails_every_case_and_the_json_says_so(self):
        cases = buses.cases_for("pzem", 1)
        with tempfile.TemporaryDirectory() as folder:
            driver = write_driver(Path(folder), "import sys\nsys.stdin.read()\n")
            code, out, _ = self.run_main(["--bus", "pzem", "--driver", " ".join(driver), "--json"])
        self.assertEqual(code, 1)
        rows = json.loads(out[: out.rindex("]") + 1])
        self.assertEqual(len(rows), len(cases))
        self.assertTrue(all(not row["passed"] and row["answered"] is None for row in rows))
        self.assertIn(f"failed={len(cases)}", out)

    def test_the_failure_text_of_a_long_answer_is_cut(self):
        with tempfile.TemporaryDirectory() as folder:
            driver = write_driver(Path(folder), "import sys\nfor line in sys.stdin:\n    print(line.split('\\t')[1] + '\\t' + 'z' * 5000)\n")
            code, out, _ = self.run_main(["--bus", "pzem", "--driver", " ".join(driver)])
        self.assertEqual(code, 1)
        self.assertTrue(all(len(line) < 460 for line in out.splitlines()))

    def test_a_bus_with_no_case_of_its_own_in_a_recording_is_not_run(self):
        other = [case for case in buses.cases_for("ld2450", 1)][:2]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rec.jsonl"
            buses.dump(other, path)
            code, _, err = self.run_main(["--bus", "pzem", "--replay", str(path), "--driver", "x"])
        self.assertEqual(code, 2)
        self.assertIn("no case of pzem", err)

    def test_merge_of_a_damaged_report_exits_with_two(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.json"
            path.write_text("{", encoding="utf-8")
            code, out, err = self.run_main(["--merge", str(path)])
        self.assertEqual((code, out), (2, ""))
        self.assertIn("is not a report of the bench", err)


if __name__ == "__main__":
    unittest.main()
