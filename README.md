# Taxsys Home Assistant Integration

A custom component for Home Assistant to track taxi rides from the Taxsys portal.

## 🚀 Features

- **Live Tracking**: Real-time taxi location on the HASS map via `device_tracker`.
- **Next Ride at a Glance**: `sensor.taxi_next_ride` — a single sensor whose
  state is the next departure time (either direction), with driver, status,
  addresses and delays as attributes.
- **Full Ride Data as an Array**: `sensor.taxi_rides` exposes all rides
  (last 7 days completed + all upcoming) as a `rides` list attribute, so
  dashboards and templates can pick exactly what to display instead of
  hard-coding a sensor per field. See `lovelace/taxi_rides_list_card.yaml`
  for a working example.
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

### `sensor.taxi_next_ride`

State: timestamp of the next non-completed ride (either direction).

Attributes (same shape as each entry in `sensor.taxi_rides`' `rides` list):

| Attribute | Description |
|---|---|
| `direction` | `outbound` or `return` |
| `date`, `weekday`, `ride_number` | Ride identifiers |
| `planned_departure`, `planned_arrival` | Planned times |
| `actual_pickup`, `actual_dropoff` | Actual times (once available) |
| `pickup_delay`, `dropoff_delay` | Delay in minutes |
| `driver` | Driver name |
| `status` | Ride status text |
| `pickup_address`, `dropoff_address` | Addresses |
| `pickup_latitude`, `pickup_longitude` | Coordinates when available |
| `completed` | `true` once the ride is finished |

### `sensor.taxi_rides`

State: number of rides in the `rides` list (last 7 days completed + all
upcoming). The `rides` attribute is a list of dicts, each with the same
fields as `sensor.taxi_next_ride`'s attributes above.

> **Recorder note**: this sensor's `rides` attribute changes shape often.
> Exclude it from long-term history in `configuration.yaml`:
> ```yaml
> recorder:
>   exclude:
>     entities:
>       - sensor.taxi_rides
> ```

### Other Entities

| Entity | Description |
|---|---|
| `device_tracker.taxi_location` | Live GPS position of the taxi |
| `binary_sensor.taxi_en_route` | On while driver is actively en route |
| `calendar.taxi_planning` | Upcoming rides in the HASS Calendar panel |

## 🗓 Lovelace Cards

See [lovelace/README.md](lovelace/README.md) for:
- a "next ride" markdown card driven by `sensor.taxi_next_ride`
- an "upcoming & history" list card driven by `sensor.taxi_rides`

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

## ⚠️ Migration from earlier versions

Versions before this release exposed 20 sensors
(`sensor.taxi_outbound_*` / `sensor.taxi_return_*`, one per field per
direction). These have been replaced by `sensor.taxi_next_ride` and
`sensor.taxi_rides`. If you have automations or dashboards referencing the
old per-direction sensors, update them to read from the new sensors'
attributes instead (see the tables above).
