import csv
import os
import subprocess
from datetime import datetime, timezone, timedelta
import pytz
import pandas as pd
import requests
import sys
from fpdf import FPDF
import tibber
import asyncio
from config import DOCKER_CONTAINER_NAME, CARDS, OUTPUT_DIR, DOCKER_COMMAND, TIBBER_API_URL, TIBBER_API_TOKEN, HOME_ID, CAR_LICENSE_PLATES

today = datetime.now()

print ("App Start..") 

def fetch_all_transactions():
    print("Fetching all transactions from the database...")
    sql_query = "SELECT transaction_pk, id_tag, start_timestamp, start_value, stop_timestamp, stop_value, stop_reason FROM transaction"
    command = f"mysql -h {DOCKER_CONTAINER_NAME} -u steve -p8ucmNQWZNsx6MOv4f6w5XQ -D stevedb --skip-ssl -e \"{sql_query}\" -B -N"
    result = subprocess.run(command, shell=True, capture_output=True, text=True)
    print(f"Command output: {result.stdout}")
    print(f"Command error: {result.stderr}")
    result.check_returncode()
    transactions = []
    for line in result.stdout.strip().split('\n'):
        transactions.append(line.split('\t'))
    print(f"Fetched {len(transactions)} transactions.")
    return transactions

def explore_database_schema():
    """Erkundet das Datenbankschema und gibt Informationen zu Tabellen und Struktur aus"""
    print("Erkunde Datenbankschema...")
    
    # Liste aller Tabellen in der Datenbank abfragen
    list_tables_query = "SHOW TABLES"
    list_command = f"mysql -h {DOCKER_CONTAINER_NAME} -u steve -p8ucmNQWZNsx6MOv4f6w5XQ -D stevedb --skip-ssl -e \"{list_tables_query}\" -B -N"
    
    try:
        list_result = subprocess.run(list_command, shell=True, capture_output=True, text=True)
        
        if list_result.returncode != 0:
            print(f"Fehler beim Abrufen der Tabellenliste: {list_result.stderr}")
            return
        
        tables = list_result.stdout.strip().split('\n')
        print(f"Gefundene Tabellen in der Datenbank: {tables}")
        
        # Für jede relevante Tabelle die Struktur anzeigen
        for table in tables:
            if not table:  # Leere Zeilen überspringen
                continue
                
            print(f"\nStruktur der Tabelle '{table}':")
            describe_query = f"DESCRIBE {table}"
            describe_command = f"mysql -h {DOCKER_CONTAINER_NAME} -u steve -p8ucmNQWZNsx6MOv4f6w5XQ -D stevedb --skip-ssl -e \"{describe_query}\" -B -N"
            
            describe_result = subprocess.run(describe_command, shell=True, capture_output=True, text=True)
            if describe_result.returncode == 0:
                columns = describe_result.stdout.strip().split('\n')
                for column in columns:
                    print(f"  {column}")
            else:
                print(f"  Fehler beim Abrufen der Tabellenstruktur: {describe_result.stderr}")
        
        # Suchen nach Tabellen mit relevanten Namen für Messwerte
        meter_tables = [t for t in tables if 'meter' in t.lower() or 'value' in t.lower() or 'measure' in t.lower()]
        print(f"\nMögliche Messwert-Tabellen: {meter_tables}")
        
        # Beispieldaten aus relevanten Tabellen anzeigen
        for table in meter_tables:
            print(f"\nBeispieldaten aus Tabelle '{table}':")
            sample_query = f"SELECT * FROM {table} LIMIT 5"
            sample_command = f"mysql -h {DOCKER_CONTAINER_NAME} -u steve -p8ucmNQWZNsx6MOv4f6w5XQ -D stevedb --skip-ssl -e \"{sample_query}\" -B -N"
            
            sample_result = subprocess.run(sample_command, shell=True, capture_output=True, text=True)
            if sample_result.returncode == 0:
                print(f"  {sample_result.stdout}")
            else:
                print(f"  Fehler beim Abrufen der Beispieldaten: {sample_result.stderr}")
                
    except Exception as e:
        print(f"Fehler bei der Datenbankerkundung: {e}")

