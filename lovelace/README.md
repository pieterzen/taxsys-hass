# Taxsys Lovelace Cards

Example dashboard cards for the Taxsys integration. These are plain YAML files
you paste into a **Manual Card** in your Home Assistant dashboard — no custom
card frontend dependencies required.

---

## taxi_card.yaml

A contextual markdown card that shows the single next ride (or the current
en-route status), driven entirely by `sensor.taxi_next_ride`.

| Situation | What the card shows |
|-----------|---------------------|
| **En route** | 🚗 Direction, driver, pickup time, expected arrival |
| **Just completed** | ✅ Last ride's actual pickup/dropoff times |
| **Otherwise** | 📅 Next ride date, direction, times, driver, addresses |

### Entities used

```
sensor.taxi_next_ride
binary_sensor.taxi_en_route
```

---

## taxi_rides_list_card.yaml

Demonstrates the "array attribute" pattern: `sensor.taxi_rides` exposes a
`rides` list attribute (last 7 days completed + all upcoming), and this card
loops over it with Jinja2 to render a scrollable timeline — no extra sensors
needed per ride. This is the same shape used by official HASS transit
integrations like `hvv_departures` and `uk_transport`.

Each entry in `rides` has: `direction` (`outbound`/`return`), `date`,
`weekday`, `ride_number`, `planned_departure`, `planned_arrival`,
`actual_pickup`, `actual_dropoff`, `pickup_delay`, `dropoff_delay`, `driver`,
`status`, `pickup_address`, `dropoff_address`, `pickup_latitude`,
`pickup_longitude`, `completed`.

Use this as a starting point for your own automations/templates too, e.g.:

```jinja
{{ state_attr('sensor.taxi_rides', 'rides')[0].driver }}
{{ state_attr('sensor.taxi_rides', 'rides') | selectattr('completed', 'equalto', false) | list }}
```

### Entities used

```
sensor.taxi_rides
```

---

## How to add either card

1. Open your Home Assistant dashboard
2. Click **Edit** (pencil icon) → **Add Card**
3. Scroll to the bottom and choose **Manual Card**
4. Paste the full contents of the `.yaml` file
5. Click **Save**

## Other display options

- **Calendar panel / calendar card**: `calendar.taxi_planning` shows the same
  ride data as a native HASS timeline — no template needed. Good for a
  full-history/schedule view instead of a text list.
- **Map card**: `device_tracker.taxi_location` for live position while en route.
