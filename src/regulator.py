
class Regulator:
    def __init__(self, primary_supply_temp, secondary_supply_temp, ambient_temp, valve, pump):
        self.primary_supply_temp = primary_supply_temp
        self.secondary_supply_temp = secondary_supply_temp
        self.ambient_temp = ambient_temp
        self.valve = valve
        self.pump = pump
        self.mode = Regulator.MANUAL

        # Configurable parameters
        # With the valve nearly closed, 1 s of valve travel can change the supply
        # temperature ~4 °C. The threshold must exceed half a step, otherwise
        # every adjustment overshoots and the valve oscillates. Small errors are
        # therefore corrected with half second pulses.
        self.adjustment_threshold = 2.0  # Minimum error output to trigger valve adjustment
        self.large_error = 4.0  # Error output above which a full pulse is used
        self.small_adjustment = 0.5  # Seconds of valve travel for small errors
        self.max_adjustment = 1.0  # Seconds of valve travel for large errors
        self.adjustment_interval = 600  # 10 minutes; supply temp needs ~8-13 min to respond to a valve move
        self.proportional_gain = 1.0

        # Heating curve parameters
        self.gain = 1.0   # Positive gain: higher = steeper heating curve
        self.offset = 30.0   # Base temperature when ambient is 0°C

        # Internal state
        self.regulation_adjustment = 0
        self.last_adjustment_time = self.adjustment_interval


    def desired_secondary_supply_temp(self):
        ambient = self.ambient_temp.value()
        if ambient is None:
            return None
        return -1 * self.gain * ambient + self.offset

    def regulate(self):

        # P-Regulation
        desired = self.desired_secondary_supply_temp()
        supply = self.secondary_supply_temp.value()
        sensors_ok = desired is not None and supply is not None
        if sensors_ok:
            self.regulation_adjustment = self.proportional_gain * (desired - supply)
        else:
            self.regulation_adjustment = 0


        if self.mode == Regulator.MANUAL:
            return

        # Keep pump running while in automatic mode
        self.pump.start()

        # Never move the valve based on missing or failing sensors
        if not sensors_ok:
            return

        self.last_adjustment_time += 1
        if self.last_adjustment_time <= self.adjustment_interval:
            return
        self.last_adjustment_time = 0

        error = abs(self.regulation_adjustment)
        if error > self.adjustment_threshold:
            adjustment = (self.max_adjustment if error > self.large_error
                          else self.small_adjustment)
            if self.regulation_adjustment < 0:
                adjustment = -adjustment
            self.valve.adjust(adjustment)


    def set_mode(self, mode):
        self.mode = mode

    def set_offset(self, value):
        """Set the base temperature. Returns False if it is out of range."""
        if not Regulator.MIN_OFFSET <= value <= Regulator.MAX_OFFSET:
            return False
        self.offset = value
        return True

    def set_gain(self, value):
        """Set the curve gain. Returns False if it is out of range."""
        if not Regulator.MIN_GAIN <= value <= Regulator.MAX_GAIN:
            return False
        self.gain = value
        return True

Regulator.MANUAL = "manual"
Regulator.AUTOMATIC = "automatic"
Regulator.MIN_OFFSET = 15
Regulator.MAX_OFFSET = 60
Regulator.MIN_GAIN = 0
Regulator.MAX_GAIN = 3
