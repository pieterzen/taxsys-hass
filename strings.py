"""Localised strings for Taxsys sensors and UI."""

STRINGS = {
    "nl": {
        "departure": "Taxi Vertrek",
        "driver": "Taxi Chauffeur",
        "ride_count": "Taxi Ritten",
        "location": "Taxi Locatie",
        "inactive": "Inactief",
        "none": "Geen",
        "completed": "Voltooid",
        "duration": "Duur",
        "departure_time": "Vertrektijd",
        "arrival_time": "Aankomsttijd",
    },
    "en": {
        "departure": "Taxi Departure",
        "driver": "Taxi Driver",
        "ride_count": "Taxi Rides",
        "location": "Taxi Location",
        "inactive": "Inactive",
        "none": "None",
        "completed": "Completed",
        "duration": "Duration",
        "departure_time": "Departure Time",
        "arrival_time": "Arrival Time",
    },
}


def get_string(lang: str, key: str) -> str:
    return STRINGS.get(lang, STRINGS["en"]).get(key, key)
