FROM python:3.9-slim

# Arbeitsverzeichnis erstellen
WORKDIR /app

# Abhängigkeiten installieren
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Arbeitsverzeichnis mounten
VOLUME ["/app"]

# Standardbefehl zum Ausführen des Skripts
CMD ["python", "tibber-app.py"]
