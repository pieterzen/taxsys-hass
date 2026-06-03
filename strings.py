
STRINGS = {
    "nl": {
        "departure": "Taxi Vertrek",
        "driver": "Taxi Chauffeur",
        "history": "Taxi Laatste Rit",
        "location": "Taxi Locatie",
        "inactive": "Inactief",
        "none": "Geen",
        "completed": "Voltooid",
        "duration": "Duur",
        "departure_time": "Vertrektijd",
        "arrival_time": "Aankomsttijd"
    },
    "en": {
        "departure": "Taxi Departure",
        "driver": "Taxi Driver",
        "history": "Taxi Last Ride",
        "location": "Taxi Location",
        "inactive": "Inactive",
        "none": "None",
        "completed": "Completed",
        "duration": "Duration",
        "departure_time": "Departure Time",
        "arrival_time": "Arrival Time"
    }
}

def get_string(lang, key):
    return STRINGS.get(lang, STRINGS["en"]).get(key, key)
