# Taxsys Lovelace Cards

Example dashboard cards for the Taxsys integration. These are plain YAML files
you paste into a **Manual Card** in your Home Assistant dashboard — no custom
card frontend dependencies required.

---

## taxi_card.yaml

A contextual markdown card that automatically shows the most relevant information
based on the current ride state. It adapts throughout the day:

| Situation | What the card shows |
|-----------|---------------------|
| **Default / evening** | Next ride date, planned departure + arrival for both Heen and Terug, driver name |
| **En route to school** (heen) | 🚗 Actual pickup time + planned arrival at school |
| **Alex at school** | ✅ Actual heen times + Terug planned departure/arrival with date |
| **En route home** (terug) | 🚗 Actual pickup time + planned arrival at home |
| **Both rides complete** | ✅ All four actual times (useful for checking delays) |

Times are always shown as clock times (`HH:MM`), never as "X minutes from now".
Dates are shown as `vandaag` / `morgen` / abbreviated day+date for further ahead.

### How to add

1. Open your Home Assistant dashboard
2. Click **Edit** (pencil icon) → **Add Card**
3. Scroll to the bottom and choose **Manual Card**
4. Paste the full contents of `taxi_card.yaml`
5. Click **Save**

### Entities used

The card reads the following entities (all created by the Taxsys integration):

```
sensor.taxi_heen_planned_departure    sensor.taxi_terug_planned_departure
sensor.taxi_heen_planned_arrival      sensor.taxi_terug_planned_arrival
sensor.taxi_heen_actual_pickup        sensor.taxi_terug_actual_pickup
sensor.taxi_heen_actual_dropoff       sensor.taxi_terug_actual_dropoff
sensor.taxi_heen_driver               sensor.taxi_terug_driver
sensor.taxi_heen_status               sensor.taxi_terug_status
binary_sensor.taxi_en_route
```

### Language

Card labels are in Dutch. To translate, find and replace the Dutch strings
in `taxi_card.yaml`:

| Dutch | English equivalent |
|-------|--------------------|
| `Onderweg naar school` | En route to school |
| `Onderweg naar huis` | En route home |
| `Alex is op school` | Alex is at school |
| `Alex is thuis` | Alex is home |
| `Opgehaald om` | Picked up at |
| `Verwachte aankomst` | Expected arrival |
| `Afgeleverd` | Dropped off |
| `Volgende rit` | Next ride |
| `Chauffeur` | Driver |
| `Vertrek` | Departure |
| `Aankomst` | Arrival |
| `vandaag` | today |
| `morgen` | tomorrow |
