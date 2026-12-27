import unittest
from unittest import mock

import helpers
from http_view import parse_value
from persistent_state import PersistentState
from regulator import Regulator


class ParseValueTest(unittest.TestCase):
    def test_parse(self):
        line = "GET /set_base_temp?value=%s HTTP/1.1\r\nHost: x\r\n\r\n"
        self.assertEqual(parse_value(line % "31"), 31.0)
        self.assertEqual(parse_value(line % "31.5"), 31.5)
        for bad in ("", "abc", "31,5", "31&x=1"):
            self.assertIsNone(parse_value(line % bad))


class LimitsTest(unittest.TestCase):
    def test_limits(self):
        regulator = Regulator(None, None, None, None, None)
        self.assertTrue(regulator.set_offset(31.0))
        self.assertTrue(regulator.set_gain(0.6))
        for bad in (14.9, 60.1, float("nan"), float("inf")):
            self.assertFalse(regulator.set_offset(bad))
        for bad in (-0.1, 3.1, float("nan")):
            self.assertFalse(regulator.set_gain(bad))
        self.assertEqual((regulator.offset, regulator.gain), (31.0, 0.6))


class RequestSaveTest(unittest.TestCase):
    def test_saves_on_next_update_only_if_changed(self):
        state = PersistentState()
        system = mock.MagicMock()
        system.regulator.offset = 31
        with mock.patch.object(state, "save") as save:
            state.update(system)
            save.assert_not_called()
            state.request_save()
            state.update(system)
            save.assert_called_once()
            state.has_changes = False
            state.request_save()
            state.update(system)
            save.assert_called_once()


if __name__ == "__main__":
    unittest.main()
