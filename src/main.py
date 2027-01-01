""" Main program """

import json
import time
import gc
import network
import _thread
from machine import Pin
from machine import WDT
from temp_sensor import TempSensors
from http_view import HTTPView
from valve import Valve
from led import Led
from regulator import Regulator
from pump import Pump
from persistent_state import PersistentState
import machine
from system_controller import SystemController
import crashdump

# Reset if the main loop hangs. Generous timeout since the valve position is
# tracked open-loop and only persisted every 10 minutes.
wdt = WDT(timeout=60000)

with open("settings.json") as f:
    settings = json.load(f)

persistent_state = PersistentState()
persistent_state.load()

print("Set up LEDs")
main_led = Led(13)
pump_led = Led(14)
valve_led = Led(15)
wifi_led = Led(16)

print("Set up wifi client")
wifi_client = network.WLAN(network.WLAN.IF_STA)
wifi_client.active(True)
try:
    # Power saving makes the ESP32 miss packets on a weak connection
    wifi_client.config(pm=network.WLAN.PM_NONE)
except Exception as e:
    print(f"Could not disable WiFi power saving: {e}")
print(f"Network active: {wifi_client.active()}")



# Set up network
print("Set up Access point")
access_point = network.WLAN(network.AP_IF)
access_point.active(False) # Reset if active
access_point.active(True)
access_point.config(essid=settings["access_point"]["ssid"],
          password=settings["access_point"]["password"],
          authmode=network.AUTH_WPA_WPA2_PSK)
print('Access Point Active: ', access_point.ifconfig())

print("Set up pump")
pump = Pump(access_point)
if persistent_state.state["pump_status"] == Pump.ON:
    pump.start()
elif persistent_state.state["pump_status"] == Pump.OFF:
    pump.stop()

print("Set up Temp Sensors")
temp_sensors = TempSensors(32, 33, expected_count=5)
ambient_temp = temp_sensors.get_sensor(0, "ambient_temp")
primary_supply_temp = temp_sensors.get_sensor(1, "primary_supply_temp")
primary_return_temp = temp_sensors.get_sensor(2, "primary_return_temp")
secondary_supply_temp = temp_sensors.get_sensor(3, "secondary_supply_temp")
secondary_return_temp = temp_sensors.get_sensor(4, "secondary_return_temp")

print("Set up Valve")
pin_open_valve = Pin(19, Pin.OUT, value=1)
pin_close_valve = Pin(18, Pin.OUT, value=1)
valve = Valve(
    pin_open_valve,
    pin_close_valve)
valve.position = persistent_state.state["valve_position"]

print("set up Regulator")
regulator = Regulator(
    primary_supply_temp=primary_supply_temp,
    secondary_supply_temp=secondary_supply_temp,
    ambient_temp=ambient_temp,
    valve=valve,
    pump=pump)
regulator.mode = persistent_state.state["regulator_mode"]
regulator.gain = persistent_state.state["curve_gain"]
regulator.offset = persistent_state.state["base_temp"]
regulator.proportional_gain = persistent_state.state["proportional_gain"]

system = SystemController(
    regulator=regulator,
    pump=pump,
    valve=valve,
    ambient_temp=ambient_temp,
    primary_supply_temp=primary_supply_temp,
    primary_return_temp=primary_return_temp,
    secondary_supply_temp=secondary_supply_temp,
    secondary_return_temp=secondary_return_temp,
    temp_sensors=temp_sensors,
    persistent_state=persistent_state)

WIFI_RETRY_MS = 30000
last_wifi_attempt = None

def ensure_wifi():
    """Start a (non-blocking) reconnect at most every WIFI_RETRY_MS.

    connect() only starts the association; calling it again every loop
    would abort the attempt in progress before it can complete.
    """
    global last_wifi_attempt
    if wifi_client.isconnected():
        return
    now = time.ticks_ms()
    if (last_wifi_attempt is not None
            and time.ticks_diff(now, last_wifi_attempt) < WIFI_RETRY_MS):
        return
    last_wifi_attempt = now
    try:
        print("WiFi not connected, reconnecting")
        wifi_client.disconnect()
        wifi_client.connect(settings["station"]["ssid"], settings["station"]["password"])
    except Exception as e:
        print(f"WiFi reconnect failed: {e}")

def cleanup():
    valve.stop()
    try:
        access_point.active(False)
        wifi_client.active(False)
        persistent_state.update(system)
        persistent_state.save()
        print("Shutdown complete")
    except Exception as e:
        print(f"Error during shutdown: {e}")


def reset():
    """Perform cleanup before reset"""
    cleanup()
    machine.reset()

system_lock = _thread.allocate_lock()

print("set up HTTP View")
http_v = HTTPView(
    wifi_client,
    access_point,
    system=system,
    port=settings["web_server"]["port"],
    reset_function=reset,
    lock=system_lock)
http_v.add_sensor(ambient_temp)
http_v.add_sensor(primary_supply_temp)
http_v.add_sensor(primary_return_temp)
http_v.add_sensor(secondary_supply_temp)
http_v.add_sensor(secondary_return_temp)
http_v.start()

print("Starting main loop")
PERIOD = 1000 # ms
try:
    while True:
        wdt.feed()
        system.uptime+=1
        start_loop_time = time.ticks_ms()
        with system_lock:
            main_led.switch()
            pump.refresh()
            if pump.status == Pump.UNKNOWN:
                pump_led.on()
            else:
                pump_led.switch()
            pulse_ms = valve.refresh()
            temp_sensors.scan()
            regulator.regulate()
            ensure_wifi()
            if wifi_client.isconnected():
                wifi_led.switch()
            else:
                wifi_led.on()
            persistent_state.update(system)
            gc.collect()
        end_loop_time = time.ticks_ms()
        loop_time = time.ticks_diff(end_loop_time, start_loop_time)
        system.record_loop_time(loop_time - pulse_ms)
        print(f"loop time: {loop_time}, free mem: {gc.mem_free()}")
        sleep_time = max(0, PERIOD - loop_time)
        time.sleep_ms(sleep_time)


except KeyboardInterrupt:
    print("Stopping...")
    cleanup()


except Exception as e:
    # Other errors - clean shutdown and reset
    print(f"Unexpected error: {e}")
    crashdump.write(e)
    print("Performing reset...")
    try:
        reset()
    except Exception:
        machine.reset()
