#!/usr/bin/env python3

import requests
import datetime
import os
import sys
import re
from typing import List, Dict, Any

def get_config():
    """
    Stellt die Konfiguration für die Anwendung direkt bereit, ohne externe Datei.
    
    Die Konfigurationswerte werden wie folgt priorisiert:
    1. Kommandozeilenargumente (höchste Priorität, nur für SENSOR)
    2. Umgebungsvariablen
    3. Eingebaute Standardwerte (niedrigste Priorität)
    
    Returns:
        Dict[str, str]: Ein Dictionary mit den Konfigurationsparametern für die Anwendung
    """
    # Standardkonfiguration - direkt im Code definiert
    config = {
        "HA_URL": "http://192.168.20.15:8123",       # Home Assistant URL
        "HA_TOKEN": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiI5ODQ3YzcyMjQ0NWE0OTBmYjViNzljY2FmMzM2MTcyYiIsImlhdCI6MTc0NjcwMzUyMCwiZXhwIjoyMDYyMDYzNTIwfQ.dCGwpNZ8gcmFAwZaB9PMmlr2VSNfFn5Gb9t-V2ZwrZo",  # Token für Home Assistant API
        "SENSOR": "sensor.knutgenstr_12_strompreis"  # Name des Strompreis-Sensors in HA
    }
    
    print("[DEBUG] Initialisiere Konfiguration mit Standardwerten")
    
    # Umgebungsvariablen haben Vorrang vor Standardwerten
    for key in ['HA_URL', 'HA_TOKEN', 'SENSOR']:
        if key in os.environ:
            config[key] = os.environ[key]
            # Zeige Token nicht vollständig an
            log_value = "***" if key == "HA_TOKEN" else os.environ[key]
            print(f"[DEBUG] {key} aus Umgebungsvariable übernommen: {log_value}")
    
    # Kommandozeilen-Argument für SENSOR hat höchste Priorität
    if len(sys.argv) > 1:
        config["SENSOR"] = sys.argv[1]
        print(f"[DEBUG] SENSOR aus Kommandozeile übernommen: {sys.argv[1]}")
    
    print(f"[INFO] Finale Konfiguration: HA_URL={config['HA_URL']}, SENSOR={config['SENSOR']}")
    return config

def fetch_electricity_prices(config: Dict[str, str], days: int = 10) -> List[Dict[str, Any]]:
    """Ruft Strompreisdaten von Home Assistant ab (History API)"""
    # Zeitraum berechnen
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
    """Formatiert ISO-Datum für bessere Lesbarkeit"""
    try:
        dt = datetime.datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except:
        return date_str

def format_price(price_str):
    print(f"API-Anfrage an History API: {url}")
    print(f"Zeitraum: {start_date_str} bis {end_date_str}")
    
    # Anfrage senden
    try:
        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status()
        data = response.json()
        
        # Home Assistant gibt eine Liste von Listen zurück
        if not data or len(data) == 0:
            print("Keine Daten von der History API erhalten.")
            return []
        
        # Verlaufsdaten für unseren Sensor erhalten
        sensor_data = data[0]
        print(f"History API hat {len(sensor_data)} Datenpunkte geliefert.")
        print("Hinweis: Bei gleichbleibenden Werten liefert die History API keine zusätzlichen Datenpunkte.")
        
        return sensor_data
        
    except requests.exceptions.RequestException as e:
        print(f"Fehler beim Abrufen der Daten von der History API: {e}")
        return []

def format_date(date_str):
    """Formatiert das ISO-Datum für eine bessere Lesbarkeit"""
    try:
        dt = datetime.datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except:
        return date_str

def format_price(price_str):
    """Formatiert den Preis für die Anzeige"""
    try:
        return f"{float(price_str):.4f}"
    except:
        return price_str

def main():
    config = get_config()
    print(f"Rufe Strompreise der letzten 10 Tage von {config['SENSOR']} ab...")
    prices = fetch_electricity_prices(config, 10)
    
    if not prices:
        print("Keine Daten gefunden")
        return
    
    print(f"Gefunden: {len(prices)} Preisdatenpunkte")
    print("\nStrompreise (neueste zuerst):")
    print("=" * 60)
    print(f"{'Zeitstempel':<20} {'Preis':<10} {'Einheit':<10}")
    print("-" * 60)
    
    # Nach Zeitstempel sortieren, neueste zuerst
    sorted_prices = sorted(prices, key=lambda x: x.get("last_changed", ""), reverse=True)
    
    for entry in sorted_prices:
        timestamp = format_date(entry.get("last_changed", "Unbekannt"))
        state = format_price(entry.get("state", "Unbekannt"))
        attributes = entry.get("attributes", {})
        unit = attributes.get("unit_of_measurement", "") if attributes else ""
        
        print(f"{timestamp:<20} {state:<10} {unit:<10}")

if __name__ == "__main__":
    main()
