import json
import os
import time

from pump import Pump
from regulator import Regulator

STATE_FILE = "state.json"
BACKUP_FILE = "state.bak"
TEMP_FILE = "state.tmp"


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


_VALIDATORS = {
    'valve_position': lambda v: _is_number(v) and 0 <= v <= 150,
    'pump_status': lambda v: v in (Pump.ON, Pump.OFF, Pump.UNKNOWN),
    'regulator_mode': lambda v: v in (Regulator.MANUAL, Regulator.AUTOMATIC),
    'curve_gain': _is_number,
    'base_temp': _is_number,
    'proportional_gain': _is_number,
}


class PersistentState:
    def __init__(self):
        self.state = {
            'valve_position': 0,
            'pump_status': Pump.ON,
            'regulator_mode': Regulator.MANUAL,
            'curve_gain': 1.0,
            'base_temp': 30.0,
            'proportional_gain': 1.0
        }
        # Where the state came from: "file", "backup" or "defaults"
        self.source = "defaults"
        self.save_time = time.ticks_ms()
        self.has_changes = False
        self.save_requested = False

    def request_save(self):
        """Save on the next update() instead of waiting for the interval"""
        self.save_requested = True

    def update(self, system):

        new_state = {
            'valve_position': system.valve.position,
            # Save the wanted state; the actual status is unknown whenever
            # the Shelly plug is unreachable
            'pump_status': (system.pump.wanted_state
                            if system.pump.wanted_state != Pump.UNKNOWN
                            else system.pump.status),
            'regulator_mode': system.regulator.mode,
            'curve_gain': system.regulator.gain,
            'base_temp': system.regulator.offset,
            'proportional_gain': system.regulator.proportional_gain
        }

        self.has_changes = self.has_changes or (new_state != self.state)
        self.state = new_state

        # save at most once every 10 minutes, unless asked to save now
        interval_passed = time.ticks_diff(time.ticks_ms(), self.save_time) > 600000
        if self.has_changes and (self.save_requested or interval_passed):
            self.save()
        self.save_requested = False

    def save(self):
        try:
            # Never write to the live file, so that a power cut leaves at least
            # one complete file
            with open(TEMP_FILE, "w", encoding="utf-8") as f:
                json.dump(self.state, f)
            try:
                os.rename(STATE_FILE, BACKUP_FILE)
            except OSError:
                pass  # No state file yet
            os.rename(TEMP_FILE, STATE_FILE)
            self.save_time = time.ticks_ms()
            self.has_changes = False
        except OSError as e:
            print(f"Failed to save state: {e}")

    def load(self):
        for filename, source in ((STATE_FILE, "file"), (BACKUP_FILE, "backup"),
                                 (TEMP_FILE, "backup")):
            loaded = self._read(filename)
            if loaded is not None:
                # Values missing from a file by an older version keep their defaults
                self.state.update(loaded)
                self.source = source
                return
        print("No usable saved state, using defaults")

    def _read(self, filename):
        """Return the known values in the file, or None if it is unusable"""
        try:
            with open(filename, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError) as e:
            print(f"Failed to load {filename}: {e}")
            return None
        if not isinstance(data, dict):
            print(f"Failed to load {filename}: not an object")
            return None
        loaded = {}
        for key, is_valid in _VALIDATORS.items():
            if key in data:
                if not is_valid(data[key]):
                    print(f"Failed to load {filename}: bad {key}")
                    return None
                loaded[key] = data[key]
        return loaded
