import requests
from datetime import datetime

# Tibber-Zugangsdaten
TIBBER_API_TOKEN = 'jx9pv4iT_AKE_Rjh1145iBghPbsmRYouAN_pjoyZEiY'
HOME_ID = '099d739f-0d27-402d-8885-bf2ddf56ee1d'
TIBBER_API_URL = 'https://api.tibber.com/v1-beta/gql'

# Abfrage: 744 Stunden vor dem 1. April 2025 (entspricht 1. – 31. März)
query = f'''
{{
  viewer {{
    home(id: "{HOME_ID}") {{
      currentSubscription {{
        priceInfo {{
          range(resolution: HOURLY, before: "2025-04-01T00:00:00+01:00", last: 744) {{
            nodes {{
              startsAt
              total
            }}
          }}
        }}
      }}
    }}
  }}
}}
'''

headers = {
    'Authorization': f'Bearer {TIBBER_API_TOKEN}',
    'Content-Type': 'application/json'
}

response = requests.post(TIBBER_API_URL, json={'query': query}, headers=headers)

try:
    response.raise_for_status()
    data = response.json()
    print("📦 API Antwort erhalten.")

    # Gib die Antwort zur Kontrolle aus
    import json
    print(json.dumps(data, indent=2))

    # Versuche auf Preisdaten zuzugreifen
    range_data = data.get('data', {}).get('viewer', {}).get('home', {}).get('currentSubscription', {}).get('priceInfo', {}).get('range')

    if range_data is None:
        print("⚠️ Keine Preisdaten verfügbar – 'range' ist leer. Wahrscheinlich stellt Tibber keine Daten für März 2025 bereit.")
    else:
        prices = range_data.get('nodes', [])
        if not prices:
            print("⚠️ 'range' ist vorhanden, aber keine Preispunkte enthalten.")
        else:
            with open("tibber_hourly_march.csv", "w") as f:
                f.write("timestamp,price_eur_per_kwh\n")
                for p in prices:
                    f.write(f"{p['startsAt']},{p['total']}\n")
            print("✅ HOURLY-Preise für März gespeichert in 'tibber_hourly_march.csv'.")

except requests.exceptions.RequestException as e:
    print(f"❌ HTTP-Fehler: {e}")
except Exception as e:
    print(f"❌ Allgemeiner Fehler: {e}")
