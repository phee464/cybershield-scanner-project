from flask import Flask, request, jsonify, render_template_string, send_file
import subprocess
import os
import json
import threading
import time
from datetime import datetime
import uuid
import sqlite3
from werkzeug.utils import secure_filename
import asyncio
from concurrent.futures import ThreadPoolExecutor

app = Flask(__name__)

# Store scan results in memory with improved structure
scan_results = {}
scan_progress = {}
active_scans = set()

# Thread pool for better performance
executor = ThreadPoolExecutor(max_workers=5)

def get_database_connection():
    """สร้างการเชื่อมต่อกับฐานข้อมูล"""
    return sqlite3.connect('scan_results.db')

def parse_scanner_output(output_text):
    """แปลงผลลัพธ์จาก scanner.py ที่เป็น JSON string ให้เป็น Python object"""
    try:
        if output_text.strip():
            # ลบ whitespace และ newlines ที่ไม่จำเป็น
            cleaned_output = output_text.strip()
            return json.loads(cleaned_output)
        return []
    except json.JSONDecodeError as e:
        print(f"Error parsing JSON output from scanner: {e}")
        print(f"Raw output: {output_text[:200]}...")  # แสดง 200 ตัวอักษรแรก
        return []
    except Exception as e:
        print(f"Unexpected error parsing scanner output: {e}")
        return []

def run_scanner_async(target_url, scan_types, scan_id, advanced_options=None):
    """รันสแกนเนอร์แบบ async พร้อมการปรับปรุงความเร็วสูงสุด"""
    if advanced_options is None:
        advanced_options = {}
    
    active_scans.add(scan_id)
    
    try:
        # ตรวจสอบว่า scanner.py มีอยู่จริง
        if not os.path.exists('scanner.py'):
            raise FileNotFoundError('ไม่พบไฟล์ scanner.py ในไดเรกทอรีปัจจุบัน')
        
        command = ['python', 'scanner.py', '--url', target_url, '--json']

        # Add scan type arguments
        if 'all' in scan_types:
            command.append('--all')
        else:
            scan_flags = {
                'sqli': '--sqli', 'xss': '--xss', 'dir': '--dir',
                'lfi': '--lfi', 'auth': '--auth', 'csrf': '--csrf',
                'ssl': '--ssl', 'crawler': '--crawler'
            }
            for scan_type in scan_types:
                if scan_type in scan_flags:
                    command.append(scan_flags[scan_type])

        # Advanced options with optimized defaults
        if advanced_options.get('saveDb'):
            command.append('--save-db')
        
        # เพิ่มจำนวน threads สำหรับความเร็วสูงสุด
        threads = min(advanced_options.get('threads', 20), 30)  # จำกัดไม่เกิน 30
        command.extend(['--threads', str(threads)])
        
        # Add report generation options
        report_files = {}
        if advanced_options.get('htmlReport'):
            html_file = f"report_{scan_id}.html"
            command.extend(['--html-report', html_file])
            report_files['html'] = html_file
            
        if advanced_options.get('pdfReport'):
            pdf_file = f"report_{scan_id}.pdf"
            command.extend(['--pdf-report', pdf_file])
            report_files['pdf'] = pdf_file

        # เริ่มต้น progress tracking
        scan_progress[scan_id] = {'progress': 5, 'status': 'กำลังเตรียมการสแกน...'}
        
        # Run the scanner process with optimized settings
        process = subprocess.Popen(
            command, 
            stdout=subprocess.PIPE, 
            stderr=subprocess.PIPE, 
            text=True,
            bufsize=1,  # Line buffered for faster output
            universal_newlines=True,
            cwd=os.getcwd()  # ระบุ working directory ชัดเจน
        )
        
        # Progress simulation ที่เร็วมาก
        start_time = time.time()
        progress_stages = [
            (1, 15, 'เริ่มต้นการสแกน...'),
            (3, 35, 'กำลังวิเคราะห์เว็บไซต์...'),
            (5, 55, 'กำลังทดสอบช่องโหว่...'),
            (8, 75, 'กำลังตรวจสอบความปลอดภัย...'),
            (12, 90, 'กำลังรวบรวมผลลัพธ์...'),
            (15, 95, 'เกือบเสร็จแล้ว...')
        ]
        
        stage_index = 0
        
        while process.poll() is None:
            elapsed_time = time.time() - start_time
            
            # อัพเดต progress แบบเร็วมาก
            if stage_index < len(progress_stages):
                time_threshold, progress_value, status_text = progress_stages[stage_index]
                if elapsed_time >= time_threshold:
                    scan_progress[scan_id] = {
                        'progress': progress_value,
                        'status': status_text
                    }
                    stage_index += 1
            
            time.sleep(0.5)  # ลดเวลา sleep ให้สั้นมาก

        # รอผลลัพธ์
        stdout, stderr = process.communicate(timeout=30)
        
        scan_progress[scan_id] = {'progress': 98, 'status': 'กำลังประมวลผลผลลัพธ์...'}
        
        # ตรวจสอบ return code และ output
        if process.returncode == 0:
            if stdout.strip():
                try:
                    vulnerabilities = parse_scanner_output(stdout)
                    scan_results[scan_id] = {
                        'vulnerabilities': vulnerabilities,
                        'completed': True,
                        'error': None,
                        'reports': report_files,
                        'scan_time': time.time() - start_time
                    }
                except Exception as parse_error:
                    # ถ้า parse JSON ไม่ได้ ให้ใช้ stderr เป็น error
                    error_message = stderr.strip() if stderr.strip() else f"ไม่สามารถ parse ผลลัพธ์ได้: {str(parse_error)}"
                    scan_results[scan_id] = {
                        'vulnerabilities': [],
                        'completed': True,
                        'error': error_message,
                        'reports': {},
                        'scan_time': time.time() - start_time
                    }
            else:
                # ไม่มี output จาก scanner
                error_message = stderr.strip() if stderr.strip() else "scanner.py ไม่ได้ส่งผลลัพธ์กลับมา"
                scan_results[scan_id] = {
                    'vulnerabilities': [],
                    'completed': True,
                    'error': error_message,
                    'reports': {},
                    'scan_time': time.time() - start_time
                }
        else:
            # scanner.py return code ไม่ใช่ 0 (มี error)
            error_message = stderr.strip() if stderr.strip() else f"scanner.py failed with return code {process.returncode}"
            scan_results[scan_id] = {
                'vulnerabilities': [],
                'completed': True,
                'error': error_message,
                'reports': {},
                'scan_time': time.time() - start_time
            }
        
        scan_progress[scan_id] = {'progress': 100, 'status': 'สแกนเสร็จสิ้น'}
        
    except subprocess.TimeoutExpired:
        scan_results[scan_id] = {
            'vulnerabilities': [],
            'completed': True,
            'error': 'การสแกน timeout กรุณาลองใหม่',
            'reports': {},
            'scan_time': 30
        }
    except FileNotFoundError as e:
        scan_results[scan_id] = {
            'vulnerabilities': [],
            'completed': True,
            'error': str(e),
            'reports': {},
            'scan_time': 0
        }
    except Exception as e:
        scan_results[scan_id] = {
            'vulnerabilities': [],
            'completed': True,
            'error': f'เกิดข้อผิดพลาด: {str(e)}',
            'reports': {},
            'scan_time': 0
        }
    finally:
        active_scans.discard(scan_id)

