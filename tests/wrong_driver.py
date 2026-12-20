# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
"""A stand-in driver for the tests of the sweep: it answers every case with the wrong text."""
import sys

for line in sys.stdin:
    parts = line.rstrip("\n").split("\t")
    if len(parts) > 1:
        print(parts[1] + "\twrong")
