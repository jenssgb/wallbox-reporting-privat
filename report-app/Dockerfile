FROM python:3.9-slim

RUN apt-get update && apt-get install -y cron default-mysql-client && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY report-app/requirements.txt /app/
RUN pip install -r requirements.txt

COPY report-app/report.py /app/

COPY report-app/crontab /etc/cron.d/reporter-cron
RUN chmod 0644 /etc/cron.d/reporter-cron
RUN crontab /etc/cron.d/reporter-cron

# Add a command to check cron logs
#RUN mkdir -p /app/logs && touch /app/logs/cron.log /app/logs/cron_env.log

# Start cron in the foreground and tail the logs for debugging
#CMD cron && tail -f /app/logs/cron.log /app/logs/cron_env.log /app/logs/report_debug.log

# Starten ohne cron- Theoretisch wird der Container nicht mehr benötigt, da die report.py direkt ausgeführt wird aus dem web Container.
CMD ["tail", "-f", "/dev/null"]