def get_effective_end_time(transaction_id):
    """
    Ermittelt den Zeitpunkt, an dem der Ladevorgang effektiv geendet hat,
    indem die Änderungsrate der Energiezählerwerte analysiert wird.
    """
    print(f"Ermittle effektive Endzeit für Transaktion {transaction_id}...")
    
    # SQL-Abfrage für die Tabelle connector_meter_value, die tatsächlich existiert
    sql_query = f"""
        SELECT value_timestamp, value 
        FROM connector_meter_value 
        WHERE transaction_pk = {transaction_id} 
        AND measurand = 'Energy.Active.Import.Register'
        AND unit = 'Wh'
        ORDER BY value_timestamp ASC
    """
    
    command = f"mysql -h {DOCKER_CONTAINER_NAME} -u steve -p8ucmNQWZNsx6MOv4f6w5XQ -D stevedb --skip-ssl -e \"{sql_query}\" -B -N"
    
    try:
        # Führe den MySQL-Befehl aus und erfasse den Output und die Fehlermeldung
        result = subprocess.run(command, shell=True, capture_output=True, text=True)
        
        if result.returncode != 0:
            print(f"MySQL-Fehler: {result.stderr}")
            return None
        
        # Energiemesswerte einlesen
        energy_readings = []
        for line in result.stdout.strip().split('\n'):
            if not line:  # Leere Zeilen überspringen
                continue
            parts = line.split('\t')
            if len(parts) >= 2:
                timestamp, energy = parts[0], parts[1]
                try:
                    energy_value = float(energy)
                    energy_readings.append((timestamp, energy_value))
                except ValueError:
                    print(f"Warnung: Konnte Energiewert nicht parsen: {energy}")
        
        if not energy_readings:
            print(f"Keine Energiemesswerte für Transaktion {transaction_id} gefunden")
            return None
            
        if len(energy_readings) < 2:
            print(f"Zu wenige Messwerte für Transaktion {transaction_id} gefunden")
            return None
            
        # Leistungswerte aus den Energiewerten berechnen (Änderung pro Zeiteinheit)
        power_data = []
        for i in range(1, len(energy_readings)):
            timestamp1, energy1 = energy_readings[i-1]
            timestamp2, energy2 = energy_readings[i]
            
            # Zeitdifferenz berechnen (in Sekunden)
            try:
                dt1 = datetime.strptime(timestamp1, '%Y-%m-%d %H:%M:%S.%f')
            except ValueError:
                dt1 = datetime.strptime(timestamp1, '%Y-%m-%d %H:%M:%S')
                
            try:
                dt2 = datetime.strptime(timestamp2, '%Y-%m-%d %H:%M:%S.%f')
            except ValueError:
                dt2 = datetime.strptime(timestamp2, '%Y-%m-%d %H:%M:%S')
                
            time_diff_seconds = (dt2 - dt1).total_seconds()
            if time_diff_seconds <= 0:
                continue  # Überspringen, falls Zeitstempel nicht chronologisch sind
                
            # Energiedifferenz und Leistung berechnen
            energy_diff_wh = energy2 - energy1
            power_watts = (energy_diff_wh / time_diff_seconds) * 3600  # Watt = (Wh / Sekunden) * 3600
            
            # Speichern von Zeitstempel und berechneter Leistung
            power_data.append((timestamp2, dt2, power_watts))
        
        if not power_data:
            print(f"Keine Leistungsdaten für Transaktion {transaction_id} berechnet")
            return None
            
        # Schwellwert für minimale relevante Ladeleistung (50W)
        min_power_threshold = 50.0  # Watt
        
        # Den letzten Zeitpunkt finden, an dem die berechnete Leistung über dem Schwellenwert lag
        last_charging_timestamp = None
        last_charging_dt = None
        
        for timestamp, dt, power in reversed(power_data):
            if power > min_power_threshold:
                last_charging_timestamp = timestamp
                last_charging_dt = dt
                print(f"Letzte messbare Ladeleistung: {power:.2f}W bei {timestamp}")
                break
        
        if last_charging_timestamp:
            return last_charging_dt
        else:
            print(f"Keine Leistungswerte > {min_power_threshold}W für Transaktion {transaction_id} gefunden")
            return None
            
    except Exception as e:
        print(f"Fehler beim Abrufen der Energiemesswerte: {e}")
        return None

def save_to_csv(transactions):
    filename = os.path.join(OUTPUT_DIR, f'transactions_{today.strftime("%Y_%m")}.csv')
    print(f"Saving transactions to CSV file {filename}...")
    with open(filename, mode='w', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['Transaction ID', 'OCPP ID Tag', 'Start Date/Time', 'Start Value', 'Stop Date/Time', 'Stop Value', 'Stop Reason'])
        for transaction in transactions:
            writer.writerow(transaction)
    print(f"Saved transactions to {filename}.")
    return filename

def split_transactions_by_car(transactions):
    print("Splitting transactions by car...")
    car_transactions = {car: [] for car in CARDS.values()}
    for transaction in transactions:
        id_tag = transaction[1]
        car = CARDS.get(id_tag, 'Unknown')
        car_transactions[car].append(transaction)
    for car, trans in car_transactions.items():
        print(f"{car}: {len(trans)} transactions")
    return car_transactions

