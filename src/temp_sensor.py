from machine import Pin
import ds18x20
import onewire

# DS18B20 reports 85.0 when read before a conversion has completed
POWER_ON_VALUE = 85.0
MIN_VALID = -55.0
MAX_VALID = 125.0
# Keep the last good value through this many consecutive failed reads
MAX_FAILED_READS = 10
# Look for missing sensors this often, in calls to scan()
RESCAN_INTERVAL = 10


class TempSensor():
    def __init__(self, temp_sensor_array, index, name):
        self._temp_sensor_array = temp_sensor_array
        self._index = index
        self._name = name

    def value(self):
        """Temperature in °C, or None if the sensor is missing or failing"""
        temperatures = self._temp_sensor_array.temperatures
        if self._index >= len(temperatures):
            return None
        return temperatures[self._index]

    def name(self):
        return self._name

class TempSensors():
    """
    Sensors are identified by their order on the buses, so that order is only
    trusted when exactly expected_count sensors are found. Until then every
    temperature is None, and the buses are searched again at intervals.
    """

    def __init__(self, *ports, expected_count):
        self._expected_count = expected_count
        self._ds_array = []

        for port in ports:
            one_wire = onewire.OneWire(Pin(port))
            self._ds_array.append(ds18x20.DS18X20(one_wire))
        self._find_sensors()

    def _find_sensors(self):
        self._roms_array = [ds.scan() for ds in self._ds_array]
        self.found = sum(len(roms) for roms in self._roms_array)
        self.temperatures = [None] * self.found
        self._failed_reads = [0] * self.found
        self._scans_until_search = RESCAN_INTERVAL
        if not self.complete():
            print(f"Found {self.found} of {self._expected_count} temperature sensors")
        self._convert()

    def complete(self):
        return self.found == self._expected_count

    def get_sensor(self, index, name):
        return TempSensor(self, index, name)

    def _convert(self):
        for ds in self._ds_array:
            try:
                ds.convert_temp()
            except Exception as e:
                print(f"Error starting temperature conversion: {e}")

    def _read(self, ds, rom):
        try:
            temp = ds.read_temp(rom)
        except Exception as e:
            print(f"Error reading temperature sensor: {e}")
            return None
        if (temp is None or temp == POWER_ON_VALUE
                or not MIN_VALID <= temp <= MAX_VALID):
            print(f"Invalid temperature reading: {temp}")
            return None
        return temp

    def scan(self):
        if not self.complete():
            self._scans_until_search -= 1
            if self._scans_until_search <= 0:
                self._find_sensors()
            return

        sensor_index = 0
        for ds, roms in zip(self._ds_array, self._roms_array):
            for rom in roms:
                temp = self._read(ds, rom)
                if temp is not None:
                    self.temperatures[sensor_index] = temp
                    self._failed_reads[sensor_index] = 0
                else:
                    self._failed_reads[sensor_index] += 1
                    if self._failed_reads[sensor_index] >= MAX_FAILED_READS:
                        self.temperatures[sensor_index] = None
                sensor_index += 1
        self._convert()
