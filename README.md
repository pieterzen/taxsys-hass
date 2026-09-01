# Taxsys Home Assistant Integration

A custom component for Home Assistant to track taxi rides from the Taxsys portal.

## 🚀 Features

- **Live Tracking**: Real-time taxi location on the HASS map via `device_tracker`.
- **Smart Scheduling**: Per-direction (outbound/return) planned and actual departure/arrival time sensors.
- **Delays**: Pickup and drop-off delay sensors for both directions.
- **Driver & Status**: Driver name and ride status sensors for each direction.
- **Addresses**: Pickup and drop-off address sensors for each direction.
- **Calendar**: `calendar.taxi_planning` exposes all upcoming rides in the HASS Calendar panel.
- **En Route Binary Sensor**: `binary_sensor.taxi_en_route` turns on while the driver is actively driving — ideal for automations.
- **Localized**: Full Dutch (NL) and English (EN) support via HASS translations (auto-detected from your HASS language setting).
- **Efficient**: Built with `DataUpdateCoordinator` and `curl_cffi` for non-blocking, TLS-fingerprint-safe updates.

## 🛠 Installation

### Manual Installation
1. Copy the `taxsys` folder into your Home Assistant `/config/custom_components/` directory.
2. Restart Home Assistant.
3. Go to **Settings** → **Devices & Services** → **Add Integration** → Search for **"Taxsys"**.
4. Enter your credentials and company code.

### Requirements
- Home Assistant 2023.1+
- `curl_cffi >= 0.7.2` (installed automatically via `manifest.json`)

## ⚙️ Configuration

The integration requires:
- **Company Code**: (e.g., `g-wda`)
- **Username**: Your portal login email.
- **Password**: Your portal password.

Language is detected automatically from your Home Assistant language setting — no manual selection needed.

## 📡 Entities

### Sensors (per direction: outbound / return)

| Entity | Description |
|---|---|
| `sensor.taxi_outbound_planned_departure` | Planned departure time (outbound) |
| `sensor.taxi_outbound_planned_arrival` | Planned arrival time (outbound) |
| `sensor.taxi_outbound_actual_pickup` | Actual pickup time (outbound) |
| `sensor.taxi_outbound_actual_dropoff` | Actual drop-off time (outbound) |
| `sensor.taxi_outbound_pickup_delay` | Pickup delay in minutes (outbound) |
| `sensor.taxi_outbound_dropoff_delay` | Drop-off delay in minutes (outbound) |
| `sensor.taxi_outbound_driver` | Driver name (outbound) |
| `sensor.taxi_outbound_status` | Ride status (outbound) |
| `sensor.taxi_outbound_pickup_address` | Pickup address (outbound) |
| `sensor.taxi_outbound_dropoff_address` | Drop-off address (outbound) |
| `sensor.taxi_return_*` | Same set for the return ride |

### Other Entities

| Entity | Description |
|---|---|
| `sensor.taxi_ride_count` | Total number of upcoming rides |
| `device_tracker.taxi_location` | Live GPS position of the taxi |
| `binary_sensor.taxi_en_route` | On while driver is actively en route |
| `calendar.taxi_planning` | Upcoming rides in the HASS Calendar panel |

## 🗓 Lovelace Card

See [lovelace/README.md](lovelace/README.md) for a contextual markdown card that shows the next upcoming ride, driver, and live status.

## 🤖 Example Automation

```yaml
trigger:
  - platform: state
    entity_id: binary_sensor.taxi_en_route
    to: "on"
action:
  - service: notify.mobile_app
    data:
      message: "The taxi is on its way!"
```
