#!/usr/bin/env python3

import requests
import datetime
import os
import sys
from typing import List, Dict, Any
from zoneinfo import ZoneInfo  # Für Zeitzonenbehandlung

def get_config():
    config = {
        "HA_URL": "http://192.168.20.15:8123",
        "HA_TOKEN": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiI5ODQ3YzcyMjQ0NWE0OTBmYjViNzljY2FmMzM2MTcyYiIsImlhdCI6MTc0NjcwMzUyMCwiZXhwIjoyMDYyMDYzNTIwfQ.dCGwpNZ8gcmFAwZaB9PMmlr2VSNfFn5Gb9t-V2ZwrZo",
        "SENSOR": "sensor.knutgenstr_12_strompreis"
    }

    print("[DEBUG] Initialisiere Konfiguration mit Standardwerten")

    for key in ['HA_URL', 'HA_TOKEN', 'SENSOR']:
        if key in os.environ:
            config[key] = os.environ[key]
            log_value = "***" if key == "HA_TOKEN" else os.environ[key]
            print(f"[DEBUG] {key} aus Umgebungsvariable übernommen: {log_value}")

    if len(sys.argv) > 1:
        config["SENSOR"] = sys.argv[1]
        print(f"[DEBUG] SENSOR aus Kommandozeile übernommen: {sys.argv[1]}")

    print(f"[INFO] Finale Konfiguration: HA_URL={config['HA_URL']}, SENSOR={config['SENSOR']}")
    return config

def fetch_electricity_prices(config: Dict[str, str], days: int = 100) -> List[Dict[str, Any]]:
    end_date = datetime.datetime.now()
    start_date = end_date - datetime.timedelta(days=days)
    start_date_str, end_date_str = start_date.isoformat(), end_date.isoformat()

    headers = {
        "Authorization": f"Bearer {config['HA_TOKEN']}",
        "Content-Type": "application/json",
    }

    url = f"{config['HA_URL']}/api/history/period/{start_date_str}"
    params = {
        "filter_entity_id": config['SENSOR'],
        "end_time": end_date_str,
        "minimal_response": False,
        "significant_changes_only": False,
        "no_attributes": False
    }

    print(f"Abfrage: {url} | Zeitraum: {start_date_str} bis {end_date_str}")

    try:
        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status()
        data = response.json()

        if not data or len(data) == 0:
            print("Keine Daten gefunden.")
            return []

        sensor_data = data[0]
        print(f"{len(sensor_data)} Datenpunkte erhalten. Hinweis: Bei gleichbleibenden Werten enthält die History API keine zusätzlichen Einträge.")
        return sensor_data

    except Exception as e:
        print(f"Fehler: {e}")
        return []

def format_date(date_str):
    """Formatiert ISO-Datum für Europe/Berlin-Zeit"""
    try:
        dt = datetime.datetime.fromisoformat(date_str)
        dt = dt.astimezone(ZoneInfo("Europe/Berlin"))
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception as e:
        print(f"[WARN] Fehler beim Parsen von Datum: {date_str} ({e})")
        return date_str

def format_price(price_str):
    """Formatiert den Preis für die Anzeige"""
    try:
        return f"{float(price_str):.4f}"
    except:
        return price_str

def main():
    config = get_config()
    print(f"Rufe Strompreise der letzten 100 Tage von {config['SENSOR']} ab...")
    prices = fetch_electricity_prices(config, 100)

    if not prices:
        print("Keine Daten gefunden")
        return

    print(f"Gefunden: {len(prices)} Preisdatenpunkte")
    print("\nStrompreise (neueste zuerst):")
    print("=" * 60)
    print(f"{'Zeitstempel':<20} {'Preis':<10} {'Einheit':<10}")
    print("-" * 60)

    sorted_prices = sorted(prices, key=lambda x: x.get("last_changed", ""), reverse=True)

    for entry in sorted_prices:
        timestamp = format_date(entry.get("last_changed", "Unbekannt"))
        state = format_price(entry.get("state", "Unbekannt"))
        attributes = entry.get("attributes", {})
        unit = attributes.get("unit_of_measurement", "") if attributes else ""
        print(f"{timestamp:<20} {state:<10} {unit:<10}")

if __name__ == "__main__":
    main()
