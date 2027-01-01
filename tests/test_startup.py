import json
import os
import tempfile
import unittest

import helpers
import ds18x20
from persistent_state import PersistentState
from temp_sensor import TempSensors


class TempSensorTest(unittest.TestCase):
    def setUp(self):
        ds18x20.TEMPERATURES = {'1': 5.0, '2': 65.0, '3': 40.0, '4': 28.0, '5': 25.0}

    def test_missing_sensor_gives_no_values_until_found(self):
        ds18x20.BUSES = {32: ['2'], 33: ['3', '4', '5']}
        sensors = TempSensors(32, 33, expected_count=5)
        ambient = sensors.get_sensor(0, "ambient_temp")
        for _ in range(25):
            sensors.scan()
            self.assertIsNone(ambient.value())
        ds18x20.BUSES[32] = ['1', '2']
        for _ in range(11):
            sensors.scan()
        self.assertTrue(sensors.complete())
        self.assertEqual(ambient.value(), 5.0)

    def test_all_sensors(self):
        ds18x20.BUSES = {32: ['1', '2'], 33: ['3', '4', '5']}
        sensors = TempSensors(32, 33, expected_count=5)
        sensors.scan()
        self.assertEqual(sensors.temperatures, [5.0, 65.0, 40.0, 28.0, 25.0])


class PersistentStateTest(unittest.TestCase):
    def setUp(self):
        self.old_dir = os.getcwd()
        self.dir = tempfile.TemporaryDirectory()
        os.chdir(self.dir.name)

    def tearDown(self):
        os.chdir(self.old_dir)
        self.dir.cleanup()

    def load(self):
        state = PersistentState()
        state.load()
        return state

    def save(self, base_temp):
        state = PersistentState()
        state.state["base_temp"] = base_temp
        state.save()

    def test_round_trip(self):
        self.save(31)
        state = self.load()
        self.assertEqual((state.state["base_temp"], state.source), (31, "file"))

    def test_damaged_file_uses_backup(self):
        for damaged in ("", '{"base_temp": 3', "[]", '{"valve_position": null}'):
            self.save(31)
            self.save(32)
            with open("state.json", "w") as f:
                f.write(damaged)
            state = self.load()
            self.assertEqual((state.state["base_temp"], state.source), (31, "backup"))

    def test_power_cut_between_renames(self):
        self.save(31)
        os.rename("state.json", "state.bak")
        self.assertEqual(self.load().state["base_temp"], 31)

    def test_older_file_keeps_defaults_for_missing_values(self):
        with open("state.json", "w") as f:
            json.dump({"base_temp": 31, "removed_setting": 1}, f)
        state = self.load()
        self.assertEqual(state.state["base_temp"], 31)
        self.assertEqual(state.state["curve_gain"], 1.0)
        self.assertNotIn("removed_setting", state.state)

    def test_nothing_usable(self):
        self.assertEqual(self.load().source, "defaults")


if __name__ == "__main__":
    unittest.main()