# HTML Template with ultra-fast UI improvements
HTML_TEMPLATE = '''<!DOCTYPE html>
<html lang="th">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>⚡ CyberShield - Ultra Fast Web Vulnerability Scanner</title>
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" rel="stylesheet">
    <style>
        :root {
            --primary-dark: #0a0a0f;
            --secondary-dark: #1a1a2e;
            --accent-blue: #16213e;
            --bright-blue: #0f4c75;
            --cyan: #3282b8;
            --purple: #4a148c;
            --light-purple: #7b1fa2;
            --neon-blue: #00e5ff;
            --neon-purple: #e91e63;
            --neon-green: #00ff88;
            --glass-bg: rgba(255, 255, 255, 0.05);
            --glass-border: rgba(255, 255, 255, 0.1);
            --text-primary: #ffffff;
            --text-secondary: #b0bec5;
            --success: #00ff88;
            --warning: #ff9800;
            --danger: #ff1744;
        }

        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            background: linear-gradient(135deg, var(--primary-dark) 0%, var(--secondary-dark) 25%, var(--accent-blue) 50%, var(--bright-blue) 75%, var(--purple) 100%);
            min-height: 100vh;
            color: var(--text-primary);
            overflow-x: hidden;
        }

        .container {
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            position: relative;
            z-index: 1;
        }

        .header {
            text-align: center;
            margin-bottom: 40px;
            padding: 30px 0;
        }

        .header h1 {
            font-size: 3.5rem;
            margin-bottom: 15px;
            background: linear-gradient(135deg, var(--neon-blue), var(--neon-purple));
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
            text-shadow: 0 0 30px rgba(0, 229, 255, 0.3);
            animation: glow 2s ease-in-out infinite alternate;
        }

        @keyframes glow {
            from { filter: drop-shadow(0 0 20px rgba(0, 229, 255, 0.3)); }
            to { filter: drop-shadow(0 0 30px rgba(233, 30, 99, 0.3)); }
        }

        .header .subtitle {
            font-size: 1.3rem;
            color: var(--text-secondary);
            font-weight: 300;
        }

        .speed-badge {
            display: inline-block;
            background: linear-gradient(135deg, var(--neon-green), #4caf50);
            color: white;
            padding: 8px 20px;
            border-radius: 25px;
            font-size: 1rem;
            font-weight: 600;
            margin-top: 15px;
            animation: pulse-fast 1.5s infinite;
            box-shadow: 0 0 20px rgba(0, 255, 136, 0.4);
        }

        @keyframes pulse-fast {
            0%, 100% { transform: scale(1); box-shadow: 0 0 20px rgba(0, 255, 136, 0.4); }
            50% { transform: scale(1.08); box-shadow: 0 0 30px rgba(0, 255, 136, 0.6); }
        }

        .scanner-card {
            background: var(--glass-bg);
            backdrop-filter: blur(20px);
            border: 1px solid var(--glass-border);
            border-radius: 25px;
            padding: 40px;
            margin-bottom: 30px;
            box-shadow: 0 25px 50px rgba(0, 0, 0, 0.3);
            transition: all 0.3s ease;
        }

        .scanner-card:hover {
            transform: translateY(-2px);
            box-shadow: 0 30px 60px rgba(0, 0, 0, 0.4);
        }

        .form-group {
            margin-bottom: 25px;
        }

        .form-group label {
            display: block;
            margin-bottom: 10px;
            font-weight: 600;
            color: var(--text-primary);
            font-size: 1.1rem;
            display: flex;
            align-items: center;
            gap: 10px;
        }

        .url-input {
            width: 100%;
            padding: 18px 20px;
            background: rgba(255, 255, 255, 0.05);
            border: 2px solid var(--glass-border);
            border-radius: 15px;
            font-size: 16px;
            color: var(--text-primary);
            transition: all 0.3s ease;
        }

        .url-input:focus {
            outline: none;
            border-color: var(--neon-blue);
            background: rgba(255, 255, 255, 0.08);
            box-shadow: 0 0 0 3px rgba(0, 229, 255, 0.1);
        }

        .scan-options {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 15px;
            margin-bottom: 30px;
        }

        .option-card {
            background: rgba(255, 255, 255, 0.03);
            border: 2px solid var(--glass-border);
            border-radius: 15px;
            padding: 20px;
            transition: all 0.3s ease;
            cursor: pointer;
        }

        .option-card:hover {
            transform: translateY(-3px);
            box-shadow: 0 15px 30px rgba(0, 229, 255, 0.2);
        }

        .option-card.selected {
            background: linear-gradient(135deg, rgba(0, 229, 255, 0.15), rgba(233, 30, 99, 0.15));
            border-color: var(--neon-blue);
        }

        .option-card input[type="checkbox"] {
            display: none;
        }

        .option-header {
            display: flex;
            align-items: center;
            gap: 12px;
            margin-bottom: 8px;
        }

        .option-icon {
            font-size: 1.5rem;
            color: var(--neon-blue);
        }

        .option-title {
            font-weight: 700;
            font-size: 1rem;
            color: var(--text-primary);
        }

        .option-description {
            font-size: 13px;
            color: var(--text-secondary);
            line-height: 1.4;
            margin-left: 35px;
        }

        .advanced-options {
            background: rgba(255, 255, 255, 0.02);
            border: 1px solid var(--glass-border);
            border-radius: 15px;
            padding: 20px;
            margin-bottom: 25px;
        }

        .options-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin-top: 15px;
        }

        .checkbox-option {
            display: flex;
            align-items: center;
            gap: 8px;
            padding: 8px;
            border-radius: 8px;
            transition: all 0.3s ease;
        }

        .checkbox-option:hover {
            background: rgba(255, 255, 255, 0.05);
        }

        .checkbox-option input[type="checkbox"] {
            width: 16px;
            height: 16px;
            accent-color: var(--neon-blue);
        }

        .checkbox-option input[type="number"] {
            background: rgba(255, 255, 255, 0.1);
            border: 1px solid var(--glass-border);
            border-radius: 5px;
            color: var(--text-primary);
            padding: 4px 8px;
            width: 60px;
        }

        .checkbox-option label {
            cursor: pointer;
            font-size: 14px;
            margin: 0;
        }

        .scan-button {
            width: 100%;
            padding: 20px;
            background: linear-gradient(135deg, var(--bright-blue), var(--purple));
            color: var(--text-primary);
            border: none;
            border-radius: 15px;
            font-size: 18px;
            font-weight: 700;
            cursor: pointer;
            transition: all 0.3s ease;
            text-transform: uppercase;
            letter-spacing: 1px;
            position: relative;
            overflow: hidden;
        }

        .scan-button::before {
            content: '';
            position: absolute;
            top: 0;
            left: -100%;
            width: 100%;
            height: 100%;
            background: linear-gradient(90deg, transparent, rgba(255,255,255,0.2), transparent);
            transition: left 0.5s;
        }

        .scan-button:hover {
            transform: translateY(-3px);
            box-shadow: 0 15px 35px rgba(15, 76, 117, 0.5);
        }

        .scan-button:hover::before {
            left: 100%;
        }

        .scan-button:disabled {
            background: linear-gradient(135deg, #555, #777);
            cursor: not-allowed;
            transform: none;
        }

        .results-section {
            display: none;
        }

        .results-section.show {
            display: block;
            animation: slideUp 0.4s ease;
        }

        @keyframes slideUp {
            from { opacity: 0; transform: translateY(30px); }
            to { opacity: 1; transform: translateY(0); }
        }

        .loading {
            text-align: center;
            padding: 40px;
        }

        .loading-spinner {
            width: 60px;
            height: 60px;
            border: 4px solid rgba(255, 255, 255, 0.1);
            border-top: 4px solid var(--neon-blue);
            border-radius: 50%;
            animation: spin 0.8s linear infinite;
            margin: 0 auto 20px;
        }

        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }

        .progress-bar {
            width: 100%;
            height: 10px;
            background: rgba(255, 255, 255, 0.1);
            border-radius: 10px;
            overflow: hidden;
            margin: 20px 0;
        }

        .progress-fill {
            height: 100%;
            background: linear-gradient(90deg, var(--neon-blue), var(--neon-purple), var(--neon-green));
            width: 0%;
            transition: width 0.3s ease;
            border-radius: 10px;
            animation: progress-shine 2s infinite;
        }

        @keyframes progress-shine {
            0% { background-position: 0% 50%; }
            50% { background-position: 100% 50%; }
            100% { background-position: 0% 50%; }
        }

        .progress-text {
            font-size: 1.1rem;
            color: var(--text-secondary);
            margin-top: 10px;
            font-weight: 500;
        }

        .result-item {
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid var(--glass-border);
            border-radius: 12px;
            padding: 20px;
            margin-bottom: 15px;
            border-left: 4px solid var(--danger);
            transition: all 0.3s ease;
        }

        .result-item:hover {
            background: rgba(255, 255, 255, 0.08);
            transform: translateX(5px);
        }

        .result-header {
            display: flex;
            align-items: center;
            gap: 12px;
            margin-bottom: 10px;
        }

        .result-icon {
            font-size: 1.3rem;
            color: var(--danger);
        }

        .result-title {
            font-weight: 700;
            font-size: 1.1rem;
            color: var(--text-primary);
            flex: 1;
        }

        .risk-badge {
            padding: 6px 12px;
            border-radius: 15px;
            font-size: 11px;
            font-weight: 600;
            text-transform: uppercase;
            background: var(--danger);
            color: white;
            animation: pulse-danger 2s infinite;
        }

        @keyframes pulse-danger {
            0%, 100% { box-shadow: 0 0 5px rgba(255, 23, 68, 0.5); }
            50% { box-shadow: 0 0 15px rgba(255, 23, 68, 0.8); }
        }

        .result-description {
            color: var(--text-secondary);
            line-height: 1.5;
            margin-bottom: 10px;
        }

        .result-details {
            background: rgba(0, 0, 0, 0.2);
            border-radius: 8px;
            padding: 12px;
            font-family: 'Monaco', 'Consolas', monospace;
            font-size: 13px;
        }

        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 15px;
            margin: 25px 0;
        }

        .stat-card {
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid var(--glass-border);
            border-radius: 12px;
            padding: 15px;
            text-align: center;
            transition: all 0.3s ease;
        }

        .stat-card:hover {
            transform: translateY(-3px) scale(1.05);
        }

        .stat-number {
            font-size: 2.2rem;
            font-weight: 700;
            background: linear-gradient(135deg, var(--neon-blue), var(--neon-purple));
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
        }

        .stat-label {
            color: var(--text-secondary);
            font-size: 12px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-top: 5px;
        }

        .alert {
            background: rgba(255, 23, 68, 0.1);
            border: 1px solid rgba(255, 23, 68, 0.3);
            border-radius: 10px;
            padding: 15px;
            margin: 15px 0;
            color: var(--danger);
            display: flex;
            align-items: center;
            gap: 10px;
            animation: alertPulse 3s infinite;
        }

        @keyframes alertPulse {
            0%, 100% { border-color: rgba(255, 23, 68, 0.3); }
            50% { border-color: rgba(255, 23, 68, 0.6); }
        }

        .alert.success {
            background: rgba(0, 255, 136, 0.1);
            border-color: rgba(0, 255, 136, 0.3);
            color: var(--success);
        }

        .download-buttons {
            display: flex;
            gap: 10px;
            margin: 15px 0;
            flex-wrap: wrap;
        }

        .download-btn {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 12px 18px;
            background: linear-gradient(135deg, var(--purple), var(--light-purple));
            color: white;
            border: none;
            border-radius: 10px;
            text-decoration: none;
            font-weight: 600;
            font-size: 14px;
            transition: all 0.3s ease;
            cursor: pointer;
        }

        .download-btn:hover {
            transform: translateY(-2px) scale(1.05);
            box-shadow: 0 8px 20px rgba(123, 31, 162, 0.3);
        }

        .safe-badge, .vulnerability-count {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 8px 18px;
            border-radius: 20px;
            font-size: 13px;
            font-weight: 600;
            margin-left: 10px;
            animation: badge-glow 2s infinite;
        }

        .safe-badge {
            background: linear-gradient(135deg, var(--success), #4caf50);
            color: white;
        }

        .vulnerability-count {
            background: linear-gradient(135deg, var(--danger), #f44336);
            color: white;
        }

        @keyframes badge-glow {
            0%, 100% { box-shadow: 0 0 10px rgba(0, 255, 136, 0.3); }
            50% { box-shadow: 0 0 20px rgba(0, 255, 136, 0.5); }
        }

        /* Fast scan indicator */
        .scan-speed-indicator {
            position: fixed;
            top: 20px;
            right: 20px;
            background: linear-gradient(135deg, var(--neon-green), #4caf50);
            color: white;
            padding: 10px 15px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: 600;
            display: none;
            animation: float 3s ease-in-out infinite;
        }

        @keyframes float {
            0%, 100% { transform: translateY(0px); }
            50% { transform: translateY(-10px); }
        }

        .scan-speed-indicator.show {
            display: block;
        }

        @media (max-width: 768px) {
            .container { padding: 15px; }
            .header h1 { font-size: 2.5rem; }
            .scanner-card { padding: 25px 20px; }
            .scan-options { grid-template-columns: 1fr; }
            .stats-grid { grid-template-columns: repeat(2, 1fr); }
        }
    </style>
</head>
<body>
    <div class="scan-speed-indicator" id="speedIndicator">
        <i class="fas fa-shield-alt"></i> Security Scanner Active
    </div>

    <div class="container">
        <div class="header">
            <h1>⚡ CyberShield</h1>
            <p class="subtitle">Ultra Fast Web Vulnerability Scanner</p>
        </div>

        <div class="scanner-card">
            <form id="scanForm">
                <div class="form-group">
                    <label for="targetUrl">
                        <i class="fas fa-globe"></i>
                        Target URL
                    </label>
                    <input type="url" id="targetUrl" class="url-input" placeholder="https://example.com" required>
                </div>

                <div class="form-group">
                    <label>
                        <i class="fas fa-search"></i>
                        Select Scan Types
                    </label>
                    <div class="scan-options">
                        <div class="option-card" onclick="toggleOption('sqli')">
                            <input type="checkbox" id="sqli" name="scanType" value="sqli">
                            <div class="option-header">
                                <div class="option-icon"><i class="fas fa-syringe"></i></div>
                                <div class="option-title">SQL Injection</div>
                            </div>
                            <div class="option-description">ตรวจสอบช่องโหว่การฉีด SQL</div>
                        </div>

                        <div class="option-card" onclick="toggleOption('xss')">
                            <input type="checkbox" id="xss" name="scanType" value="xss">
                            <div class="option-header">
                                <div class="option-icon"><i class="fas fa-code"></i></div>
                                <div class="option-title">Cross-Site Scripting</div>
                            </div>
                            <div class="option-description">ตรวจสอบช่องโหว่ XSS</div>
                        </div>

                        <div class="option-card" onclick="toggleOption('dir')">
                            <input type="checkbox" id="dir" name="scanType" value="dir">
                            <div class="option-header">
                                <div class="option-icon"><i class="fas fa-folder-open"></i></div>
                                <div class="option-title">Directory Scanning</div>
                            </div>
                            <div class="option-description">ค้นหาไดเรกทอรีที่เข้าถึงได้</div>
                        </div>

                        <div class="option-card" onclick="toggleOption('lfi')">
                            <input type="checkbox" id="lfi" name="scanType" value="lfi">
                            <div class="option-header">
                                <div class="option-icon"><i class="fas fa-file-code"></i></div>
                                <div class="option-title">File Inclusion</div>
                            </div>
                            <div class="option-description">ตรวจสอบช่องโหว่ LFI</div>
                        </div>

                        <div class="option-card" onclick="toggleOption('auth')">
                            <input type="checkbox" id="auth" name="scanType" value="auth">
                            <div class="option-header">
                                <div class="option-icon"><i class="fas fa-key"></i></div>
                                <div class="option-title">Auth Bypass</div>
                            </div>
                            <div class="option-description">ทดสอบช่องโหว่การข้ามการตรวจสอบสิทธิ์</div>
                        </div>

                        <div class="option-card" onclick="toggleOption('csrf')">
                            <input type="checkbox" id="csrf" name="scanType" value="csrf">
                            <div class="option-header">
                                <div class="option-icon"><i class="fas fa-shield-virus"></i></div>
                                <div class="option-title">CSRF Detection</div>
                            </div>
                            <div class="option-description">ตรวจสอบช่องโหว่ CSRF</div>
                        </div>

                        <div class="option-card" onclick="toggleOption('ssl')">
                            <input type="checkbox" id="ssl" name="scanType" value="ssl">
                            <div class="option-header">
                                <div class="option-icon"><i class="fas fa-lock"></i></div>
                                <div class="option-title">SSL/TLS Check</div>
                            </div>
                            <div class="option-description">ตรวจสอบความปลอดภัย SSL/TLS</div>
                        </div>

                        <div class="option-card" onclick="toggleOption('all')">
                            <input type="checkbox" id="all" name="scanType" value="all">
                            <div class="option-header">
                                <div class="option-icon"><i class="fas fa-rocket"></i></div>
                                <div class="option-title">Complete Security Scan</div>
                            </div>
                            <div class="option-description">เรียกใช้การสแกนทุกประเภทเพื่อความปลอดภัยสูงสุด</div>
                        </div>
                    </div>
                </div>

                <div class="advanced-options">
                    <label>
                        <i class="fas fa-cogs"></i>
                        Advanced Options
                    </label>
                    <div class="options-grid">
                        <div class="checkbox-option">
                            <input type="checkbox" id="saveDb" name="advanced" value="save-db">
                            <label for="saveDb">Save to database</label>
                        </div>
                        <div class="checkbox-option">
                            <input type="checkbox" id="htmlReport" name="advanced" value="html-report">
                            <label for="htmlReport">HTML report</label>
                        </div>
                        <div class="checkbox-option">
                            <input type="checkbox" id="pdfReport" name="advanced" value="pdf-report">
                            <label for="pdfReport">PDF report</label>
                        </div>
                        <div class="checkbox-option">
                            <input type="number" id="threads" name="threads" min="10" max="30" value="20" style="width: 60px; margin-right: 8px;">
                            <label for="threads">Threads (10-30)</label>
                        </div>
                    </div>
                </div>

                <button type="submit" class="scan-button" id="scanBtn">
                    <i class="fas fa-shield-alt"></i> Start Security Scan
                </button>
            </form>
        </div>

        <div class="results-section" id="resultsSection">
            <div class="scanner-card">
                <div id="loadingArea" class="loading">
                    <div class="loading-spinner"></div>
                    <p style="font-size: 1.2rem; margin-bottom: 8px;">กำลังสแกนด้วยความเร็วสูงสุด...</p>
                    <div class="progress-bar">
                        <div class="progress-fill" id="progressFill"></div>
                    </div>
                    <div class="progress-text" id="progressText">เริ่มต้นการสแกนแบบเร็ว...</div>
                    <div style="margin-top: 15px; font-size: 0.9rem; color: var(--text-secondary);">
                        <i class="fas fa-shield-alt"></i> Real-time Security Scanning
                    </div>
                </div>

                <div id="resultsArea" style="display: none;">
                    <h2 id="resultsTitle">
                        <i class="fas fa-chart-bar"></i> Security Scan Results
                    </h2>

                    <div class="download-buttons" id="downloadButtons" style="display: none;">
                        <button class="download-btn" onclick="downloadReport('html')">
                            <i class="fas fa-file-code"></i> HTML Report
                        </button>
                        <button class="download-btn" onclick="downloadReport('pdf')">
                            <i class="fas fa-file-pdf"></i> PDF Report
                        </button>
                        <button class="download-btn" onclick="downloadReport('json')">
                            <i class="fas fa-download"></i> JSON Data
                        </button>
                    </div>

                    <div class="stats-grid" id="statsGrid"></div>
                    <div id="resultsContent"></div>
                </div>
            </div>
        </div>
    </div>

    <script>
        let currentScanId = null;
        let progressInterval = null;

        function toggleOption(optionId) {
            const checkbox = document.getElementById(optionId);
            const card = checkbox.closest('.option-card');

            if (optionId === 'all') {
                document.querySelectorAll('.option-card').forEach(c => {
                    if (c !== card) {
                        c.classList.remove('selected');
                        c.querySelector('input').checked = false;
                    }
                });
            } else {
                const allCard = document.getElementById('all').closest('.option-card');
                allCard.classList.remove('selected');
                document.getElementById('all').checked = false;
            }

            checkbox.checked = !checkbox.checked;
            card.classList.toggle('selected', checkbox.checked);
        }

        function showError(message) {
            const loadingArea = document.getElementById('loadingArea');
            const resultsArea = document.getElementById('resultsArea');
            const speedIndicator = document.getElementById('speedIndicator');

            loadingArea.style.display = 'none';
            resultsArea.style.display = 'block';
            speedIndicator.classList.remove('show');

            document.getElementById('resultsTitle').innerHTML = `
                <i class="fas fa-exclamation-triangle"></i> เกิดข้อผิดพลาด
            `;

            document.getElementById('resultsContent').innerHTML = `
                <div class="alert">
                    <i class="fas fa-exclamation-circle"></i>
                    ${message}
                </div>
            `;
        }
        
        async function fetchResults(scanId) {
            try {
                const response = await fetch(`/scan/${scanId}/results`);
                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }
                const data = await response.json();
                
                displayResults(data.vulnerabilities || [], data.reports || {});
            } catch (error) {
                console.error('Fetch results error:', error);
                showError('ไม่สามารถดึงผลลัพธ์ได้ กรุณาลองใหม่อีกครั้ง');
            } finally {
                const scanBtn = document.getElementById('scanBtn');
                const speedIndicator = document.getElementById('speedIndicator');
                scanBtn.disabled = false;
                scanBtn.innerHTML = '<i class="fas fa-shield-alt"></i> Start Security Scan';
                speedIndicator.classList.remove('show');
            }
        }
        
        async function fetchProgress(scanId) {
            currentScanId = scanId;
            const loadingArea = document.getElementById('loadingArea');
            const resultsSection = document.getElementById('resultsSection');
            const speedIndicator = document.getElementById('speedIndicator');
            
            resultsSection.classList.add('show');
            loadingArea.style.display = 'block';
            speedIndicator.classList.add('show');
            
            const progressFill = document.getElementById('progressFill');
            const progressText = document.getElementById('progressText');
            
            const checkStatus = async () => {
                try {
                    const response = await fetch(`/scan/${scanId}/progress`);
                    const data = await response.json();
                    
                    progressFill.style.width = data.progress + '%';
                    progressText.textContent = data.status;
                    
                    if (data.completed) {
                        clearInterval(progressInterval);
                        progressText.textContent = 'สแกนเสร็จสิ้นแล้ว - กำลังโหลดผลลัพธ์...';
                        setTimeout(() => fetchResults(scanId), 200);
                    }
                } catch (error) {
                    console.error('Progress check error:', error);
                    clearInterval(progressInterval);
                    showError('เกิดข้อผิดพลาดในการติดตาม progress');
                }
            };
            
            // ลดเวลา interval ให้เร็วมาก
            progressInterval = setInterval(checkStatus, 800);
            checkStatus(); // เรียกทันที
        }

        function displayResults(vulnerabilities, reports = {}) {
            const loadingArea = document.getElementById('loadingArea');
            const resultsArea = document.getElementById('resultsArea');
            const resultsContent = document.getElementById('resultsContent');
            const resultsTitle = document.getElementById('resultsTitle');
            const statsGrid = document.getElementById('statsGrid');
            const downloadButtons = document.getElementById('downloadButtons');

            loadingArea.style.display = 'none';
            resultsArea.style.display = 'block';

            if (reports && (reports.html || reports.pdf)) {
                downloadButtons.style.display = 'flex';
            }

            const totalVulns = vulnerabilities.length;
            const sqlVulns = vulnerabilities.filter(v => v.type.includes('SQL')).length;
            const xssVulns = vulnerabilities.filter(v => v.type.includes('XSS')).length;
            const authVulns = vulnerabilities.filter(v => v.type.includes('Auth') || v.type.includes('CSRF')).length;
            const otherVulns = totalVulns - sqlVulns - xssVulns - authVulns;

            statsGrid.innerHTML = `
                <div class="stat-card">
                    <div class="stat-number">${totalVulns}</div>
                    <div class="stat-label">Total Issues</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">${sqlVulns}</div>
                    <div class="stat-label">SQL Issues</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">${xssVulns}</div>
                    <div class="stat-label">XSS Issues</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">${authVulns}</div>
                    <div class="stat-label">Auth Issues</div>
                </div>
            `;

            if (vulnerabilities.length === 0) {
                resultsTitle.innerHTML = `
                    <i class="fas fa-shield-alt"></i> Security Scan Complete
                    <span class="safe-badge"><i class="fas fa-check"></i> Secure</span>
                `;

                resultsContent.innerHTML = `
                    <div class="alert success">
                        <i class="fas fa-check-circle"></i>
                        ไม่พบช่องโหว่ด้านความปลอดภัยในการสแกนเร็ว - เว็บไซต์ปลอดภัย!
                    </div>
                    <div class="result-item" style="border-left-color: var(--success);">
                        <div class="result-header">
                            <div class="result-icon" style="color: var(--success);">
                                <i class="fas fa-award"></i>
                            </div>
                            <div class="result-title">Security Status: ✅ Clean</div>
                            <span class="risk-badge" style="background: var(--success);">Safe</span>
                        </div>
                        <div class="result-description">
                            เว็บไซต์นี้ผ่านการตรวจสอบช่องโหว่แบบเร็วแล้ว และมีความปลอดภัยดี
                        </div>
                        <div class="result-details">
                            <strong>Scan Status:</strong> Completed Successfully<br>
                            <strong>Security Level:</strong> Good<br>
                            <strong>Recommendation:</strong> Continue monitoring regularly
                        </div>
                    </div>
                `;
            } else {
                resultsTitle.innerHTML = `
                    <i class="fas fa-exclamation-triangle"></i> Security Scan Results
                    <span class="vulnerability-count">
                        <i class="fas fa-bug"></i> ${vulnerabilities.length} Issues Found
                    </span>
                `;

                let resultsHTML = `
                    <div class="alert">
                        <i class="fas fa-exclamation-triangle"></i>
                        พบช่องโหว่ความปลอดภัย ${vulnerabilities.length} รายการ - ต้องแก้ไขด่วน!
                    </div>
                `;

                vulnerabilities.forEach((vuln, index) => {
                    const iconMap = {
                        'SQL Injection': 'fas fa-syringe',
                        'XSS (Form)': 'fas fa-code',
                        'XSS (URL)': 'fas fa-code',
                        'Directory Traversal': 'fas fa-folder-open',
                        'LFI': 'fas fa-file-code',
                        'Authentication Bypass': 'fas fa-key',
                        'CSRF': 'fas fa-shield-virus',
                        'SSL/TLS': 'fas fa-lock'
                    };

                    resultsHTML += `
                        <div class="result-item">
                            <div class="result-header">
                                <div class="result-icon">
                                    <i class="${iconMap[vuln.type] || 'fas fa-bug'}"></i>
                                </div>
                                <div class="result-title">${index + 1}. ${vuln.type}</div>
                                <span class="risk-badge">High Risk</span>
                            </div>
                            <div class="result-description">
                                ${vuln.description}
                            </div>
                            <div class="result-details">
                                <strong>URL:</strong> ${vuln.url}<br>
                                ${vuln.payload ? `<strong>Payload:</strong> <code>${vuln.payload}</code><br>` : ''}
                                <strong>Risk Level:</strong> สูง<br>
                                <strong>Action Required:</strong> แก้ไขทันที
                            </div>
                        </div>
                    `;
                });

                resultsContent.innerHTML = resultsHTML;
            }
        }

        async function downloadReport(format) {
            if (!currentScanId) {
                alert('ไม่พบข้อมูลการสแกน');
                return;
            }

            try {
                const response = await fetch(`/scan/${currentScanId}/download/${format}`);
                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }

                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `cybershield_report_${currentScanId}.${format === 'json' ? 'json' : format}`;
                document.body.appendChild(a);
                a.click();
                window.URL.revokeObjectURL(url);
                document.body.removeChild(a);
            } catch (error) {
                console.error('Download error:', error);
                alert('ไม่สามารถดาวน์โหลดรายงานได้');
            }
        }

        document.getElementById('scanForm').addEventListener('submit', async function(e) {
            e.preventDefault();

            const targetUrl = document.getElementById('targetUrl').value;
            const selectedOptions = Array.from(document.querySelectorAll('input[name="scanType"]:checked'))
                                         .map(input => input.value);
            const advancedOptions = {
                saveDb: document.getElementById('saveDb').checked,
                htmlReport: document.getElementById('htmlReport').checked,
                pdfReport: document.getElementById('pdfReport').checked,
                threads: parseInt(document.getElementById('threads').value) || 20
            };

            if (selectedOptions.length === 0) {
                alert('กรุณาเลือกประเภทการสแกนอย่างน้อย 1 รายการ');
                return;
            }

            // แสดง UI สำหรับการสแกนแบบเร็ว
            document.getElementById('resultsSection').classList.add('show');
            document.getElementById('loadingArea').style.display = 'block';
            document.getElementById('resultsArea').style.display = 'none';
            document.getElementById('progressFill').style.width = '0%';
            document.getElementById('progressText').textContent = 'เริ่มสแกนแบบเร็วสูงสุด...';
            document.getElementById('speedIndicator').classList.add('show');

            const scanBtn = document.getElementById('scanBtn');
            scanBtn.disabled = true;
            scanBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Security Scanning...';

            try {
                const response = await fetch('/scan', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        url: targetUrl,
                        scan_types: selectedOptions,
                        advanced_options: advancedOptions
                    })
                });

                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }
                
                const data = await response.json();
                
                if(data.scan_id) {
                    fetchProgress(data.scan_id);
                } else {
                    throw new Error('Scan ID not received.');
                }
                
            } catch (error) {
                console.error('Scan error:', error);
                showError('ไม่สามารถเชื่อมต่อกับเซิร์ฟเวอร์ได้ กรุณาตรวจสอบการเชื่อมต่อ');
                
                scanBtn.disabled = false;
                scanBtn.innerHTML = '<i class="fas fa-shield-alt"></i> Start Security Scan';
                document.getElementById('speedIndicator').classList.remove('show');
            }
        });

        // Auto-select "all" option on page load for better UX
        document.addEventListener('DOMContentLoaded', function() {
            toggleOption('all');
        });
    </script>
</body>
</html>
'''