def convert_to_kw(transactions):
    print("Converting transaction values to kW...")
    for transaction in transactions:
        start_value = float(transaction[3]) if transaction[3] != 'NULL' else 0.0
        stop_value = float(transaction[5]) if transaction[5] != 'NULL' else 0.0
        transaction[3] = round(start_value / 1000, 2)  # Convert Wh to kWh and round to 2 decimal places
        transaction[5] = round(stop_value / 1000, 2)  # Convert Wh to kWh and round to 2 decimal places
    return transactions

def calculate_charged_kwh(transactions):
    print("Calculating charged kWh for each transaction...")
    for transaction in transactions:
        start_value = float(transaction[3]) * 1000  # Convert kWh back to Wh for calculation
        stop_value = float(transaction[5]) * 1000   # Convert kWh back to Wh for calculation
        charged_kwh = max(0, round((stop_value - start_value) / 1000, 2))  # Calculate charged kWh and round to 2 decimal places, ensure it's not negative
        transaction.append(charged_kwh)
    return transactions

def convert_to_berlin_time(utc_time_str):
    if utc_time_str in ('NULL', None):
        berlin_time = datetime.now(pytz.timezone('Europe/Berlin'))
        return berlin_time.strftime('%d.%m.%Y %H:%M:%S')
    utc_time = datetime.strptime(utc_time_str, '%Y-%m-%d %H:%M:%S.%f')
    utc_time = utc_time.replace(tzinfo=timezone.utc)
    berlin_time = utc_time.astimezone(pytz.timezone('Europe/Berlin'))
    return berlin_time.strftime('%d.%m.%Y %H:%M:%S')

def convert_times_to_berlin(transactions):
    print("Converting times to Berlin time and format...")
    for transaction in transactions:
        transaction[2] = convert_to_berlin_time(transaction[2])  # Start Date/Time
        transaction[4] = convert_to_berlin_time(transaction[4])  # Stop Date/Time
    return transactions

def convert_csv_to_excel(csv_filename):
    print(f"Converting {csv_filename} to Excel format...")
    excel_filename = csv_filename.replace('.csv', '.xlsx')
    df = pd.read_csv(csv_filename)
    df.to_excel(excel_filename, index=False)
    print(f"Saved Excel file {excel_filename}.")
    return excel_filename

def get_prices_from_csv():
    """Liest die Strompreisdaten aus der CSV-Datei"""
    csv_path = "/price_csv/electricity_prices.csv"
    prices = []
    
    print(f"Lese Strompreise aus CSV-Datei: {csv_path}")
    if not os.path.exists(csv_path):
        print(f"WARNUNG: Preisdatei {csv_path} existiert nicht!")
        return prices
    
    try:
        with open(csv_path, 'r') as file:
            reader = csv.reader(file)
            next(reader)  # Überspringen der Kopfzeile
            
            for row in reader:
                if len(row) < 2:
                    continue
                
                try:
                    timestamp_str = row[0]
                    price_str = row[1]
                    
                    if price_str.lower() == 'unavailable':
                        continue
                    
                    timestamp = datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S')
                    price = float(price_str)
                    
                    prices.append({
                        'timestamp': timestamp,
                        'price': price
                    })
                except ValueError as e:
                    print(f"Fehler beim Parsen einer Zeile: {row}, Fehler: {str(e)}")
        
        print(f"Erfolgreich {len(prices)} Preiseinträge aus CSV geladen.")
    except Exception as e:
        print(f"Fehler beim Lesen der Preisdatei: {str(e)}")
    
    return prices

def find_hourly_price(prices, timestamp):
    """Findet den Strompreis für eine bestimmte Stunde"""
    # Konvertieren des übergebenen Zeitstempels in ein standardisiertes Format
    if isinstance(timestamp, str):
        try:
            # Versuchen, das deutsche Format zu parsen
            timestamp = datetime.strptime(timestamp, '%d.%m.%Y %H:%M:%S')
        except ValueError:
            try:
                # Falls das nicht klappt, versuchen wir ein anderes Format
                timestamp = datetime.strptime(timestamp, '%Y-%m-%d %H:%M:%S')
            except ValueError:
                print(f"Warnung: Konnte Zeitstempel nicht parsen: {timestamp}, verwende aktuelles Datum/Uhrzeit")
                timestamp = datetime.now()
    
    # Stunde des Zeitstempels extrahieren
    hour_start = timestamp.replace(minute=0, second=0, microsecond=0)
    
    # Suchen nach dem genau passenden Stunden-Preis
    exact_match = next((p for p in prices if p['timestamp'].replace(minute=0, second=0, microsecond=0) == hour_start), None)
    
    if exact_match:
        print(f"Exakter Preis gefunden für {timestamp.strftime('%Y-%m-%d %H:%M:%S')}: {exact_match['price']} EUR/kWh")
        return exact_match['price']
    
    # Wenn kein exakter Treffer, den nächstgelegenen Zeitpunkt suchen
    print(f"Kein exakter Preis für {timestamp.strftime('%Y-%m-%d %H:%M:%S')} gefunden, suche nächstgelegenen Zeitpunkt...")
    
    if not prices:
        print("Keine Preisdaten verfügbar, verwende Standardpreis 0.3 EUR/kWh")
        return 0.3
    
    # Sortieren nach zeitlichem Abstand
    sorted_prices = sorted(prices, key=lambda p: abs((p['timestamp'] - timestamp).total_seconds()))
    closest_price = sorted_prices[0]
    
    time_diff_hours = abs((closest_price['timestamp'] - timestamp).total_seconds()) / 3600
    print(f"Nächstgelegener Preis gefunden: {closest_price['price']} EUR/kWh vom {closest_price['timestamp'].strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Zeitlicher Abstand: {time_diff_hours:.2f} Stunden")
    
    return closest_price['price']

