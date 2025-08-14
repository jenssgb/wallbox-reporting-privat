#!/bin/bash

echo "Starte price-app-v3.py im stündlichen Modus..."

while true; do
    echo "$(date): Führe price-app-v3.py aus"
    python price-app-v3.py
    echo "$(date): Ausführung abgeschlossen, warte 1 Stunde bis zur nächsten Ausführung"
    sleep 3600  # 3600 Sekunden = 1 Stunde
    #sleep 30  # 30 Sekunden = TEST ONLY 
done
