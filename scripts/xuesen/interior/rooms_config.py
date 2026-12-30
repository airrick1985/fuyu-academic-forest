"""What rooms.py cannot read off the drawings. Plan metres."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORK = ROOT / 'ignore/xuesen-interior'
OUT = ROOT / 'assets/models/rooms.js'
# Groups of walls in shell.json by floor, 0 for all others, and the homes that a floor has when not all of them.
CAPS = {0: ['main', 'upper', 'a8', 'front8'], 1: ['a8', 'ground'], 2: ['main', 'a8', 'front8', 'void2'], 'lived': {1: ['A8']}}
# `kitchen`: x0, x1, y0, y1. Its open side is taken at the wall stubs beside it. A3 and A6 have none: there the
# kitchen stands along a wall of the living room. `at`: names moved off what they would hide.
HOMES = {
    'A1': {'kitchen': (1.0, 3.72, 4.3, 6.8)},
    'A2': {'kitchen': (7.2, 9.9, 4.3, 6.8)},
    'A3': {},
    'A5': {'kitchen': (6.62, 9.1, -6.7, -4.2)},
    'A6': {},
    'A7': {'kitchen': (-7.95, -5.4, -8.9, -6.2)},
    'A8': {'kitchen': (-7.95, -5.4, -2.75, -.1), 'levels': [1]},
}