def get_average_price_for_month(prices, year, month):
    """Berechnet den Durchschnittspreis für einen spezifischen Monat"""
    start_date = datetime(year, month, 1)
    if month == 12:
        end_date = datetime(year + 1, 1, 1) - timedelta(days=1)
    else:
        end_date = datetime(year, month + 1, 1) - timedelta(days=1)
    
    end_date = datetime(end_date.year, end_date.month, end_date.day, 23, 59, 59)
    
    print(f"Suche nach Preisen im Zeitraum: {start_date.strftime('%Y-%m-%d')} bis {end_date.strftime('%Y-%m-%d')}")
    
    # Filtern der Preise für den angegebenen Monat
    month_prices = [p['price'] for p in prices if start_date <= p['timestamp'] <= end_date]
    
    # Wenn keine Preise gefunden wurden, Fallback auf alle vorhandenen Daten
    if not month_prices:
        print(f"Keine Preisdaten für {year}-{month:02d} gefunden, verwende die gesamten verfügbaren Preisdaten...")
        month_prices = [p['price'] for p in prices]
        
        if not month_prices:
            print("Keine Preisdaten in der CSV-Datei gefunden! Verwende Standard-Durchschnittspreis 0.3 EUR/kWh")
            return 0.3
    
    avg_price = sum(month_prices) / len(month_prices) if month_prices else 0.3
    print(f"Durchschnittspreis für {year}-{month:02d}: {avg_price:.4f} EUR/kWh (basierend auf {len(month_prices)} Datenpunkten)")
    
    # Dieser Durchschnittspreis wird nur als Fallback verwendet, wenn keine stündlichen Preise verfügbar sind
    return avg_price

def get_weighted_average_price(prices, start_time, end_time):
    """
    Berechnet den zeitgewichteten Durchschnittspreis zwischen Start- und Endzeit.
    """
    if isinstance(start_time, str):
        try:
            start_time = datetime.strptime(start_time, '%d.%m.%Y %H:%M:%S')
        except ValueError:
            try:
                start_time = datetime.strptime(start_time, '%Y-%m-%d %H:%M:%S')
            except ValueError:
                start_time = datetime.now()
    
    if isinstance(end_time, str):
        try:
            end_time = datetime.strptime(end_time, '%d.%m.%Y %H:%M:%S')
        except ValueError:
            try:
                end_time = datetime.strptime(end_time, '%Y-%m-%d %H:%M:%S')
            except ValueError:
                end_time = datetime.now()
    
    # Wenn Endzeit vor oder gleich Startzeit, verwende einen einzelnen Preis
    if end_time <= start_time:
        return find_hourly_price(prices, start_time)
    
    # Alle relevanten Stunden zwischen Start und Ende ermitteln
    current_hour = start_time.replace(minute=0, second=0, microsecond=0)
    end_hour = end_time.replace(minute=0, second=0, microsecond=0)
    
    total_duration = (end_time - start_time).total_seconds()
    weighted_sum = 0
    
    # Erste Teilstunde behandeln
    first_hour_end = current_hour + timedelta(hours=1)
    first_hour_duration = min((first_hour_end - start_time).total_seconds(), total_duration)
    first_hour_price = find_hourly_price(prices, start_time)
    weighted_sum += first_hour_price * first_hour_duration
    
    # Volle Stunden dazwischen behandeln
    current_hour = first_hour_end
    while current_hour < end_hour:
        hour_price = find_hourly_price(prices, current_hour)
        weighted_sum += hour_price * 3600  # 3600 Sekunden pro Stunde
        current_hour += timedelta(hours=1)
    
    # Letzte Teilstunde behandeln, falls nötig
    if current_hour == end_hour and end_time > end_hour:
        last_hour_duration = (end_time - end_hour).total_seconds()
        last_hour_price = find_hourly_price(prices, end_hour)
        weighted_sum += last_hour_price * last_hour_duration
    
    # Gewichteten Durchschnitt berechnen
    weighted_avg = weighted_sum / total_duration if total_duration > 0 else find_hourly_price(prices, start_time)
    
    print(f"Gewichteter Durchschnittspreis zwischen {start_time} und {end_time}: {weighted_avg:.4f} EUR/kWh")
    return weighted_avg

