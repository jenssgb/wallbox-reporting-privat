#!/usr/bin/env bash
#
# request_price_ha.sh — Stündliche Strompreise der letzten 10 Tage per REST abrufen
#
# Voraussetzung: jq installiert
#
# Ausführen:
#   chmod +x request_price_ha.sh
#   ./request_price_ha.sh

set -euo pipefail

# —— Home Assistant Basis-URL (ohne abschließenden Slash)
HA_URL="http://192.168.20.15:8123"

# —— Dein Long-Lived Access Token
HA_TOKEN="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiI5ODQ3YzcyMjQ0NWE0OTBmYjViNzljY2FmMzM2MTcyYiIsImlhdCI6MTc0NjcwMzUyMCwiZXhwIjoyMDYyMDYzNTIwfQ.dCGwpNZ8gcmFAwZaB9PMmlr2VSNfFn5Gb9t-V2ZwrZo"

# —— Sensor-Entity für die Statistik
SENSOR=${1:-"sensor.knutgenstr_12_strompreis"}  # Optional als Parameter übergeben

# —— Berechne Zeitraum: Letzte 10 Tage
END_DATE=$(date +"%Y-%m-%dT%H:%M:%S%z")  # Jetzt
START_DATE=$(date -d "10 days ago" +"%Y-%m-%dT%H:%M:%S%z")  # 10 Tage zurück

START="${START_DATE}"
END="${END_DATE}"

# —— Debug-Modus (auf "true" setzen für detaillierte Ausgaben)
DEBUG="true"

echo "Hole historische Daten (REST) für die letzten 10 Tage (${START} bis ${END})..."
echo "Sensor: ${SENSOR}"

# Temporäre Datei für die API-Antwort
TEMP_FILE=$(mktemp)
ERROR_LOG=$(mktemp)

# API-Ansatz 1: Direkte Abfrage des Sensor-Status
echo "Versuche direkten Zugriff auf den Sensor-Status..."
DIRECT_API="${HA_URL}/api/states/${SENSOR}"

if [ "${DEBUG}" = "true" ]; then
  echo "DEBUG: curl -v -H \"Authorization: Bearer ${HA_TOKEN:0:10}...\" \"${DIRECT_API}\""
fi

# Versuche den Sensor-Status direkt abzurufen
curl ${DEBUG:+-v} -s \
  -H "Authorization: Bearer ${HA_TOKEN}" \
  -H "Content-Type: application/json" \
  "${DIRECT_API}" > "${TEMP_FILE}" 2>${DEBUG:+${ERROR_LOG}}

