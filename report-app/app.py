from flask import Flask, render_template, request
from datetime import datetime
import pandas as pd

app = Flask(__name__)

def generate_month_list(start_month, end_month):
    print(f"Generating month list from {start_month} to {end_month}...")
    start_date = datetime.strptime(start_month, '%B %Y')
    end_date = datetime.strptime(end_month, '%B %Y')
    month_list = []
    while start_date <= end_date:
        month_list.append(start_date.strftime('%B %Y'))
        start_date += pd.DateOffset(months=1)
    print(f"Generated month list: {month_list}")
    return month_list

@app.route('/')
def index():
    today = datetime.today()
    start_month = 'January 2020'  # Beispielstartmonat
    end_month = today.strftime('%B %Y')
    month_list = generate_month_list(start_month, end_month)
    return render_template('index.html', months=month_list)

@app.route('/generate_report', methods=['POST'])
def generate_report():
    selected_month = request.form['selected_month']
    # Hier können Sie den ausgewählten Monat verwenden, um den Bericht zu generieren
    print(f"Selected month: {selected_month}")
    # ...existing code to generate the report...
    return "Report generation started"

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