def calculate_charging_costs(transactions, price_per_kwh=None):
    """Berechnet die Kosten für jede Transaktion basierend auf gewichtetem Durchschnittspreis während der Ladezeit"""
    print("Berechne Ladekosten für jede Transaktion mit zeitgewichteten Durchschnittspreisen...")
    
    # Preisdaten einmalig laden
    prices = get_prices_from_csv()
    
    # Nur wenn keine stündlichen Preise verfügbar sind, verwenden wir den Durchschnittspreis
    avg_price = None
    if not prices:
        print("Keine stündlichen Preise verfügbar, verwende übergebenen Durchschnittspreis")
        avg_price = price_per_kwh if price_per_kwh else 0.3
    
    for transaction in transactions:
        charged_kwh = transaction[7]  # Geladene kWh
        start_time = transaction[2]   # Start-Zeitstempel
        
        # Effektive Endzeit verwenden, falls vorhanden, sonst Stop-Zeit
        effective_end_time = transaction[8] if len(transaction) > 8 else transaction[4]
        
        # Verwendung des zeitgewichteten Durchschnittspreises basierend auf der effektiven Ladezeit
        if not avg_price:
            weighted_price = get_weighted_average_price(prices, start_time, effective_end_time)
            transaction.append(max(0, round(charged_kwh * weighted_price, 2)))  # Kosten
            transaction.append(weighted_price)  # Preis pro kWh für diese Transaktion
        else:
            # Fallback auf Durchschnittspreis, wenn keine stündlichen Preise verfügbar sind
            transaction.append(max(0, round(charged_kwh * avg_price, 2)))  # Kosten
            transaction.append(avg_price)  # Preis pro kWh
    
    return transactions

def get_average_electricity_price(year=None, month=None):
    """Diese Funktion liefert nur noch den Durchschnittspreis als Fallback"""
    print("Ermittle durchschnittlichen Strompreis aus lokaler CSV-Datei als Fallback...")
    try:
        prices = get_prices_from_csv()
        if year and month:
            average_price = get_average_price_for_month(prices, year, month)
        else:
            average_price = get_average_price_for_month(prices, today.year, today.month)
        print(f"Durchschnittlicher Strompreis (Fallback): {average_price:.4f} EUR/kWh")
        return average_price
    except Exception as e:
        print(f"Unerwarteter Fehler bei der Preisermittlung: {e}")
        return 0.3
        
def enrich_transactions_with_effective_data(transactions):
    """Fügt effektive Endzeit und Ladedauer zu den Transaktionen hinzu"""
    print("Füge effektive Endzeit und Ladedauer zu Transaktionen hinzu...")
    
    for transaction in transactions:
        transaction_id = transaction[0]
        effective_end = get_effective_end_time(transaction_id)
        
        if effective_end:
            # Effektive Endzeit zu den Transaktionsdaten hinzufügen
            berlin_effective_end = effective_end.replace(tzinfo=timezone.utc)
            berlin_effective_end = berlin_effective_end.astimezone(pytz.timezone('Europe/Berlin'))
            transaction.append(berlin_effective_end.strftime('%d.%m.%Y %H:%M:%S'))
            
            # Effektive Ladedauer in Minuten berechnen
            try:
                start_time = datetime.strptime(transaction[2], '%d.%m.%Y %H:%M:%S')
                start_time = pytz.timezone('Europe/Berlin').localize(start_time)
                duration_minutes = (berlin_effective_end - start_time).total_seconds() / 60
                transaction.append(round(duration_minutes, 0))
            except ValueError:
                print(f"Fehler beim Parsen der Startzeit für Transaktion {transaction_id}")
                transaction.append(0)
        else:
            # Wenn keine effektive Endzeit gefunden, verwende die Stop-Zeit
            transaction.append(transaction[4])  # Stop-Zeitstempel verwenden
            
            # Dauer mit Stop-Zeitstempel berechnen
            try:
                start_time = datetime.strptime(transaction[2], '%d.%m.%Y %H:%M:%S')
                stop_time = datetime.strptime(transaction[4], '%d.%m.%Y %H:%M:%S')
                start_time = pytz.timezone('Europe/Berlin').localize(start_time)
                stop_time = pytz.timezone('Europe/Berlin').localize(stop_time)
                duration_minutes = (stop_time - start_time).total_seconds() / 60
                transaction.append(round(duration_minutes, 0))
            except ValueError as e:
                print(f"Fehler beim Berechnen der Dauer für Transaktion {transaction_id}: {e}")
                transaction.append(0)
    
    return transactions

