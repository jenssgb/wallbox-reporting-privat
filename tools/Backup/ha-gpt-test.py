import requests
from datetime import datetime, timedelta

# Home Assistant-URL und Token anpassen
HA_URL = "http://homeassistant.local:8123"  # Ersetze durch deine Home Assistant-URL
TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiI5ODQ3YzcyMjQ0NWE0OTBmYjViNzljY2FmMzM2MTcyYiIsImlhdCI6MTc0NjcwMzUyMCwiZXhwIjoyMDYyMDYzNTIwfQ.dCGwpNZ8gcmFAwZaB9PMmlr2VSNfFn5Gb9t-V2ZwrZo"      # Ersetze durch dein Token

headers = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json",
}

entity_id = "sensor.knutgenstr_12_strompreis"
end_time = datetime.utcnow()
start_time = end_time - timedelta(days=10)

params = {
    "filter_entity_id": entity_id,
    "start_time": start_time.isoformat(),
    "end_time": end_time.isoformat()
}

response = requests.get(
    f"{HA_URL}/api/history/period",
    headers=headers,
    params=params
)

data = response.json()
if data:
    values = data[0]
    for state in values:
        timestamp = state['last_changed']
        price = state['state']
        unit = state['attributes'].get('unit_of_measurement', '')
        print(f"{timestamp}: {price} {unit}")
else:
    print("Keine Daten gefunden")
