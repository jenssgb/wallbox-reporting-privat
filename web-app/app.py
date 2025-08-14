from flask import Flask, send_from_directory, request, redirect, url_for, render_template_string
import os
import subprocess
from datetime import datetime
import pytz
import re  # Hinzugefügt für Regex-Parsing der Dateinamen

app = Flask(__name__)
REPORTS_DIR = '/app/reports'

def parse_report_filename(filename):
    """Extrahiert wichtige Informationen aus dem Dateinamen für eine bessere Darstellung"""
    # Format: report_Mercedes EQB_2025_05_20250525.pdf
    info = {
        'filename': filename,
        'car': 'Unbekannt',
        'year': '',
        'month': '',
        'date': ''
    }
    
    try:
        # Musteranalyse für den Dateinamen (mit oder ohne Datumsstempel am Ende)
        pattern = r'report_([^_]+)_(\d{4})_(\d{2})(?:_(\d{8}))?'
        match = re.search(pattern, filename)
        
        if match:
            # Informationen aus dem Dateinamen extrahieren
            info['car'] = match.group(1).replace('_', ' ')  # Auto-Name
            info['year'] = match.group(2)  # Jahr
            info['month'] = match.group(3)  # Monat
            
            # Monatsnamen für verbesserte Anzeige
            month_names = {
                '01': 'Januar', '02': 'Februar', '03': 'März', '04': 'April',
                '05': 'Mai', '06': 'Juni', '07': 'Juli', '08': 'August',
                '09': 'September', '10': 'Oktober', '11': 'November', '12': 'Dezember'
            }
            
            month_name = month_names.get(info['month'], info['month'])
            
            # Erstelle eine benutzerfreundliche Beschreibung
            info['description'] = f"{info['car']} - {month_name} {info['year']}"
            
            # Erstellungsdatum als Tag.Monat.Jahr extrahieren, falls vorhanden
            if match.group(4):
                creation_date = match.group(4)
                if len(creation_date) == 8:  # Format JJJJMMTT
                    day = creation_date[6:8]
                    month = creation_date[4:6]
                    year = creation_date[0:4]
                    info['date'] = f"{day}.{month}.{year}"
    except Exception as e:
        print(f"Fehler beim Parsen des Dateinamens {filename}: {e}")
        
    return info

