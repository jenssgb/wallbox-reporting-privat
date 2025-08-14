#!/usr/bin/env python3

import requests
import datetime
import os
import sys
import re
from typing import List, Dict, Any

def get_config():
    """Lese Konfigurationsdaten aus der data.txt"""
    config_file = os.path.join(os.path.dirname(__file__), "data.txt")
    config = {
        "HA_URL": "http://192.168.20.15:8123",
        "HA_TOKEN": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiI5ODQ3YzcyMjQ0NWE0OTBmYjViNzljY2FmMzM2MTcyYiIsImlhdCI6MTc0NjcwMzUyMCwiZXhwIjoyMDYyMDYzNTIwfQ.dCGwpNZ8gcmFAwZaB9PMmlr2VSNfFn5Gb9t-V2ZwrZo",
        "SENSOR": "sensor.knutgenstr_12_strompreis"
    }
    
    # Versuche die Konfigurationsdatei zu lesen
    try:
        if os.path.exists(config_file):
            with open(config_file, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        key, value = line.split('=', 1)
                        key = key.strip()
                        value = value.strip().strip('"\'')
                        
                        # Bash-Style-Variablenersetzungen verarbeiten
                        if '${' in value and '}' in value:
                            # Extrahiere den Standardwert nach dem Muster ${VAR:-default}
                            match = re.match(r'\${([^}]+?)(?::-([^}]*))?}', value)
                            if match:
                                env_var = match.group(1)
                                default = match.group(2) or ""
                                value = os.environ.get(env_var, default)
                        
                        if key == 'HA_URL':
                            config['HA_URL'] = value
                        elif key == 'HA_TOKEN':
                            config['HA_TOKEN'] = value.lstrip('${HA_TOKEN:-').rstrip('}')
                        elif key == 'SENSOR':
                            config['SENSOR'] = value.lstrip('${1:-').rstrip('}')
    except Exception as e:
        print(f"Warnung: Fehler beim Lesen der Konfigurationsdatei: {e}")
    
    # Überschreibe mit Umgebungsvariablen, falls vorhanden
    if "HA_URL" in os.environ:
        config["HA_URL"] = os.environ["HA_URL"]
    if "HA_TOKEN" in os.environ:
        config["HA_TOKEN"] = os.environ["HA_TOKEN"]
    if len(sys.argv) > 1:
        config["SENSOR"] = sys.argv[1]
    elif "SENSOR" in os.environ:
        config["SENSOR"] = os.environ["SENSOR"]
        
    return config

def fetch_electricity_prices(config: Dict[str, str], days: int = 10) -> List[Dict[str, Any]]:
    """
    Ruft die Strompreisdaten der letzten 'days' Tage von Home Assistant ab.
    
    Args:
        config: Konfigurationsdaten
        days: Anzahl der Tage für die Rückschau
        
    Returns:
        Liste der Preisdatenpunkte
    """
    # Datumsbereich berechnen
    end_date = datetime.datetime.now()
    start_date = end_date - datetime.timedelta(days=days)
    
    # Datum für API-Anfrage formatieren
    start_date_str = start_date.isoformat()
    end_date_str = end_date.isoformat()
    
    # API-Anfrage vorbereiten
    headers = {
        "Authorization": f"Bearer {config['HA_TOKEN']}",
        "Content-Type": "application/json",
    }
    
    # Statt History API die Recorder API verwenden, um stündliche Daten für einen längeren Zeitraum zu erhalten
    url = f"{config['HA_URL']}/api/recorder/statistics"
    
    # Parameter für die Recorder API
    params = {
        "start_time": start_date_str,
        "end_time": end_date_str,
        "period": "hour",
        "statistic_ids": config['SENSOR'],
        "types": "state"
    }
    
    # Debug-Ausgabe
    print(f"API-Anfrage an: {url}")
    print(f"Zeitraum: {start_date_str} bis {end_date_str}")
    
    # Anfrage senden
    try:
        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status()
        data = response.json()
        
        # Wenn die Recorder API nichts liefert, versuche die History API als Fallback
        if not data or config['SENSOR'] not in data["stats"]:
            print("Keine Daten in der Recorder API gefunden. Versuche History API...")
            return fetch_via_history_api(config, start_date_str, end_date_str)
            
        # Daten aus der Statistik extrahieren
        stats_data = data["stats"][config['SENSOR']]
        
        # Statistik-Daten in ein ähnliches Format wie die History API konvertieren
        result_data = []
        for stat in stats_data:
            # Erstelle ein ähnliches Format wie bei der History API
            entry = {
                "last_changed": stat.get("start", ""),
                "state": str(stat.get("mean", 0)),
                "attributes": {
                    "unit_of_measurement": "EUR/kWh"
                }
            }
            result_data.append(entry)
        
        return result_data
        
    except requests.exceptions.RequestException as e:
        print(f"Fehler beim Abrufen der Daten von der Recorder API: {e}")
        print("Versuche es mit der History API...")
        return fetch_via_history_api(config, start_date_str, end_date_str)

def fetch_via_history_api(config, start_date_str, end_date_str):
    """Fallback-Methode, die die History API verwendet"""
    
    headers = {
        "Authorization": f"Bearer {config['HA_TOKEN']}",
        "Content-Type": "application/json",
    }
    
    # Home Assistant History API Endpunkt
    url = f"{config['HA_URL']}/api/history/period/{start_date_str}"
    
    # Parameter für die History API
    params = {
        "filter_entity_id": config['SENSOR'],
        "end_time": end_date_str,
        "minimal_response": False,
        "significant_changes_only": False,
        "no_attributes": False
    }
    
    print(f"Fallback: API-Anfrage an History API: {url}")
    
    try:
        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status()
        data = response.json()
        
        # Home Assistant gibt eine Liste von Listen zurück
        if not data or len(data) == 0:
            return []
        
        # Verlaufsdaten für unseren Sensor erhalten
        sensor_data = data[0]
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
