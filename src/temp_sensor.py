from machine import Pin
import ds18x20
import onewire

# DS18B20 reports 85.0 when read before a conversion has completed
POWER_ON_VALUE = 85.0
MIN_VALID = -55.0
MAX_VALID = 125.0
# Keep the last good value through this many consecutive failed reads
MAX_FAILED_READS = 10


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
    def __init__(self, *ports):
        self._ds_array = []
        self._roms_array = []

        for port in ports:
            one_wire = onewire.OneWire(Pin(port))
            ds_array = ds18x20.DS18X20(one_wire)
            self._ds_array.append(ds_array)
            self._roms_array.append(ds_array.scan())

        count = sum(len(roms) for roms in self._roms_array)
        self.temperatures = [None] * count
        self._failed_reads = [0] * count

        self._convert()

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