# Prüfe, ob wir eine gültige Antwort haben
if jq empty "${TEMP_FILE}" 2>/dev/null && ! grep -q "404" "${TEMP_FILE}"; then
  echo "Sensor-Status erfolgreich abgerufen!"
  echo "Aktueller Wert: $(jq -r '.state' "${TEMP_FILE}")"
  echo "Attribute: $(jq -r '.attributes' "${TEMP_FILE}")"
  
  # Versuche historische Daten über verschiedene Methoden

  # Methode 1: Verwende die History API für historische Daten im empfohlenen Format
  echo ""
  echo "Versuche historische Daten über die History API abzurufen..."
  HISTORY_API="${HA_URL}/api/history/period/${START}"

  # URL-Parameter für die API-Anfrage
  QUERY_PARAMS="?end_time=${END}&filter_entity_id=${SENSOR}&minimal_response=false&significant_changes_only=false"

  if [ "${DEBUG}" = "true" ]; then
    echo "DEBUG: curl -v -H \"Authorization: Bearer ${HA_TOKEN:0:10}...\" \\"
    echo "  -H \"Content-Type: application/json\" \\"
    echo "  \"${HISTORY_API}${QUERY_PARAMS}\""
  fi

  curl ${DEBUG:+-v} -s \
    -H "Authorization: Bearer ${HA_TOKEN}" \
    -H "Content-Type: application/json" \
    "${HISTORY_API}${QUERY_PARAMS}" > "${TEMP_FILE}" 2>${DEBUG:+${ERROR_LOG}}

  if jq empty "${TEMP_FILE}" 2>/dev/null && jq '.[0] | length > 0' "${TEMP_FILE}" | grep -q "true"; then
    echo "Historische Daten erfolgreich abgerufen!"
    echo "Anzahl der Datenpunkte: $(jq '.[0] | length' "${TEMP_FILE}")"
    echo ""
    
    # Ausgabe gruppiert nach Stunden
    echo "Stündliche Strompreise der letzten 10 Tage:"
    echo "-----------------------------------------"
    
    # Extrahiere Datenpunkte und gruppiere sie nach Datum und Stunde
    jq -r '.[0][] | select(.state != "unavailable") | 
      (.last_updated + "," + .state)' "${TEMP_FILE}" | 
      awk -F, '{
        split($1, dt, "T");
        split(dt[2], time, ":");
        date_hour = dt[1] " " time[1] ":00";
        prices[date_hour] = $2;
      }
      END {
        for (dh in prices) {
          print dh "," prices[dh];
        }
      }' | sort | 
      awk -F, '{printf "%-16s %s EUR/kWh\n", $1, $2}'
    
    # Speichere historische Daten in JSON und CSV-Format
    echo ""
    echo "Speichere historische Daten in JSON und CSV-Format..."
    TODAY=$(date +"%Y%m%d")
    SAVE_JSON="/root/reporter-docker/tools/strompreis_letzte_10_tage_${TODAY}.json"
    SAVE_CSV="/root/reporter-docker/tools/strompreis_letzte_10_tage_${TODAY}.csv"
    
    # JSON speichern
    cp "${TEMP_FILE}" "${SAVE_JSON}"
    echo "JSON-Daten gespeichert in: ${SAVE_JSON}"
    
    # CSV erstellen und speichern mit Sortierung nach Datum/Stunde
    echo "Zeitpunkt,Preis_EUR_kWh" > "${SAVE_CSV}"
    jq -r '.[0][] | select(.state != "unavailable") | 
      (.last_updated + "," + .state)' "${TEMP_FILE}" | 
      awk -F, '{
        split($1, dt, "T");
        split(dt[2], time, ":");
        date_hour = dt[1] " " time[1] ":00";
        prices[date_hour] = $2;
      }
      END {
        for (dh in prices) {
          print dh "," prices[dh];
        }
      }' | sort >> "${SAVE_CSV}"
    
    echo "CSV-Daten gespeichert in: ${SAVE_CSV}"
    
    # Einfache Statistik ausgeben
    echo ""
    echo "Einfache Statistik über die historischen Daten:"
    MIN_PRICE=$(jq -r '.[0][] | select(.state != "unavailable") | .state' "${TEMP_FILE}" | sort -n | head -n1)
    MAX_PRICE=$(jq -r '.[0][] | select(.state != "unavailable") | .state' "${TEMP_FILE}" | sort -n | tail -n1)
    AVG_PRICE=$(jq -r '.[0][] | select(.state != "unavailable") | .state' "${TEMP_FILE}" | awk '{ sum += $1; count++ } END { if (count > 0) print sum/count; else print "N/A" }')
    echo "Niedrigster Preis: ${MIN_PRICE:-"N/A"} EUR/kWh"
    echo "Höchster Preis: ${MAX_PRICE:-"N/A"} EUR/kWh"
    echo "Durchschnittspreis: ${AVG_PRICE} EUR/kWh"
  else
    echo "Keine historischen Daten über die History API gefunden."
    
    # Methode 2: Versuche die Statistics API für aggregierte Daten
    echo ""
    echo "Versuche die Statistics API für aggregierte Daten..."
    STATISTICS_API="${HA_URL}/api/statistics"
    
    curl -s -G \
      -H "Authorization: Bearer ${HA_TOKEN}" \
      -H "Content-Type: application/json" \
      --data-urlencode "statistic_id=${SENSOR}" \
      --data-urlencode "start_time=${START}" \
      --data-urlencode "end_time=${END}" \
      "${STATISTICS_API}" > "${TEMP_FILE}"
      
    if jq empty "${TEMP_FILE}" 2>/dev/null && jq 'length > 0' "${TEMP_FILE}" | grep -q "true"; then
      echo "Statistische Daten erfolgreich abgerufen!"
      jq -r '.[] | "\(.start): Min: \(.min), Mittel: \(.mean), Max: \(.max) EUR/kWh"' "${TEMP_FILE}"
      
      # Speichern der statistischen Daten
      TODAY=$(date +"%Y%m%d")
      SAVE_STATS="/root/reporter-docker/tools/strompreis_statistik_${TODAY}.json"
      cp "${TEMP_FILE}" "${SAVE_STATS}"
      echo "Statistische Daten gespeichert in: ${SAVE_STATS}"
    else
      echo "Keine statistischen Daten gefunden."
    fi
  fi