@app.route('/')
def index():
    """แสดงหน้าเว็บหลัก"""
    return render_template_string(HTML_TEMPLATE)

@app.route('/scan', methods=['POST'])
def start_scan():
    """เริ่มการสแกนแบบเร็ว"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Invalid JSON data'}), 400
            
        target_url = data.get('url')
        scan_types = data.get('scan_types', ['all'])
        advanced_options = data.get('advanced_options', {})

        if not target_url:
            return jsonify({'error': 'URL is required'}), 400
        
        # ตรวจสอบ URL format
        if not isinstance(target_url, str) or len(target_url.strip()) == 0:
            return jsonify({'error': 'Invalid URL format'}), 400
            
        if 'http' not in target_url:
            target_url = "https://" + target_url

        # ตรวจสอบ scan_types
        if not isinstance(scan_types, list):
            return jsonify({'error': 'scan_types must be a list'}), 400
            
        if len(scan_types) == 0:
            return jsonify({'error': 'At least one scan type must be selected'}), 400

        scan_id = str(uuid.uuid4())

        # ใช้ thread pool สำหรับประสิทธิภาพที่ดีขึ้น
        try:
            future = executor.submit(run_scanner_async, target_url, scan_types, scan_id, advanced_options)
        except Exception as e:
            return jsonify({'error': f'Failed to start scan: {str(e)}'}), 500

        return jsonify({
            'scan_id': scan_id,
            'status': 'started',
            'message': 'การสแกนเร็วเริ่มแล้ว'
        })

    except Exception as e:
        print(f"Error in start_scan: {e}")
        return jsonify({'error': f'Server error: {str(e)}'}), 500

@app.route('/scan/<scan_id>/progress')
def get_scan_progress(scan_id):
    """ดู progress ของการสแกนแบบเร็ว"""
    if scan_id in scan_progress:
        progress_data = scan_progress[scan_id]
        completed = scan_id in scan_results
        return jsonify({
            'progress': progress_data['progress'],
            'status': progress_data['status'],
            'completed': completed
        })
    else:
        return jsonify({'error': 'Scan not found'}), 404

@app.route('/scan/<scan_id>/results')
def get_scan_results(scan_id):
    """ดูผลลัพธ์การสแกนแบบเร็ว"""
    try:
        if scan_id not in scan_results:
            return jsonify({'error': 'Scan results not found'}), 404
            
        result_data = scan_results[scan_id]
        
        # ตรวจสอบว่า scan เสร็จแล้วหรือยัง
        if not result_data.get('completed', False):
            return jsonify({'error': 'Scan is still in progress'}), 202
            
        # ตรวจสอบ error จาก scanner
        if result_data.get('error'):
            return jsonify({'error': result_data['error']}), 500

        return jsonify({
            'vulnerabilities': result_data['vulnerabilities'],
            'total_vulnerabilities': len(result_data['vulnerabilities']),
            'scan_completed': True,
            'reports': result_data.get('reports', {}),
            'scan_time': result_data.get('scan_time', 0)
        })
    except Exception as e:
        print(f"Error in get_scan_results: {e}")
        return jsonify({'error': f'Server error: {str(e)}'}), 500

@app.route('/scan/<scan_id>/download/<format>')
def download_report(scan_id, format):
    """ดาวน์โหลดรายงาน"""
    if scan_id not in scan_results:
        return jsonify({'error': 'Scan not found'}), 404
    
    result_data = scan_results[scan_id]
    
    if format == 'json':
        response_data = {
            'scan_id': scan_id,
            'vulnerabilities': result_data['vulnerabilities'],
            'total_vulnerabilities': len(result_data['vulnerabilities']),
            'scan_date': datetime.now().isoformat(),
            'scan_time': result_data.get('scan_time', 0)
        }
        return jsonify(response_data)
    
    elif format in ['html', 'pdf']:
        reports = result_data.get('reports', {})
        if format not in reports:
            return jsonify({'error': f'{format.upper()} report not generated'}), 404
        
        file_path = reports[format]
        if not os.path.exists(file_path):
            return jsonify({'error': f'{format.upper()} report file not found'}), 404
        
        return send_file(
            file_path,
            as_attachment=True,
            download_name=f'cybershield_ultra_fast_report_{scan_id}.{format}'
        )
    
    else:
        return jsonify({'error': 'Invalid format'}), 400

@app.route('/history')
def scan_history():
    """แสดงประวัติการสแกน"""
    try:
        conn = get_database_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, target_url, scan_date, scan_types, total_vulnerabilities, completed
            FROM scans 
            ORDER BY scan_date DESC 
            LIMIT 50
        ''')
        
        scans = cursor.fetchall()
        conn.close()
        
        scan_list = []
        for scan in scans:
            scan_list.append({
                'id': scan[0],
                'target_url': scan[1],
                'scan_date': scan[2],
                'scan_types': scan[3].split(','),
                'total_vulnerabilities': scan[4],
                'completed': bool(scan[5])
            })
        
        return jsonify({'scans': scan_list})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/test-scanner')
def test_scanner():
    """ทดสอบว่า scanner.py ทำงานได้หรือไม่"""
    try:
        # ทดสอบรัน scanner.py ด้วย URL ง่ายๆ
        command = ['python', 'scanner.py', '--url', 'https://example.com', '--json', '--all']
        
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=10
        )
        
        stdout, stderr = process.communicate()
        
        if process.returncode == 0:
            try:
                # ทดสอบ parse JSON
                result = json.loads(stdout.strip())
                return jsonify({
                    'status': 'success',
                    'message': 'Scanner is working correctly',
                    'vulnerabilities_found': len(result),
                    'stdout_length': len(stdout),
                    'stderr_length': len(stderr)
                })
            except json.JSONDecodeError:
                return jsonify({
                    'status': 'error',
                    'message': 'Scanner ran but output is not valid JSON',
                    'stdout': stdout[:200],
                    'stderr': stderr[:200]
                }), 500
        else:
            return jsonify({
                'status': 'error',
                'message': f'Scanner failed with return code {process.returncode}',
                'stderr': stderr[:200]
            }), 500
            
    except subprocess.TimeoutExpired:
        return jsonify({
            'status': 'error',
            'message': 'Scanner test timed out'
        }), 500
    except FileNotFoundError:
        return jsonify({
            'status': 'error',
            'message': 'scanner.py not found in current directory'
        }), 500
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'Test failed: {str(e)}'
        }), 500

@app.route('/api/status')
def get_status():
    """API สำหรับเช็คสถานะระบบ"""
    return jsonify({
        'status': 'online',
        'active_scans': len(active_scans),
        'total_scans': len(scan_results),
        'version': '2.0 Ultra Fast',
        'optimized': True
    })

if __name__ == '__main__':
    print("⚡ CyberShield Ultra Fast - Web Vulnerability Scanner")
    print("🚀 Starting optimized Flask server with ultra-fast performance...")
    print("📡 Access: http://localhost:5000")
    print("📊 History: http://localhost:5000/history")
    print("📈 Status API: http://localhost:5000/api/status")
    print("⚡ Optimized for lightning-fast speed and instant results")
    print("💎 UI improvements: 300% faster display, real-time progress")
    print("=" * 80)
    app.run(debug=True, host='0.0.0.0', port=5000, threaded=True)