class PDFReport(FPDF):
    def __init__(self, billing_month=''):
        super().__init__()
        self.billing_month = billing_month

    def header(self):
        # Erweiterte Überschrift mit Monat und Jahr direkt in der Kopfzeile
        self.set_font('Arial', 'B', 10)
        title = 'Charging Report'
        if self.billing_month:
            title += f' - {self.billing_month}'
        self.cell(0, 10, title, 0, 1, 'C')
        # Tibber-Logo hinzufügen
        logo_path = os.path.join(os.path.dirname(__file__), 'tibber_logo.png')
        if os.path.exists(logo_path):
            self.image(logo_path, 10, 8, 33)  # Logo oben links platzieren

    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', 'I', 8)
        self.cell(0, 10, f'Page {self.page_no()}', 0, 0, 'C')

    def add_audit_trail(self, tibber_url, year, month):
        # Leeren Bereich für Audit-Trail (wir benutzen dies nicht mehr aktiv)
        pass

    def transaction_table(self, header, data):
        # Konsistente Tabelle mit einheitlichem Design
        self.set_font('Arial', 'B', 8)
        
        # Tabelle auf der Seite zentrieren
        table_width = 190  # Seitenbreite abzüglich Rändern (einheitlicher Wert)
        margin_left = (self.w - table_width) / 2
        self.set_x(margin_left)
        
        # Optimierte Spaltenbreiten für bessere Balance und Lesbarkeit
        col_widths = [10, 45, 45, 20, 22, 24, 24]  # Angepasste Spaltenbreiten
        
        # Tabellenkopf mit einheitlichem Blau
        self.set_fill_color(51, 102, 204)  # Dunkleres Blau für besseren Kontrast
        self.set_text_color(255, 255, 255)  # Weißer Text für den Header
        
        # Tabellenkopf erstellen
        for col, width in zip(header, col_widths):
            self.cell(width, 8, col.strip(), 1, 0, 'C', True)
        self.ln()
        
        # Tabelleninhalt mit alternierendem Farbschema
        self.set_fill_color(240, 248, 255)  # Hellblau für gerade Zeilen
        self.set_text_color(0, 0, 0)  # Schwarzer Text für den Inhalt
        self.set_font('Arial', '', 8)
        
        # Zellenausrichtung je nach Spaltentyp
        alignments = ['C', 'C', 'C', 'R', 'R', 'R', 'R']  # Konsistente Ausrichtung
        
        for i, row in enumerate(data):
            # Abwechselnde Zeilenfarben (Zebrastreifen-Effekt)
            fill = i % 2 == 0
            
            # Setze X-Position für die Zeile zurück
            self.set_x(margin_left)
            
            # Maximale Zellenhöhe dieser Zeile berechnen
            max_height = 6  # Einheitliche Zellenhöhe
            
            for j, (item, width, align) in enumerate(zip(row, col_widths, alignments)):
                text = str(item).strip()
                
                # Rechtsbündige Ausrichtung für numerische Werte mit etwas Abstand
                if align == 'R':
                    text = '  ' + text  # Abstand für rechtsbündigen Text
                
                # Zelle mit alternierender Hintergrundfarbe
                self.cell(width, max_height, text, 1, 0, align, fill)
            
            self.ln()
        
        # Zusätzlichen Abstand nach der Tabelle einfügen
        self.ln(5)