else
  echo "Fehler beim direkten Zugriff auf den Sensor. Antwort:"
  cat "${TEMP_FILE}"
  
  # Check if the sensor exists by listing all sensors
  echo ""
  echo "Überprüfe, ob der Sensor überhaupt existiert..."
  curl -s \
    -H "Authorization: Bearer ${HA_TOKEN}" \
    -H "Content-Type: application/json" \
    "${HA_URL}/api/states" | jq -r ".[] | select(.entity_id == \"${SENSOR}\") | .entity_id" > "${TEMP_FILE}"
    
  if [ -s "${TEMP_FILE}" ]; then
    echo "Der Sensor '${SENSOR}' existiert, scheint aber keine statistischen Daten zu haben."
  else
    echo "Der Sensor '${SENSOR}' wurde im System nicht gefunden."
    echo "Verfügbare Sensoren, die 'strompreis' enthalten:"
    curl -s \
      -H "Authorization: Bearer ${HA_TOKEN}" \
      -H "Content-Type: application/json" \
      "${HA_URL}/api/states" | jq -r '.[] | select(.entity_id | contains("strompreis")) | .entity_id'
  fi
fi

# Ausgabe aller stündlichen Strompreise
echo ""
echo "Ausgabe aller stündlichen Strompreise:"
echo "--------------------------------"

# Temporäre Datei für alle Strompreise
PRICE_LIST=$(mktemp)

# Rufe alle Sensoren ab, die "strompreis" enthalten könnten - mit verbesserter Fehlerbehandlung
curl -s \
  -H "Authorization: Bearer ${HA_TOKEN}" \
  -H "Content-Type: application/json" \
  "${HA_URL}/api/states" > "${PRICE_LIST}"

