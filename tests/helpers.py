"""Make src/ importable on a computer, with the simulator's fake hardware"""
import os
import sys
import time

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
for folder in ("src", "simulator"):
    sys.path.insert(0, os.path.join(ROOT, folder))

slept = []
time.ticks_ms = lambda: int(time.monotonic() * 1000)
time.ticks_diff = lambda a, b: a - b
time.sleep_ms = slept.append