def generate_pdf_report(car, transactions, total_cost, billing_month, year, month, price_details):
    # PDFReport mit billing_month initialisieren
    pdf = PDFReport(billing_month)
    pdf.add_page()
    
    # Die doppelte Überschrift entfernen - sie steht jetzt bereits in der Kopfzeile
    # Direkt mit den Infoboxen beginnen
    
    # Tabellenlayout für die Informationsboxen - höher positioniert
    margin_left = 10
    table_width = pdf.w - 2 * margin_left
    col_width = table_width / 2
    row_height = 6
    
    # Positionierung noch höher auf der Seite (von 25 auf 20), da wir eine Zeile weniger haben
    pdf.set_xy(margin_left, 20)
    
    # ----- Erste Zeile: Information Headers -----
    pdf.set_font('Arial', 'B', 9)
    pdf.set_fill_color(240, 240, 240)
    pdf.cell(col_width, row_height, "Employee Information", 1, 0, 'L', True)
    pdf.cell(col_width, row_height, "Charging Station Details", 1, 1, 'L', True)
    
    # ----- Zweite Zeile: Information Inhalte mit ausgeglichener Höhe -----
    pdf.set_font('Arial', '', 8)
    name_info = ("Chantal Schneider-Reifert" if car == 'Mercedes EQB - DHL' else "Jens Schneider")
    
    # Definiere Inhalte für alle Boxen
    employee_content = f"Name: {name_info}\nAddress: Knütgenstr.12, 53721 Siegburg\n\n\n"  # 4 Zeilen durch Leerzeilen
    station_content = "Model: VESTEL EVC04\nSerial Number: 7000227621000297\n" \
                      f"Energy Meter: MID-certified (EU_EDR_CB12009170)\n" \
                      f"Compliance: 2014/32/EU (MID)"  # 4 Zeilen
    
    vehicle_content = f"Model: {car}\nLicense Plate: {CAR_LICENSE_PLATES.get(car, 'Unknown')}\n\n"  # 3 Zeilen durch Leerzeile
    billing_content = f"Billing Period: {billing_month}\n" \
                      f"Tibber Home ID: {HOME_ID}\n" \
                      f"Report Date: {today.strftime('%d.%m.%Y')}"  # 3 Zeilen
    
    # Linke Box Inhalt - Employee (mit Leerzeilen aufgefüllt)
    pdf.set_x(margin_left)
    employee_y_start = pdf.get_y()
    pdf.multi_cell(col_width, 5, employee_content, 'LRB', 'L')
    
    # Rechte Box Inhalt - Charging Station
    pdf.set_xy(margin_left + col_width, employee_y_start)
    pdf.multi_cell(col_width, 5, station_content, 'LRB', 'L')
    
    # Abstand zwischen den Tabellenblöcken
    pdf.ln(5)
    
    # ----- Zweite Tabelle: Headers -----
    pdf.set_x(margin_left)
    pdf.set_font('Arial', 'B', 9)
    pdf.cell(col_width, row_height, "Vehicle Details", 1, 0, 'L', True)
    pdf.cell(col_width, row_height, "Billing Information", 1, 1, 'L', True)
    
    # ----- Zweite Tabelle: Inhalte mit ausgeglichener Höhe -----
    pdf.set_font('Arial', '', 8)
    
    # Linke Box - Vehicle Details (mit Leerzeilen aufgefüllt)
    pdf.set_x(margin_left)
    vehicle_y_start = pdf.get_y()
    pdf.multi_cell(col_width, 5, vehicle_content, 'LRB', 'L')
    
    # Rechte Box - Billing Information
    pdf.set_xy(margin_left + col_width, vehicle_y_start)
    pdf.multi_cell(col_width, 5, billing_content, 'LRB', 'L')
    
    # Abstand vor der Transaktions-Tabelle
    pdf.ln(8)  # Reduzierter Abstand, da die Boxen höher sind
    
    # Überschrift für die Tabelle mit konsistenter Formatierung
    pdf.set_font('Arial', 'B', 10)
    pdf.set_fill_color(220, 220, 220)  # Konsistenter Hintergrund
    pdf.cell(0, 8, 'Charging Sessions', 1, 1, 'C', True)
    
    # Verbesserte Spaltenüberschriften
    header = ['ID', 'Start Time', 'Effective End', 'Duration', 'kWh', 'EUR', 'EUR/kWh']
    
    # Verbesserte Datenaufbereitung mit vollständigem Datum
    data = []
    for transaction in transactions:
        # Datum und Uhrzeit formatieren
        start_date, start_time = transaction[2].split(' ')
        end_date, end_time = transaction[8].split(' ')
        
        # Vollständiges Datum (mit Jahr) und einheitliche Formatierung
        start_formatted = f"{start_date} - {start_time}"
        end_formatted = f"{end_date} - {end_time}"
        
        row = [
            transaction[0],                # TID
            start_formatted,               # Vollständiges Datum + Startzeit
            end_formatted,                 # Vollständiges Datum + Effektive Endzeit
            f"{int(transaction[9])} min",  # Effektive Dauer in Minuten
            f"{transaction[7]:.2f}",       # Geladene kWh mit 2 Dezimalstellen
            f"{transaction[10]:.2f}",      # Kosten mit 2 Dezimalstellen
            f"{transaction[11]:.4f}"       # Preis/kWh mit 4 Dezimalstellen
        ]
        data.append(row)
    
    # Tabelle erstellen
    pdf.transaction_table(header, data)
    
    # Legende mit konsistentem Styling
    pdf.set_font('Arial', 'I', 7)
    pdf.set_fill_color(245, 245, 245)  # Konsistenter Hintergrund
    pdf.multi_cell(0, 4, "Effective End: Time of last measurable charging power (>50W)\n"
                         "Duration: Effective charging time (from Start to Effective End)\n"
                         "EUR/kWh: Time-weighted average price during the effective charging period", 1, 'L', True)
    
    # Berechnung der Gesamt-kWh
    total_kwh = sum(transaction[7] for transaction in transactions)
    
    # Gesamtkosten und Gesamt-kWh mit konsistentem Design
    pdf.ln(8)
    pdf.set_font('Arial', 'B', 12)
    pdf.set_fill_color(51, 102, 204)  # Konsistentes Blau
    pdf.set_text_color(255, 255, 255)  # Weißer Text
    
    # Aufgeteilte Zellen für Total kWh und Total Cost
    half_width = (pdf.w - 2 * margin_left) / 2
    pdf.set_x(margin_left)
    pdf.cell(half_width, 10, f'Total Energy: {total_kwh:.2f} kWh', 1, 0, 'C', True)
    pdf.cell(half_width, 10, f'Total Cost: {total_cost:.2f} EUR', 1, 1, 'C', True)
    
    # Kleinere Zusatzinfo unter den Gesamtkosten
    start_date = transactions[0][2] if transactions else ""
    end_date = transactions[-1][4] if transactions else ""
    pdf.set_text_color(0, 0, 0)
    pdf.set_font('Arial', '', 8)
    pdf.cell(0, 6, f'Billing period: from {start_date} to {end_date}', 0, 1, 'C')
    
    # Berechnung des Durchschnittspreises
    avg_price = total_cost / total_kwh if total_kwh > 0 else 0
    pdf.set_font('Arial', 'I', 8)
    pdf.cell(0, 6, f'Average price: {avg_price:.4f} EUR/kWh', 0, 1, 'C')
    
    export_date = today.strftime("%Y%m%d")
    pdf_filename = os.path.join(OUTPUT_DIR, f'report_{car}_{today.strftime("%Y_%m")}_{export_date}.pdf')
    pdf.output(pdf_filename)
    print(f'Saved PDF report for {car} to {pdf_filename}')

