TEMPERATURES = {}
BUSES = {}  # Pin number: roms on that bus, in search order


class DS18X20:
    def __init__(self, one_wire):
        self.pin_nr = one_wire.pin.pin_nr

    def scan(self):
        # Simulate scanning for devices on the bus
        return list(BUSES.get(self.pin_nr, []))

    def read_temp(self, rom):
        # Simulate reading temperature from a device
        return TEMPERATURES.get(rom, None)

    def set_temp(self, rom, temp):
        # Simulate setting a temperature for a device
        TEMPERATURES[rom] = temp

    def convert_temp(self):
        # Simulate temperature conversion process
        pass
