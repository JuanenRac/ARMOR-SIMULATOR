# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from armor_simulator import buses, fault_sweep


def perfect(cases):
    return {case.id: case.expect for case in cases}


def breaking(fault):
    """An answerer that is wrong for one fault."""
    def answer(cases):
        out = perfect(cases)
        for case in cases:
            if case.fault == fault:
                out[case.id] = "wrong"
        return out
    return answer


class PhaseTests(unittest.TestCase):
    def test_every_fault_of_every_bus_has_a_known_phase_and_the_table_names_no_unknown_fault(self):
        for bus, faults in buses.FAULTS.items():
            for fault in faults:
                self.assertIn(fault_sweep.phase_of(bus, fault), fault_sweep.PHASES)
            self.assertLessEqual(set(fault_sweep.PHASE_OF[bus]), set(faults), bus)

    def test_the_well_formed_traffic_is_content(self):
        self.assertEqual(fault_sweep.phase_of("pzem", "none"), "content")


class SweepTests(unittest.TestCase):
    def test_a_perfect_driver_passes_every_fault_of_every_seed(self):
        for bus in buses.BUSES:
            result = fault_sweep.sweep(bus, [1, 2, 3], perfect)
            self.assertEqual(len(result["rows"]), 3 * len(buses.FAULTS[bus]), bus)
            self.assertTrue(all(row["passed"] for row in result["rows"]))
            self.assertEqual(result["retained"], {})

    def test_a_wrong_answer_is_failed_and_its_seeds_are_retained(self):
        result = fault_sweep.sweep("pzem", [1, 2], breaking("corrupt"))
        self.assertEqual(result["retained"], {"corrupt": [1, 2]})
        failed = [row for row in result["rows"] if not row["passed"]]
        self.assertEqual({row["fault"] for row in failed}, {"corrupt"})
        self.assertEqual({row["phase"] for row in failed}, {"checksum"})
        table = fault_sweep.by_phase(result["rows"])
        self.assertEqual(table["checksum"]["failed"], 2)
        self.assertEqual(sum(count["failed"] for count in table.values()), 2)

    def test_retained_seeds_are_played_first_and_released_once_they_pass(self):
        result = fault_sweep.sweep("pzem", [5], perfect, {"pzem": {"corrupt": [3]}}, ("corrupt", "silent"))
        self.assertEqual(result["released"], {"corrupt": [3]})
        self.assertEqual(result["retained"], {})
        self.assertEqual((result["rows"][0]["seed"], result["rows"][0]["fault"]), (3, "corrupt"))
        self.assertEqual({(row["seed"], row["fault"]) for row in result["rows"] if row["seed"] == 3}, {(3, "corrupt")})   # only the retained fault is replayed
        self.assertEqual({row["seed"] for row in result["rows"]}, {3, 5})

    def test_a_retained_seed_that_is_also_asked_for_is_played_once_with_every_fault(self):
        result = fault_sweep.sweep("pzem", [3], perfect, {"pzem": {"corrupt": [3]}}, ("corrupt", "silent"))
        self.assertEqual(sorted((row["seed"], row["fault"]) for row in result["rows"]), [(3, "corrupt"), (3, "silent")])

    def test_a_fault_that_was_not_asked_for_keeps_its_retained_seeds(self):
        result = fault_sweep.sweep("pzem", [1], perfect, {"pzem": {"short": [9]}}, ("corrupt",))
        self.assertEqual(result["retained"], {"short": [9]})

    def test_a_still_failing_retained_seed_stays_retained(self):
        result = fault_sweep.sweep("pzem", [1], breaking("corrupt"), {"pzem": {"corrupt": [7]}}, ("corrupt",))
        self.assertEqual(result["retained"], {"corrupt": [1, 7]})

    def test_the_arguments_are_checked(self):
        for call in (lambda: fault_sweep.sweep("nope", [1], perfect), lambda: fault_sweep.sweep("pzem", [], perfect),
                     lambda: fault_sweep.sweep("pzem", [-1], perfect), lambda: fault_sweep.sweep("pzem", list(range(201)), perfect),
                     lambda: fault_sweep.sweep("pzem", [1], perfect, None, ("nope",))):
            with self.assertRaises(buses.BusError):
                call()

    def test_two_sweeps_are_identical(self):
        self.assertEqual(fault_sweep.sweep("ld2450", [1, 2], perfect), fault_sweep.sweep("ld2450", [1, 2], perfect))