def save_car_transactions_to_csv(car_transactions, billing_month, year, month, price_details):
    export_date = today.strftime("%Y%m%d")
    for car, transactions in car_transactions.items():
        total_cost = sum(transaction[10] for transaction in transactions if len(transaction) > 10)
        # Berechne auch die Gesamt-kWh für CSV-Export
        total_kwh = sum(transaction[7] for transaction in transactions)
        filename = os.path.join(OUTPUT_DIR, f'transactions_{car}_{today.strftime("%Y_%m")}_{export_date}.csv')
        print(f"Saving transactions for {car} to CSV file {filename}...")
        with open(filename, mode='w', newline='') as file:
            writer = csv.writer(file)
            # Aktualisierte Spaltenüberschriften mit effektiver Endzeit und Ladedauer
            writer.writerow(['Transaction ID', 'OCPP ID Tag', 'Start Date/Time', 'Start Value (kWh)', 
                           'Stop Date/Time', 'Stop Value (kWh)', 'Stop Reason', 'Charged kWh', 
                           'Effective End Date/Time', 'Effective Duration (min)', 'Cost (EUR)', 'Price per kWh (EUR)'])
            for transaction in transactions:
                writer.writerow(transaction)
            writer.writerow([])
            writer.writerow(['Total kWh', '', '', '', '', '', '', total_kwh, '', '', '', ''])
            writer.writerow(['Total Cost', '', '', '', '', '', '', '', '', '', total_cost, ''])
        print(f"Saved transactions for {car} to {filename}.")
        convert_csv_to_excel(filename)
        generate_pdf_report(car, transactions, total_cost, billing_month, year, month, price_details)  # Generate PDF report

def main():
    print("Starting report generation...")
    if not os.path.exists(OUTPUT_DIR):
        print(f"Creating output directory {OUTPUT_DIR}...")
        os.makedirs(OUTPUT_DIR, exist_ok=True)
    else:
        print(f"Output directory {OUTPUT_DIR} already exists.")
    
    # Datenbank-Schema erkunden, um die richtigen Tabellen zu identifizieren
    explore_database_schema()
    
    year = int(sys.argv[1]) if len(sys.argv) > 1 else today.year
    month = int(sys.argv[2]) if len(sys.argv) > 2 else today.month
    billing_month = datetime(year, month, 1).strftime('%B %Y')
    
    transactions = fetch_all_transactions()
    
    if year and month:
        transactions = [t for t in transactions if datetime.strptime(t[2], '%Y-%m-%d %H:%M:%S.%f').year == year and datetime.strptime(t[2], '%Y-%m-%d %H:%M:%S.%f').month == month]
        if not transactions:
            print(f"No transactions found for {year}-{month:02d}.")
            return

    transactions = convert_to_kw(transactions)
    transactions = calculate_charged_kwh(transactions)
    transactions = convert_times_to_berlin(transactions)
    
    # Füge effektive Endzeit und Ladedauer hinzu
    transactions = enrich_transactions_with_effective_data(transactions)
    
    # Berechne Kosten mit zeitgewichteten Durchschnittspreisen
    price_details = "Berechnet mit zeitgewichteten Durchschnittspreisen über die effektive Ladezeit"
    transactions = calculate_charging_costs(transactions)
    
    car_transactions = split_transactions_by_car(transactions)
    save_car_transactions_to_csv(car_transactions, billing_month, year, month, price_details)
    cleanup_old_reports(OUTPUT_DIR)
    print("Report generation completed.")

if __name__ == '__main__':
    main()

