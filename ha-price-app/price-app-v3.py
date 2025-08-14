#!/usr/bin/env python3

import requests
import datetime
import os
import sys
import csv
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

def cleanup_old_data(csv_path: str, months: int = 4):
    """Löscht Daten aus der CSV-Datei, die älter als die angegebene Anzahl von Monaten sind"""
    if not os.path.exists(csv_path):
        print(f"[INFO] Keine CSV-Datei zum Bereinigen gefunden: {csv_path}")
        return
    
    try:
        # Berechne das Datum vor 4 Monaten
        cutoff_date = datetime.datetime.now() - datetime.timedelta(days=30*months)
        cutoff_date = cutoff_date.replace(tzinfo=ZoneInfo("Europe/Berlin"))
        
        # Lese alle Daten aus der CSV
        all_data = []
        with open(csv_path, 'r', newline='') as csvfile:
            reader = csv.reader(csvfile)
            headers = next(reader)  # Header speichern
            all_data.append(headers)
            
            kept_count = 0
            removed_count = 0
            
            for row in reader:
                if not row or len(row) < 1:
                    continue
                
                try:
                    # Parsen des Zeitstempels
                    timestamp = datetime.datetime.strptime(row[0], "%Y-%m-%d %H:%M:%S")
                    timestamp = timestamp.replace(tzinfo=ZoneInfo("Europe/Berlin"))
                    
                    # Behalte nur Daten, die neuer als der Cutoff sind
                    if timestamp >= cutoff_date:
                        all_data.append(row)
                        kept_count += 1
                    else:
                        removed_count += 1
                        
                except Exception as e:
                    print(f"[WARN] Fehler beim Parsen der Zeile {row}: {e}")
                    all_data.append(row)  # Im Zweifel behalten wir die Daten
                    kept_count += 1
        
        # Schreibe die gefilterten Daten zurück
        with open(csv_path, 'w', newline='') as csvfile:
            writer = csv.writer(csvfile)
            for row in all_data:
                writer.writerow(row)
        
        print(f"[INFO] Datenbereinigung abgeschlossen: {removed_count} alte Einträge entfernt, {kept_count} Einträge behalten")
    
    except Exception as e:
        print(f"[ERROR] Fehler bei der Datenbereinigung: {e}")

def save_to_csv(prices: List[Dict[str, Any]]):
    """Speichert Preise in CSV-Datei im data-Ordner, ohne bestehende Daten zu überschreiben"""
    # Erstelle den data-Ordner, falls nicht vorhanden
    data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    if not os.path.exists(data_dir):
        os.makedirs(data_dir)
        print(f"[INFO] Ordner {data_dir} erstellt")
    
    csv_path = os.path.join(data_dir, "electricity_prices.csv")
    
    # Bereits vorhandene Datenpunkte ermitteln (anhand Zeitstempel)
    existing_timestamps = set()
    if os.path.exists(csv_path):
        try:
            with open(csv_path, 'r', newline='') as csvfile:
                reader = csv.reader(csvfile)
                header = next(reader, None)  # Header überspringen
                for row in reader:
                    if row and len(row) > 0:
                        existing_timestamps.add(row[0])
            print(f"[INFO] {len(existing_timestamps)} bestehende Datenpunkte gefunden")
        except Exception as e:
            print(f"[WARN] Fehler beim Lesen der CSV: {e}")
    
    # Neue Datenpunkte sammeln
    new_entries = []
    for entry in prices:
        timestamp = entry.get("last_changed", "Unbekannt")
        state = entry.get("state", "Unbekannt")
        attributes = entry.get("attributes", {})
        unit = attributes.get("unit_of_measurement", "") if attributes else ""
        
        formatted_timestamp = format_date(timestamp)
        
        if formatted_timestamp not in existing_timestamps:
            new_entries.append([formatted_timestamp, state, unit])
    
    # Neue Datenpunkte an CSV anhängen
    mode = 'a' if os.path.exists(csv_path) else 'w'
    try:
        with open(csv_path, mode, newline='') as csvfile:
            writer = csv.writer(csvfile)
            if mode == 'w':  # Nur bei neuer Datei Header schreiben
                writer.writerow(['Zeitstempel', 'Preis', 'Einheit'])
            
            for entry in new_entries:
                writer.writerow(entry)
        
        print(f"[INFO] {len(new_entries)} neue Datenpunkte zur CSV hinzugefügt: {csv_path}")
        
        # Alte Daten bereinigen (älter als 4 Monate)
        cleanup_old_data(csv_path)
        
    except Exception as e:
        print(f"[ERROR] Fehler beim Speichern der CSV: {e}")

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
    
    # CSV-Export durchführen
    save_to_csv(prices)

if __name__ == "__main__":
    main()