class FilesTests(unittest.TestCase):
    def test_the_retained_file_round_trips_and_is_replaced_whole(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "r.json"
            self.assertEqual(fault_sweep.load_retained(path), {})
            self.assertEqual(fault_sweep.load_retained(None), {})
            fault_sweep.save_retained(path, {"pzem": {"corrupt": [2, 1], "short": []}, "ld2450": {}})
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"pzem": {"corrupt": [2, 1]}})
            self.assertEqual(fault_sweep.load_retained(path), {"pzem": {"corrupt": [1, 2]}})
            self.assertFalse(Path(str(path) + ".tmp").exists())

    def test_a_retained_file_that_is_not_understood_is_an_error_and_is_kept(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "r.json"
            for text in ("not json", '{"nobus": {}}', '{"pzem": {"nofault": [1]}}', '{"pzem": {"corrupt": ["a"]}}', '{"pzem": {"corrupt": [true]}}',
                         '{"pzem": {"corrupt": [-1]}}', "[]"):
                path.write_text(text, encoding="utf-8")
                with self.assertRaises(buses.BusError, msg=text):
                    fault_sweep.load_retained(path)
                self.assertEqual(path.read_text(encoding="utf-8"), text)

    def test_the_retained_list_of_a_fault_has_a_ceiling(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "r.json"
            fault_sweep.save_retained(path, {"pzem": {"corrupt": list(range(50))}})
            self.assertEqual(len(fault_sweep.load_retained(path)["pzem"]["corrupt"]), fault_sweep.MAX_RETAINED_PER_FAULT)

    def test_the_reports_say_the_phase_and_the_failures(self):
        result = fault_sweep.sweep("pzem", [1], breaking("corrupt"), {"pzem": {"silent": [1]}}, ("corrupt", "silent"))
        text = fault_sweep.markdown(result)
        self.assertIn("| checksum | 1 | 1 |", text)
        self.assertIn("| corrupt | checksum | 1 | no |", text)
        self.assertIn("Released after passing: silent: 1.", text)
        lines = fault_sweep.csv_text(result).splitlines()
        self.assertEqual(lines[0], "bus,fault,phase,seed,passed,retained")
        self.assertIn("pzem,corrupt,checksum,1,false,false", lines)
        self.assertEqual(len(lines), 1 + len(result["rows"]))
        self.assertIn("Failed cases: 0 of", fault_sweep.markdown(fault_sweep.sweep("pzem", [1], perfect)))


WRONG_DRIVER = Path(__file__).resolve().parent / "wrong_driver.py"


class CommandLineTests(unittest.TestCase):
    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = fault_sweep.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_a_driver_that_always_answers_wrong_fails_and_keeps_the_seeds(self):
        with tempfile.TemporaryDirectory() as folder:
            retain, md, csv_file = (Path(folder) / name for name in ("r.json", "s.md", "s.csv"))
            driver = f"{Path(sys.executable).as_posix()} {WRONG_DRIVER.as_posix()}"
            code, out, _ = self.run_main("--bus", "pylontech", "--driver", driver, "--seeds", "2", "--retain", str(retain), "--md", str(md), "--csv", str(csv_file),
                                         "--fault", "absent")
            self.assertEqual(code, 1, out)
            self.assertIn("FAULT_SWEEP=FAIL bus=pylontech cases=2 failed=2", out)
            self.assertEqual(fault_sweep.load_retained(retain), {"pylontech": {"absent": [1, 2]}})
            self.assertTrue(md.exists() and csv_file.exists())
            code, _, err = self.run_main("--bus", "pylontech", "--driver", "x", "--md", str(md))
            self.assertEqual(code, 2)
            self.assertIn("never overwritten", err)

    def test_bad_arguments_and_a_missing_driver_stop_with_status_2(self):
        self.assertEqual(self.run_main("--bus", "pzem", "--driver", "x", "--seeds", "0")[0], 2)
        self.assertEqual(self.run_main("--bus", "pzem", "--driver", "/no/such/driver-armor")[0], 2)


if __name__ == "__main__":
    unittest.main()
