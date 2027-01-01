import unittest
from unittest import mock

import helpers
from machine import Pin
from regulator import Regulator
from valve import Valve


def on(pin):
    return pin.internal_value == 0  # Active low


class ValveTest(unittest.TestCase):
    def setUp(self):
        helpers.slept.clear()
        self.pin_open = Pin(19, Pin.OUT, value=1)
        self.pin_close = Pin(18, Pin.OUT, value=1)
        self.valve = Valve(self.pin_open, self.pin_close)
        self.valve.position = 12

    def test_pulse_starts_and_stops_in_one_refresh(self):
        for amount, pin, position in ((0.5, self.pin_open, 12.5),
                                      (-0.5, self.pin_close, 12),
                                      (1, self.pin_open, 13),
                                      (-1, self.pin_close, 12)):
            during = []
            with mock.patch("time.sleep_ms", lambda ms: during.append(
                    (ms, on(self.pin_open), on(self.pin_close)))):
                self.valve.adjust(amount)
                self.assertEqual(self.valve.refresh(), abs(amount) * 1000)
            self.assertEqual(during, [(abs(amount) * 1000, pin is self.pin_open,
                                       pin is self.pin_close)])
            self.assertFalse(on(self.pin_open) or on(self.pin_close))
            self.assertEqual(self.valve.position, position)
            self.assertEqual(self.valve.refresh(), 0)

    def test_motor_stops_if_the_wait_fails(self):
        self.valve.open()
        with mock.patch("time.sleep_ms", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.valve.refresh()
        self.assertFalse(on(self.pin_open))

    def test_full_close_is_counted_in_loops(self):
        self.valve.position = 0.5
        self.valve.adjust(-0.5)
        loops_on = 0
        for _ in range(10):
            self.valve.refresh()
            self.assertFalse(on(self.pin_open))
            loops_on += on(self.pin_close)
            self.valve.open()  # Ignored while closing
            if not on(self.pin_close):
                break
        self.assertEqual(loops_on, 6)
        self.assertEqual(helpers.slept, [])
        self.assertEqual(self.valve.position, 0)


class RegulatorTest(unittest.TestCase):
    def test_pulse_length_depends_on_error(self):
        for supply, expected in ((30, None), (28, None), (27.9, 0.5), (26, 0.5),
                                 (25.9, 1.0), (32, None), (32.1, -0.5),
                                 (34.1, -1.0), (None, None)):
            valve = mock.Mock()
            ambient, secondary = mock.Mock(), mock.Mock()
            ambient.value.return_value = 0
            secondary.value.return_value = supply
            regulator = Regulator(None, secondary, ambient, valve, mock.Mock())
            regulator.mode = Regulator.AUTOMATIC
            regulator.regulate()
            if expected is None:
                valve.adjust.assert_not_called()
            else:
                valve.adjust.assert_called_once_with(expected)


if __name__ == "__main__":
    unittest.main()