# Prüfe, ob wir eine gültige JSON-Antwort haben
if jq empty "${PRICE_LIST}" 2>/dev/null; then
  echo "API-Anfrage erfolgreich. Suche nach Strompreis-Sensoren..."
  
  # Extrahiere Strompreis-Sensoren mit verbessertem JQ-Filter
  SENSORS_FILE=$(mktemp)
  jq -r '.[] | 
      select(.entity_id | contains("strompreis") or 
             .entity_id | contains("strom_preis") or 
             (.attributes.unit_of_measurement // "") == "EUR/kWh" or 
             (.attributes.unit_of_measurement // "") == "€/kWh") | 
      [.entity_id, .state, (.attributes.unit_of_measurement // "EUR/kWh"), .last_updated] | 
      join("|")' "${PRICE_LIST}" > "${SENSORS_FILE}"
  
  if [ -s "${SENSORS_FILE}" ]; then
    # Liste alle gefundenen Strompreise auf
    echo "Folgende aktuelle Strompreise wurden gefunden:"
    echo ""
    printf "%-40s | %-10s | %-10s | %s\n" "Sensor" "Preis" "Einheit" "Letzte Aktualisierung"
    echo "----------------------------------------------------------------------------------------------"
    while IFS="|" read -r entity_id price unit updated; do
      printf "%-40s | %-10s | %-10s | %s\n" "${entity_id}" "${price}" "${unit}" "${updated}"
    done < "${SENSORS_FILE}"
    
    # Versuche einen besseren Sensor zu finden, wenn der ursprüngliche nicht gefunden wurde
    if ! grep -q "${SENSOR}" "${SENSORS_FILE}" && [ -s "${SENSORS_FILE}" ]; then
      echo ""
      echo "Der Sensor '${SENSOR}' wurde nicht gefunden, aber es wurden andere Strompreissensoren entdeckt."
      echo "Verwenden Sie zum Beispiel: ./$(basename $0) $(head -n1 "${SENSORS_FILE}" | cut -d"|" -f1)"
    fi
    
    # Hole jetzt die stündlichen historischen Daten für alle gefundenen Stromsensoren
    echo ""
    echo "Stündliche Strompreise der letzten 10 Tage (für alle gefundenen Sensoren):"
    echo "-----------------------------------------------------------------------"
    
    while IFS="|" read -r entity_id price unit updated; do
      # Temporäre Datei für die historischen Daten dieses Sensors
      HISTORY_DATA=$(mktemp)
      
      echo "Sensor: ${entity_id}"
      # History API Abfrage für diesen Sensor mit verbessertem Error-Handling
      HISTORY_API="${HA_URL}/api/history/period/${START}?end_time=${END}&filter_entity_id=${entity_id}&minimal_response=false&significant_changes_only=false"
      
      curl -s \
        -H "Authorization: Bearer ${HA_TOKEN}" \
        -H "Content-Type: application/json" \
        "${HISTORY_API}" > "${HISTORY_DATA}"
      
      # Verbesserte Prüfung der API-Antwort
      if jq empty "${HISTORY_DATA}" 2>/dev/null; then
        # Prüfe, ob wir gültige Daten haben (Array mit mindestens einem Eintrag)
        if jq 'length > 0' "${HISTORY_DATA}" | grep -q "true" && \
           jq '.[0] | length > 0' "${HISTORY_DATA}" 2>/dev/null | grep -q "true"; then
          # Extrahiere Datenpunkte und gruppiere nach Stunden
          echo "Stündliche Preise:"
          printf "%-19s | %-10s\n" "Datum/Uhrzeit" "Preis (${unit})"
          echo "----------------------------------"
          jq -r '.[0][] | 
            select(.state != "unavailable" and .state != "unknown" and .state != "null") | 
            (.last_updated + "," + .state)' "${HISTORY_DATA}" 2>/dev/null | 
            awk -F, '{
              if ($1 && $2) {
                split($1, dt, "T");
                if (length(dt) > 1) {
                  split(dt[2], time, ":");
                  date_hour = dt[1] " " time[1] ":00";
                  if (date_hour in prices) {
                    if ($2 != prices[date_hour]) {
                      prices[date_hour] = $2;
                    }
                  } else {
                    prices[date_hour] = $2;
                  }
                }
              }
            }
            END {
              for (dh in prices) {
                print dh "," prices[dh];
              }
            }' | sort | 
            awk -F, '{printf "%-19s | %-10s\n", $1, $2}'
          echo ""
        else
          echo "Keine historischen Daten für diesen Sensor verfügbar."
          echo ""
        fi
      else
        echo "Fehler beim Abrufen der historischen Daten für ${entity_id}:"
        head -n 10 "${HISTORY_DATA}"
        echo ""
      fi
      
      rm -f "${HISTORY_DATA}"
    done < "${SENSORS_FILE}"
    
    rm -f "${SENSORS_FILE}"
  else
    echo "Es wurden keine Strompreis-Sensoren im System gefunden."
  fi
else
  echo "Fehler beim Abrufen der Sensoren. Antwort:"
  head -n 20 "${PRICE_LIST}"
fi

rm -f "${PRICE_LIST}"

# Temporäre Dateien löschen
rm -f "${TEMP_FILE}" "${ERROR_LOG}"
