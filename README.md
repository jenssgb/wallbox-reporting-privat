# Reporter-Docker Projekt

Dieses Projekt dient der Generierung von Berichten basierend auf Daten, die aus der SteVe-Datenbank abgerufen werden. SteVe, abgeleitet von "Steckdosenverwaltung", ist eine Open-Source-Software, die 2013 an der RWTH Aachen entwickelt wurde. Sie dient der Verwaltung von Ladestationen für Elektrofahrzeuge und implementiert den Open Charge Point Protocol (OCPP) Standard in Java.

## Projektübersicht

Das Projekt besteht aus zwei Hauptkomponenten:
1. **report-app**: Diese Komponente enthält das Skript `report.py`, das die Daten aus der SteVe-Datenbank abruft, verarbeitet und Berichte in verschiedenen Formaten (CSV, Excel, PDF) generiert.
2. **web-app**: Diese Komponente stellt eine Flask-Webanwendung bereit, die es ermöglicht, die generierten Berichte herunterzuladen und neue Berichte zu erstellen.

## SteVe

SteVe ermöglicht die Administration von Ladepunkten, Nutzerdaten und RFID-Karten für die Authentifizierung. Sie unterstützt verschiedene OCPP-Versionen, darunter 1.2, 1.5 und 1.6, wobei alle Profile mit Ausnahme des "Smart Charging" implementiert sind. Die Software wird unter der GPL-Lizenz vertrieben und steht kostenlos zur Verfügung.

## Tibber

Tibber ist ein digitaler Stromanbieter, der es ermöglicht, den Stromverbrauch in Echtzeit zu überwachen und zu steuern. Tibber bietet eine API, über die aktuelle und historische Strompreise abgerufen werden können. In diesem Projekt wird die Tibber API verwendet, um den durchschnittlichen Strompreis für den aktuellen Monat zu berechnen, der dann zur Berechnung der Ladekosten verwendet wird.

## Installation und Ausführung

### Voraussetzungen

- Docker
- Docker Compose

### Schritte zur Ausführung

1. **Repository klonen**:
    ```bash
    git clone <repository-url>
    cd reporter-docker
    ```

2. **Docker-Container starten**:
    ```bash
    docker-compose up --build
    ```

3. **Zugriff auf die Webanwendung**:
    Öffnen Sie Ihren Browser und navigieren Sie zu `http://localhost:5001`, um auf die Webanwendung zuzugreifen.

## Verzeichnisstruktur

- `report-app/`: Enthält das Skript `report.py` und die Konfigurationsdatei `config.py`.
- `web-app/`: Enthält die Flask-Webanwendung `app.py`.
- `docker-compose.yml`: Docker Compose Datei zur Definition der Services.

## Nutzung

### Berichte generieren

1. Öffnen Sie die Webanwendung im Browser.
2. Klicken Sie auf "Bericht erstellen", um einen neuen Bericht zu generieren.
3. Die generierten Berichte werden in der Liste angezeigt und können heruntergeladen werden.

### Datenquellen

Die Daten für die Berichte werden aus der SteVe-Datenbank abgerufen. SteVe ist eine Open-Source-Software zur Verwaltung von Ladestationen für Elektrofahrzeuge und implementiert den OCPP-Standard.

## Lizenz

Dieses Projekt steht unter der GPL-Lizenz. Weitere Informationen finden Sie in der Lizenzdatei.
