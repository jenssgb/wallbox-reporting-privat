import requests
import datetime

TIBBER_API_TOKEN = 'jx9pv4iT_AKE_Rjh1145iBghPbsmRYouAN_pjoyZEiY'
HOME_ID = '099d739f-0d27-402d-8885-bf2ddf56ee1d'

def get_tibber_average_price():
    # Aktuelles Datum und Monat berechnen
    now = datetime.datetime.now()
    start_date = now.replace(day=1).strftime('%Y-%m-%d')
    end_date = now.strftime('%Y-%m-%d')
    print(f"Startdatum: {start_date}, Enddatum: {end_date}")  # Debug-Ausgabe

    # Tibber API URL und Header
    url = "https://api.tibber.com/v1-beta/gql"
    headers = {
        "Authorization": f"Bearer {TIBBER_API_TOKEN}",
        "Content-Type": "application/json"
    }
    print(f"URL: {url}, Headers: {headers}")  # Debug-Ausgabe

    # GraphQL Query für den Durchschnittspreis
    query = f"""
    {{
        viewer {{
            home(id: "{HOME_ID}") {{
                currentSubscription {{
                    priceInfo {{
                        current {{
                            total
                        }}
                        range(resolution: DAILY, last: 31) {{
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
    """
    print(f"GraphQL Query: {query}")  # Debug-Ausgabe

    response = requests.post(url, json={'query': query}, headers=headers)
    print(f"Response Status Code: {response.status_code}")  # Debug-Ausgabe
    data = response.json()
    print(f"Response JSON: {data}")  # Debug-Ausgabe

    # Preise des aktuellen Monats extrahieren und Durchschnitt berechnen
    prices = []
    for node in data['data']['viewer']['home']['currentSubscription']['priceInfo']['range']['nodes']:
        date = node['startsAt'][:10]
        if start_date <= date <= end_date:
            prices.append(node['total'])
    print(f"Preise des aktuellen Monats: {prices}")  # Debug-Ausgabe

    average_price = sum(prices) / len(prices) if prices else 0
    print(f"Durchschnittspreis: {average_price}")  # Debug-Ausgabe

    return average_price

if __name__ == "__main__":
    average_price = get_tibber_average_price()
    print(f"Durchschnittspreis von Tibber für den aktuellen Monat bis heute: {average_price:.4f} EUR")
