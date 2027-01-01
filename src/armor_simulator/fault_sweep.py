"""A sweep of the bus faults over many seeds, by phase, that keeps the seeds that failed.

Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>. GPL-3.0-or-later.

    python -m armor_simulator.fault_sweep --bus pzem --driver ./sim_bench --seeds 20 --retain retained.json --md sweep.md --csv sweep.csv

`node_bench` plays one seed. This plays a range of them for every fault of a bus, groups the faults by the phase of the node's code they spoil (framing, checksum, range,
timing, content) and keeps a file of the seeds that failed: the next run plays those first, so a failure that appeared once is tried again before anything new, and a seed is
dropped from the file only after it passes. The report is a table of Markdown and of CSV (a file that exists is never overwritten). Everything is a function of the seeds, so
two runs with the same driver give the same report. Nothing here talks to a board or to the network.

The exit status is 0 when every case passed, 1 when one differs and 2 when the sweep could not be made.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from . import buses, node_bench

#: The phase of the code that a fault spoils. A fault that is not listed here is in "content".
PHASES = ("framing", "checksum", "range", "timing", "content")
PHASE_OF: dict[str, dict[str, str]] = {
    "ld2450": {"noise": "framing", "truncate": "framing", "bad-tail": "framing", "false-header": "framing", "chunks": "timing", "silence": "timing",
               "out-of-range": "range", "no-resolution": "range", "origin": "range"},
    "pzem": {"corrupt": "checksum", "exception": "content", "silent": "timing", "short": "framing", "long": "framing", "other-address": "content", "implausible": "range",
             "wrong-function": "content", "bad-count": "framing"},
    "pylontech": {"absent": "content", "garbled-row": "framing", "no-header": "framing", "prompt": "framing", "cell-out-of-range": "range", "cells-out-of-order": "content"},
    "alarm-loop": {"bounce": "timing", "noise": "range", "power-up-glitch": "timing", "cut": "range", "short": "range", "slow-open": "timing", "jitter": "timing"},
    "hmi-feed": {"wrong-type": "content", "not-json": "framing", "truncated": "framing", "bad-mode": "content", "no-blocks": "content", "oversize": "range",
                 "silent-code": "content", "many-alarms": "range", "heartbeat-limits": "range"},
}
MAX_SEEDS = 200
MAX_RETAINED_PER_FAULT = 20
Answerer = Callable[[list[buses.Case]], dict[str, str]]


def phase_of(bus: str, fault: str) -> str:
    """The phase of a fault; the fault `none` is the well-formed traffic and belongs to "content"."""
    return PHASE_OF.get(bus, {}).get(fault, "content")


def load_retained(path: Path | None) -> dict[str, dict[str, list[int]]]:
    """The retained seeds, bus -> fault -> seeds. A missing file is empty; one that is not understood is an error (it is never silently thrown away)."""
    if path is None or not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        out: dict[str, dict[str, list[int]]] = {}
        for bus, faults in data.items():
            if bus not in buses.FAULTS or not isinstance(faults, dict):
                raise ValueError(f"bus {bus!r}")
            for fault, seeds in faults.items():
                if fault not in buses.FAULTS[bus] or not isinstance(seeds, list) or not all(isinstance(s, int) and not isinstance(s, bool) and s >= 0 for s in seeds):
                    raise ValueError(f"fault {fault!r} of {bus}")
                out.setdefault(bus, {})[fault] = sorted(set(seeds))
        return out
    except (OSError, ValueError, AttributeError) as error:
        raise buses.BusError(f"{path} is not a file of retained seeds ({error}); it is not replaced, fix or move it") from None


def save_retained(path: Path, retained: dict[str, dict[str, list[int]]]) -> None:
    """Writes the file whole to a name next to it and then replaces the old one, so a cut in the middle leaves the old file."""
    clean = {bus: {fault: seeds[:MAX_RETAINED_PER_FAULT] for fault, seeds in sorted(faults.items()) if seeds} for bus, faults in sorted(retained.items())}
    clean = {bus: faults for bus, faults in clean.items() if faults}
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(clean, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def sweep(bus: str, seeds: list[int], answer: Answerer, retained: dict[str, dict[str, list[int]]] | None = None, faults: tuple[str, ...] | None = None) -> dict:
    """Plays every fault of the bus for the retained seeds first and then the given ones; gives the rows, the new retained seeds and the seeds that were released."""
    if bus not in buses.BUSES:
        raise buses.BusError(f"unknown bus '{bus}' (one of {', '.join(buses.BUSES)})")
    chosen = faults or buses.FAULTS[bus]
    for fault in chosen:
        if fault not in buses.FAULTS[bus]:
            raise buses.BusError(f"{bus} has no fault '{fault}' (one of {', '.join(buses.FAULTS[bus])})")
    if not seeds or len(seeds) > MAX_SEEDS or any(s < 0 for s in seeds):
        raise buses.BusError(f"the seeds are 1 to {MAX_SEEDS} numbers that are not negative")
    held = (retained or {}).get(bus, {})
    order: list[tuple[int, bool]] = []   # (seed, was retained)
    for seed in sorted({s for fault in chosen for s in held.get(fault, [])}):
        order.append((seed, True))
    order.extend((seed, False) for seed in seeds if seed not in {s for s, _ in order})
    rows: list[dict] = []
    failed_now: dict[str, list[int]] = {fault: [] for fault in chosen}
    released: dict[str, list[int]] = {fault: [] for fault in chosen}
    for seed, was_retained in order:
        cases = [case for case in buses.cases_for(bus, seed, chosen)]
        answers = answer(cases)
        for row in node_bench.compare(cases, answers):
            fault = row["fault"]
            retained_seed = seed in held.get(fault, [])
            if was_retained and seed not in seeds and not retained_seed:
                continue   # this seed was only replayed for another fault
            if not row["passed"]:
                failed_now[fault].append(seed)
            elif retained_seed:
                released[fault].append(seed)
            rows.append({"bus": bus, "fault": fault, "phase": phase_of(bus, fault), "seed": seed, "passed": row["passed"], "retained": retained_seed,
                         "expected": row["expected"], "answered": row["answered"]})
    updated = {fault: sorted(set(seeds_)) for fault, seeds_ in failed_now.items() if seeds_}
    # a retained seed that was not played again (the fault was not asked for) stays where it was
    for fault, seeds_ in held.items():
        if fault not in chosen:
            updated[fault] = list(seeds_)
    return {"bus": bus, "rows": rows, "retained": updated, "released": {f: s for f, s in released.items() if s}}


def by_phase(rows: list[dict]) -> dict[str, dict[str, int]]:
    table = {phase: {"cases": 0, "failed": 0} for phase in PHASES}
    for row in rows:
        table[row["phase"]]["cases"] += 1
        table[row["phase"]]["failed"] += 0 if row["passed"] else 1
    return table


def markdown(result: dict) -> str:
    rows = result["rows"]
    lines = [f"# Fault sweep of the bus {result['bus']}", "", "| Phase | Cases | Failed |", "| --- | ---: | ---: |"]
    for phase, count in by_phase(rows).items():
        lines.append(f"| {phase} | {count['cases']} | {count['failed']} |")
    failures = [row for row in rows if not row["passed"]]
    lines += ["", f"Failed cases: {len(failures)} of {len(rows)}.", ""]
    if failures:
        lines += ["| Fault | Phase | Seed | Retained before |", "| --- | --- | ---: | --- |"]
        lines += [f"| {r['fault']} | {r['phase']} | {r['seed']} | {'yes' if r['retained'] else 'no'} |" for r in failures]
        lines.append("")
    if result["released"]:
        lines.append("Released after passing: " + ", ".join(f"{fault}: {', '.join(map(str, seeds))}" for fault, seeds in result["released"].items()) + ".")
        lines.append("")
    return "\n".join(lines)


def csv_text(result: dict) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(("bus", "fault", "phase", "seed", "passed", "retained"))
    for row in result["rows"]:
        writer.writerow((row["bus"], row["fault"], row["phase"], row["seed"], str(row["passed"]).lower(), str(row["retained"]).lower()))
    return out.getvalue()


def _write_new(path: Path, text: str) -> None:
    try:
        with path.open("x", encoding="utf-8", newline="\n") as out:
            out.write(text)
    except FileExistsError:
        raise buses.BusError(f"{path} exists already; it is never overwritten") from None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="armor_simulator.fault_sweep", description=__doc__.split("\n\n")[0])
    parser.add_argument("--bus", choices=buses.BUSES, required=True)
    parser.add_argument("--driver", required=True, help="the program built from the firmware core files (as for node_bench)")
    parser.add_argument("--seeds", type=int, default=10, help=f"how many seeds, 1 to {MAX_SEEDS} (seeds 1..N; default 10)")
    parser.add_argument("--first-seed", type=int, default=1)
    parser.add_argument("--fault", action="append", help="only this fault (repeat for several)")
    parser.add_argument("--retain", type=Path, metavar="FILE", help="the file of the seeds that failed: played first, updated at the end")
    parser.add_argument("--md", type=Path, metavar="FILE", help="write the table by phase as Markdown (never over an existing file)")
    parser.add_argument("--csv", type=Path, metavar="FILE", help="write every case as CSV (never over an existing file)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if not 1 <= args.seeds <= MAX_SEEDS or args.first_seed < 0:
            raise buses.BusError(f"--seeds is 1 to {MAX_SEEDS} and --first-seed is not negative")
        for target in (args.md, args.csv):
            if target is not None and target.exists():
                raise buses.BusError(f"{target} exists already; it is never overwritten")
        driver = node_bench.split_driver(args.driver)
        result = sweep(args.bus, list(range(args.first_seed, args.first_seed + args.seeds)), lambda cases: node_bench.run_driver(driver, cases),
                       load_retained(args.retain), tuple(args.fault) if args.fault else None)
        if args.md:
            _write_new(args.md, markdown(result))
        if args.csv:
            _write_new(args.csv, csv_text(result))
        if args.retain:
            save_retained(args.retain, {**load_retained(args.retain), args.bus: result["retained"]})
    except (buses.BusError, OSError, subprocess.SubprocessError) as error:
        print(f"fault sweep: {error}", file=sys.stderr)
        return 2
    failed = [row for row in result["rows"] if not row["passed"]]
    for phase, count in by_phase(result["rows"]).items():
        print(f"{phase}: {count['cases']} cases, {count['failed']} failed")
    print(f"FAULT_SWEEP={'FAIL' if failed else 'PASS'} bus={args.bus} cases={len(result['rows'])} failed={len(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
