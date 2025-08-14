# Dockerfile für die ha-price-app
FROM python:3.9-slim

# Berliner Zeitzone setzen
ENV TZ=Europe/Berlin
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

# Arbeitsverzeichnis setzen
WORKDIR /app

# Abhängigkeiten kopieren und installieren
COPY /ha-price-app/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Anwendungscode kopieren
COPY . .

# Skript ausführbar machen
COPY /ha-price-app/start.sh .
RUN chmod +x start.sh

# Standardbefehl zum Starten der Anwendung mit dem Start-Skript
CMD ["sh", "./start.sh"]