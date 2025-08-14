FROM python:3.9-slim

WORKDIR /app

RUN apt-get update && apt-get install -y cron default-mysql-client && rm -rf /var/lib/apt/lists/*

COPY web-app/requirements.txt /app/
RUN pip install -r requirements.txt

COPY web-app/app.py /app/
#COPY report-app/report.py /app/
#Mount App Python script into the container via docker-compose.

CMD ["python", "app.py"]