@app.route('/')
def index():
    berlin_tz = pytz.timezone('Europe/Berlin')
    files = [f for f in os.listdir(REPORTS_DIR) if (f.startswith('report_') or f.endswith('.csv') or f.endswith('.xlsx')) and not f.endswith('.pdf')]
    pdf_files = [f for f in os.listdir(REPORTS_DIR) if f.endswith('.pdf')]
    
    # Erweitern Sie die Dateiinformationen mit geparsten Details
    file_info = [(file, datetime.fromtimestamp(os.path.getctime(os.path.join(REPORTS_DIR, file)), berlin_tz).strftime('%Y-%m-%d %H:%M:%S')) for file in files]
    
    # Erweiterte Informationen für PDF-Dateien
    pdf_file_info = []
    for file in pdf_files:
        ctime = datetime.fromtimestamp(os.path.getctime(os.path.join(REPORTS_DIR, file)), berlin_tz).strftime('%Y-%m-%d %H:%M:%S')
        file_details = parse_report_filename(file)
        pdf_file_info.append((file, ctime, file_details))
    
    # Sortiere nach Erstellungszeit - neueste zuerst
    latest_pdf_files = sorted(pdf_file_info, key=lambda x: x[1], reverse=True)[:4]
    current_year = datetime.now().year
    current_month = datetime.now().strftime('%m')
    
    return render_template_string('''
        <!DOCTYPE html>
        <html lang="de">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Ladebericht Generator</title>
            <!-- Bootstrap CSS -->
            <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0-alpha1/dist/css/bootstrap.min.css" rel="stylesheet">
            <!-- Font Awesome für Icons -->
            <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0-beta3/css/all.min.css">
            <style>
                body {{
                    background-color: #f8f9fa;
                    padding-top: 20px;
                }}
                .container {{
                    background-color: white;
                    border-radius: 10px;
                    padding: 25px;
                    box-shadow: 0 0 15px rgba(0,0,0,0.1);
                }}
                h1, h2, h3 {{
                    color: #0d6efd;
                    margin-bottom: 20px;
                }}
                .header-section {{
                    border-bottom: 1px solid #e9ecef;
                    margin-bottom: 30px;
                    padding-bottom: 20px;
                }}
                .card {{
                    margin-bottom: 20px;
                    transition: transform 0.3s;
                    box-shadow: 0 4px 6px rgba(0,0,0,0.1);
                }}
                .card:hover {{
                    transform: translateY(-5px);
                }}
                .card-header {{
                    background-color: #0d6efd;
                    color: white;
                    font-weight: bold;
                }}
                .list-group-item {{
                    border-left: none;
                    border-right: none;
                }}
                .list-group-item:first-child {{
                    border-top: none;
                }}
                .latest-reports {{
                    margin-bottom: 30px;
                }}
                .btn-primary {{
                    background-color: #0d6efd;
                    border-color: #0d6efd;
                }}
                .btn-primary:hover {{
                    background-color: #0b5ed7;
                    border-color: #0b5ed7;
                }}
                .form-section {{
                    background-color: #f1f8ff;
                    padding: 20px;
                    border-radius: 8px;
                    margin-bottom: 30px;
                }}
                .footer {{
                    text-align: center;
                    margin-top: 30px;
                    color: #6c757d;
                    font-size: 0.9em;
                }}
                .badge {{
                    font-size: 0.8em;
                }}
                .file-icon {{
                    margin-right: 8px;
                }}
                .report-title {{
                    font-size: 1.1rem;
                    font-weight: 500;
                }}
                .report-details {{
                    color: #6c757d;
                    font-size: 0.85rem;
                }}
                .report-date {{
                    color: #0d6efd;
                    font-size: 0.8rem;
                }}
                .car-label {{
                    display: inline-block;
                    padding: 0.25rem 0.5rem;
                    margin-bottom: 0.5rem;
                    font-weight: 500;
                    border-radius: 0.25rem;
                }}
                .mercedes-label {{
                    background-color: #e4f1ff;
                    color: #0066cc;
                }}
                .vw-label {{
                    background-color: #e6f7e6;
                    color: #006400;
                }}
                .badge-month {{
                    background-color: #f0f2f5;
                    color: #495057;
                    font-size: 0.75rem;
                    padding: 0.3em 0.5em;
                    border-radius: 0.25rem;
                }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header-section">
                    <h1 class="text-center"><i class="fas fa-bolt"></i> Wallbox Ladebericht Generator</h1>
                    <p class="text-center text-muted">Erstellen und verwalten Sie Ihre Ladeberichte für Elektrofahrzeuge</p>
                </div>
                
                <!-- Formular zum Generieren neuer Berichte -->
                <div class="form-section">
                    <h3><i class="fas fa-file-alt"></i> Neuen Bericht erstellen</h3>
                    <form action="/generate" method="post" class="row g-3 align-items-end">
                        <div class="col-md-4">
                            <label for="year" class="form-label">Jahr</label>
                            <input type="text" id="year" name="year" value="{year}" class="form-control">
                        </div>
                        <div class="col-md-4">
                            <label for="month" class="form-label">Monat</label>
                            <select id="month" name="month" class="form-select">
                                <option value="01" {selected_01}>Januar</option>
                                <option value="02" {selected_02}>Februar</option>
                                <option value="03" {selected_03}>März</option>
                                <option value="04" {selected_04}>April</option>
                                <option value="05" {selected_05}>Mai</option>
                                <option value="06" {selected_06}>Juni</option>
                                <option value="07" {selected_07}>Juli</option>
                                <option value="08" {selected_08}>August</option>
                                <option value="09" {selected_09}>September</option>
                                <option value="10" {selected_10}>Oktober</option>
                                <option value="11" {selected_11}>November</option>
                                <option value="12" {selected_12}>Dezember</option>
                            </select>
                        </div>
                        <div class="col-md-4">
                            <button type="submit" class="btn btn-primary w-100">
                                <i class="fas fa-sync-alt"></i> Bericht erstellen
                            </button>
                        </div>
                    </form>
                </div>
                
                <!-- Neueste PDF Berichte mit besserem Informationsgehalt -->
                <div class="latest-reports">
                    <h3><i class="fas fa-star"></i> Neueste PDF Berichte</h3>
                    <div class="row">
                        {latest_pdf_cards}
                    </div>
                </div>
                
                <!-- Alle PDF Berichte in einer Tabelle mit verbesserten Informationen -->
                <div class="card">
                    <div class="card-header">
                        <i class="fas fa-file-pdf"></i> Alle PDF Berichte
                    </div>
                    <div class="table-responsive">
                        <table class="table table-hover mb-0">
                            <thead>
                                <tr>
                                    <th scope="col" width="20%">Fahrzeug</th>
                                    <th scope="col" width="15%">Zeitraum</th>
                                    <th scope="col" width="25%">Dateiname</th>
                                    <th scope="col" width="25%">Erstellt am</th>
                                    <th scope="col" width="15%">Aktionen</th>
                                </tr>
                            </thead>
                            <tbody>
                                {pdf_table_rows}
                            </tbody>
                        </table>
                    </div>
                </div>
                
                <!-- Andere Dateien -->
                <div class="card mt-4">
                    <div class="card-header">
                        <i class="fas fa-file"></i> Weitere Dateien (CSV, Excel)
                    </div>
                    <div class="table-responsive">
                        <table class="table table-hover mb-0">
                            <thead>
                                <tr>
                                    <th scope="col" style="width: 60%">Dateiname</th>
                                    <th scope="col">Erstellt am</th>
                                    <th scope="col">Aktionen</th>
                                </tr>
                            </thead>
                            <tbody>
                                {other_files_rows}
                            </tbody>
                        </table>
                    </div>
                </div>
                
                <div class="footer">
                    <p>© {year} Wallbox Report Generator - Erstellt mit <i class="fas fa-heart text-danger"></i></p>
                </div>
            </div>
            
            <!-- Bootstrap JS -->
            <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0-alpha1/dist/js/bootstrap.bundle.min.js"></script>
        </body>
        </html>
    '''.format(
        year=current_year,
        # Dynamisch den aktuellen Monat vorauswählen
        selected_01="selected" if current_month == "01" else "",
        selected_02="selected" if current_month == "02" else "",
        selected_03="selected" if current_month == "03" else "",
        selected_04="selected" if current_month == "04" else "",
        selected_05="selected" if current_month == "05" else "",
        selected_06="selected" if current_month == "06" else "",
        selected_07="selected" if current_month == "07" else "",
        selected_08="selected" if current_month == "08" else "",
        selected_09="selected" if current_month == "09" else "",
        selected_10="selected" if current_month == "10" else "",
        selected_11="selected" if current_month == "11" else "",
        selected_12="selected" if current_month == "12" else "",
        # Neueste PDFs als Karten anzeigen mit verbesserten Informationen
        latest_pdf_cards=''.join([
            f'''
            <div class="col-md-6 col-lg-3 mb-4">
                <div class="card h-100">
                    <div class="card-header py-2 text-white" style="background-color: #0d6efd;">
                        <span class="badge bg-light text-dark">{file_details['date'] if file_details['date'] else 'Report'}</span>
                    </div>
                    <div class="card-body pb-2">
                        <div class="mb-2">
                            <span class="car-label {'mercedes-label' if 'Mercedes' in file_details['car'] else 'vw-label' if 'ID' in file_details['car'] else ''}">
                                <i class="fas fa-car mr-1"></i> {file_details['car']}
                            </span>
                        </div>
                        <p class="report-details mb-1">
                            <span class="badge-month">{file_details['month']}/{file_details['year']}</span>
                        </p>
                        <p class="card-text text-muted small">
                            <i class="far fa-clock"></i> Erstellt: {ctime.split()[0]} um {ctime.split()[1]}
                        </p>
                    </div>
                    <div class="card-footer bg-transparent">
                        <a href="/download/{file}" class="btn btn-sm btn-outline-primary w-100">
                            <i class="fas fa-download"></i> Herunterladen
                        </a>
                    </div>
                </div>
            </div>
            ''' for file, ctime, file_details in latest_pdf_files
        ]),
        
        # PDF-Dateien als Tabelle anzeigen mit mehr Informationen
        pdf_table_rows=''.join([
            f'''
            <tr>
                <td>
                    <span class="car-label {'mercedes-label' if 'Mercedes' in file_details['car'] else 'vw-label' if 'ID' in file_details['car'] else ''}">
                        {file_details['car']}
                    </span>
                </td>
                <td>
                    <span class="badge-month">{file_details['month']}/{file_details['year']}</span>
                </td>
                <td>
                    <div class="text-truncate" title="{file}">
                        <i class="fas fa-file-pdf text-danger file-icon"></i>
                        <small>{file}</small>
                    </div>
                </td>
                <td>{ctime}</td>
                <td><a href="/download/{file}" class="btn btn-sm btn-outline-primary">
                    <i class="fas fa-download"></i> Herunterladen
                </a></td>
            </tr>
            ''' for file, ctime, file_details in sorted(pdf_file_info, key=lambda x: x[1], reverse=True)
        ]),
        
        # Andere Dateien als Tabelle anzeigen
        other_files_rows=''.join([
            f'''
            <tr>
                <td>
                    <i class="{"fas fa-file-excel text-success" if file.endswith(".xlsx") else "fas fa-file-csv text-primary"} file-icon"></i>{file}
                </td>
                <td>{ctime}</td>
                <td><a href="/download/{file}" class="btn btn-sm btn-outline-primary"><i class="fas fa-download"></i> Herunterladen</a></td>
            </tr>
            ''' for file, ctime in sorted(file_info, key=lambda x: x[1], reverse=True)
        ])
    ))

@app.route('/download/<filename>')
def download(filename):
    return send_from_directory(REPORTS_DIR, filename)

@app.route('/generate', methods=['POST'])
def generate():
    year = request.form.get('year')
    month = request.form.get('month')
    if year and month:
        subprocess.run(['python3', 'report.py', year, month])  # Übergabe von Jahr und Monat
    else:
        subprocess.run(['python3', 'report.py'])
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001)
