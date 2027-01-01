# CommunityHeatControl
Control/monitor my community heating system




## Circuit

![alt text](circuit.png "Title")



## Settings

The `settings.json` file contains the configuration parameters for the ESP32-based heating control system. Create this file in the root directory with your specific values.

### Configuration Structure

The settings file is structured with three main sections:

#### 1. Station (WiFi Client) Configuration
Configures the ESP32 to connect to an existing WiFi network as a client.
- **ssid**: The name of your WiFi network
- **password**: The WiFi network password


#### 2. Access Point Configuration
Configures the ESP32 to create its own WiFi hotspot for direct access. Used by Shelly plug and direct access if not connected to WiFi.
- **ssid**: The network name that devices can connect to directly
- **password**: Password for connecting to the ESP32's hotspot


#### 3. Web Server Configuration
Configures the built-in web interface.
- **port**: TCP port number for accessing the web control panel

### Example Configuration

```json
{
    "station": {
        "ssid": "YourWiFiNetwork",
        "password": "your_wifi_password"
    },
    "access_point": {
        "ssid": "HeatController",
        "password": "your_ap_password"
    },
    "web_server": {
        "port": 80
    }
}
```

## Home Assistant

Home Assistant polls `GET /status` (JSON) with a RESTful sensor and controls the
system through the same GET endpoints as the web UI, e.g. `/pump?state=on`,
`/regulator?state=auto` and `/set_base_temp?state=increase`. Polling is used
instead of MQTT since it tolerates an unstable WiFi connection: if the ESP is
unreachable the entities simply become unavailable until the next successful poll.

`/status` also reports how long the main loop takes, excluding valve pulses and
the sleep that fills up each second: `loop_ms` is the latest iteration and `max_loop_ms` the
longest since start.

The five temperature sensors are identified by their order on the buses. If any
of them is missing at startup, all temperatures are reported as `null` and the
valve is left alone until all five are found; the buses are searched again every
10 seconds. `sensors_ok` and `sensors_found` show this in `/status`.

`state_source` tells where the settings came from at startup: `file`, `backup`
(the state file was damaged) or `defaults` (neither was usable, so the regulator
is in manual mode).

Base temperature and curve gain can also be set to an exact value, which is saved
right away: `/set_base_temp?value=31` (15 to 60) and `/set_curve_gain?value=0.6`
(0 to 3). Anything else is answered with status 400 and changes nothing.

## Valve control

Every 10 minutes the building supply temperature is compared with the desired one.
Up to 2 °C off nothing happens, up to 4 °C off the valve motor runs for half a
second, and above that for a full second. (The limits apply to the error multiplied
by the proportional gain.)

## Tests

`python3 -m unittest discover tests` runs on a computer, with the simulator's fake
hardware.
