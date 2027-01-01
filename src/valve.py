import time


class Valve:
    """
    Controls a motorized valve actuator using two digital output pins.
    
    The valve position is tracked internally as a value between 0 (fully closed)
    and 150 (fully open), where each unit represents one second of motor travel time.
    Half units are used, for half second pulses.
    
    The valve is controlled by two pins:
    - pin_open: Activates the opening motor (active low)
    - pin_close: Activates the closing motor (active low)
    
    The refresh() method must be called once per second from the main loop
    to update the valve position and control the motor pins.

    Movements of up to MAX_PULSE seconds are timed inside a single refresh() call,
    so their length does not depend on the loop time. Longer movements are
    counted in refresh() calls.
    """

    def __init__(self, pin_open, pin_close):
        """
        Initialize the Valve controller.

        Args:
            pin_open: Digital output pin connected to the valve opening motor (active low)
            pin_close: Digital output pin connected to the valve closing motor (active low)
        """
        self.pin_open = pin_open
        self.pin_close = pin_close
        self.opening = False
        self.closing = False
        self.running = False  # Motor is on between refresh() calls
        self.adjusting = 0
        self.position = 0

    def refresh(self):
        """
        Update valve state. Must be called once per second from the main loop.

        Returns the time spent waiting for a pulse, in milliseconds.
        """
        if not self.running and 0 < self.adjusting <= Valve.MAX_PULSE:
            return self._pulse()

        if self.adjusting > 0:
            self.adjusting = max(0, self.adjusting - 1)
        else:
            self.stop()
        if self.closing:
            self.position = max(0, self.position - 1)
            self.running = True
            self.pin_close.value(0)
        elif self.opening:
            self.position = min(150, self.position + 1)
            self.running = True
            self.pin_open.value(0)
        return 0

    def _pulse(self):
        """
        Run the motor for the wanted time and stop it again before returning.
        """
        duration = self.adjusting
        pulse_ms = int(duration * 1000)
        pin = self.pin_close if self.closing else self.pin_open
        change = -duration if self.closing else duration
        try:
            pin.value(0)
            time.sleep_ms(pulse_ms)
        finally:
            self.stop()
        self.position = min(150, max(0, self.position + change))
        return pulse_ms

    def stop(self):
        """
        Turn off both motor directions and forget any remaining movement.
        """
        self.pin_close.value(1)
        self.pin_open.value(1)
        self.running = False
        self.opening = False
        self.closing = False
        self.adjusting = 0

    def adjust(self, amount):
        """
        Adjust valve position by a relative amount, in seconds of motor travel.
        """
        if amount < 0:
            self.close(duration=-amount)
        elif amount > 0:
            self.open(duration=amount)

    def close(self, duration=1):
        """
        Close the valve by running the closing motor for the specified duration.
        """
        if self.adjusting or self.running:
            return

        # If closing would reach or pass fully closed position
        # add extra time to ensure complete closure
        if self.position <= duration:
            duration = max(self.position + 5, duration)

        self.adjusting = duration
        self.closing = True

    def open(self, duration=1):
        """
        Close the valve by running the closing motor for the specified duration.
        """
        if self.adjusting or self.running or self.position >= 150:
            return
        self.adjusting = duration
        self.opening = True

Valve.MAX_PULSE = 1  # Seconds
