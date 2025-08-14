#!/usr/bin/env python3
"""
request.py — Langzeit-Statistiken für März 2025 per Home Assistant WebSocket-API

Dieses Skript verbindet sich per WebSocket mit Home Assistant, führt die Authentifizierung korrekt durch und ruft dann über
den `recorder/statistics_during_period`-Endpunkt alle stündlichen Statistikdaten für März 2025 ab.

Voraussetzungen:
  • Python 3.7+
  • websockets (Install über: pip install websockets)
  • dotenv (Install über: pip install python-dotenv) - für sichere Token-Verwaltung
  • jq (falls JSON-Parsing in Bash gewünscht wird)

Usage:
  chmod +x request.py
  python3 request.py
"""
import asyncio
import json
import sys
import os
from websockets import connect
from pathlib import Path
from dotenv import load_dotenv

# Lade Umgebungsvariablen aus .env Datei (wenn vorhanden)
env_path = Path(__file__).parent.parent / '.env'
load_dotenv(dotenv_path=env_path)

# ===== Home Assistant WebSocket-Konfiguration =====
WS_URL = os.getenv('HA_WS_URL', "ws://192.168.20.15:8123/api/websocket")
HA_TOKEN = os.getenv('HA_TOKEN', 
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
    "eyJpc3MiOiJkN2I2ZDM0ZDVhMWM0YzhiYWJmNTFkYzlmMDU4NDQ5ZSIsImlhdCI6MTc0NjY5MDg4NSwi"
    "ZXhwIjoyMDYyMDUwODg1fQ.ixBqykM6M-gmPSHlkQH3754JVSTU4G3H42flrEQYE3s"
)
SENSOR = os.getenv('HA_SENSOR', "sensor.knutgenstr_12_strompreis")

# Zeitraum: ganzer März 2025
START = os.getenv('START_DATE', "2025-03-01T00:00:00+00:00")
END = os.getenv('END_DATE', "2025-04-01T00:00:00+00:00")

async def fetch_stats():
    try:
        async with connect(WS_URL) as ws:
            # 1) Server-Greeting abholen (auth_required)
            greeting = await ws.recv()
            obj = json.loads(greeting)
            if obj.get("type") != "auth_required":
                print(f"Unerwartete Antwort statt auth_required: {obj}", file=sys.stderr)
                return
            
            # 2) Authentifizieren
            await ws.send(json.dumps({"type": "auth", "access_token": HA_TOKEN}))
            auth_resp = await ws.recv()
            auth = json.loads(auth_resp)
            if auth.get("type") != "auth_ok":
                print(f"Authentifizierung fehlgeschlagen: {auth}", file=sys.stderr)
                return

            # 3) Statistik-Anfrage senden
            await ws.send(json.dumps({
                "id": 1,
                "type": "recorder/statistics_during_period",
                "statistic_id": SENSOR,
                "start_time": START,
                "end_time": END
            }))

            # 4) Antwort empfangen und ausgeben
            while True:
                message = await ws.recv()
                msg_obj = json.loads(message)
                if msg_obj.get("type") == "result" and msg_obj.get("id") == 1:
                    if not msg_obj.get("result"):
                        print("Keine Daten im angegebenen Zeitraum gefunden.", file=sys.stderr)
                    else:
                        for entry in msg_obj.get("result", []):
                            print(
                                f"{entry['start']}    mean: {entry['mean']} EUR/kWh    "
                                f"min: {entry['min']}    max: {entry['max']}"
                            )
                    break
    except Exception as e:
        print(f"Fehler bei der WebSocket-Kommunikation: {e}", file=sys.stderr)

if __name__ == "__main__":
    try:
        asyncio.run(fetch_stats())
    except KeyboardInterrupt:
        print("Abbruch durch Benutzer", file=sys.stderr)
    except Exception as e:
        print(f"Unerwarteter Fehler: {e}", file=sys.stderr)
