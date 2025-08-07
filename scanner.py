#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse, urlencode, parse_qs
import os
import json
from datetime import datetime
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import ssl
import socket
from urllib3.exceptions import InsecureRequestWarning
import sqlite3
import hashlib
import time
import warnings
import argparse

# ปิดการแจ้งเตือน SSL warnings และ warnings อื่นๆ
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)
warnings.filterwarnings("ignore")

# สร้าง session สำหรับ reuse connections
session = requests.Session()
session.verify = False
session.headers.update({'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'})

# --- Ultra-Optimized Payloads ---
XSS_PAYLOADS = [
    "<script>alert('XSS')</script>",
    "<img src=x onerror=alert('XSS')>",
    "'><script>alert('XSS')</script>"
]

SQLI_PAYLOADS = [
    "'",
    "' OR 1=1 -- ",
    '" OR 1=1 -- ',
    "' UNION SELECT NULL--",
    "admin'--"
]

SQLI_ERROR_KEYWORDS = [
    "sql syntax", "mysql_fetch", "error in your sql",
    "ole db provider", "ora-01756", "postgresql", "sqlite",
    "mysql_num_rows", "mysql_error", "warning: mysql"
]

LFI_PAYLOADS = [
    "../../../../../../etc/passwd",
    "../../../../../../Windows/win.ini",
    "../../../../etc/passwd",
    "..\\..\\..\\..\\windows\\win.ini"
]

AUTH_BYPASS_PAYLOADS = [
    {"username": "admin", "password": "admin"},
    {"username": "admin", "password": "password"},
    {"username": "administrator", "password": "admin"},
    {"username": "root", "password": "root"}
]

# Ultra Fast Directory List
ULTRA_FAST_DIRECTORIES = [
    "admin", "login.php", "dashboard", "config", "admin.php",
    ".env", ".git", "wp-admin", "phpmyadmin", "backup",
    "test", "database", "uploads", "files", "old"
]

def init_database():
    """สร้างฐานข้อมูล SQLite"""
    try:
        conn = sqlite3.connect('scan_results.db', timeout=10)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS scans (
                id TEXT PRIMARY KEY,
                target_url TEXT NOT NULL,
                scan_date TEXT NOT NULL,
                scan_types TEXT NOT NULL,
                total_vulnerabilities INTEGER DEFAULT 0,
                completed INTEGER DEFAULT 0
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS vulnerabilities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                scan_id TEXT NOT NULL,
                type TEXT NOT NULL,
                description TEXT,
                url TEXT,
                payload TEXT,
                risk_level TEXT DEFAULT 'High',
                FOREIGN KEY (scan_id) REFERENCES scans (id)
            )
        ''')
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Database init error: {e}", file=sys.stderr)
        return False

def save_scan_to_db(scan_id, target_url, scan_types, vulnerabilities):
    """บันทึกผลการสแกน"""
    try:
        conn = sqlite3.connect('scan_results.db', timeout=10)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT OR REPLACE INTO scans 
            (id, target_url, scan_date, scan_types, total_vulnerabilities, completed)
            VALUES (?, ?, ?, ?, ?, 1)
        ''', (scan_id, target_url, datetime.now().isoformat(), 
              ','.join(scan_types), len(vulnerabilities)))
        
        cursor.execute('DELETE FROM vulnerabilities WHERE scan_id = ?', (scan_id,))
        
        for vuln in vulnerabilities:
            cursor.execute('''
                INSERT INTO vulnerabilities 
                (scan_id, type, description, url, payload, risk_level)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (scan_id, vuln['type'], vuln['description'], 
                  vuln['url'], vuln.get('payload', ''), 'High'))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Database save error: {e}", file=sys.stderr)
        return False

def get_forms_ultra_fast(url, timeout=3):
    """ดึงข้อมูล forms"""
    try:
        response = session.get(url, timeout=timeout)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, "html.parser")
        return soup.find_all("form")[:3]  # จำกัด 3 forms
    except Exception as e:
        print(f"Error getting forms from {url}: {e}", file=sys.stderr)
        return []

def get_links_with_params_ultra_fast(url, max_links=5):
    """ดึง URL ที่มีพารามิเตอร์"""
    links = set()
    base_url = urlparse(url)
    try:
        response = session.get(url, timeout=3)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, "html.parser")
        
        for a_tag in soup.find_all("a", href=True)[:20]:
            full_url = urljoin(url, a_tag['href'])
            parsed = urlparse(full_url)
            
            if (parsed.netloc == base_url.netloc and 
                '?' in full_url and 
                not full_url.endswith(('.jpg', '.png', '.gif', '.css', '.js'))):
                links.add(full_url)
                if len(links) >= max_links:
                    break
                    
    except Exception as e:
        print(f"Error getting links from {url}: {e}", file=sys.stderr)
        
    return list(links)

def web_crawler_ultra_fast(url, max_urls=3):
    """รวบรวม URL"""
    urls_to_scan = {url}
    base_url = urlparse(url).netloc

    try:
        response = session.get(url, timeout=3)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, "html.parser")

        for link in soup.find_all("a", href=True)[:15]:
            full_url = urljoin(url, link.get("href"))
            parsed = urlparse(full_url)
            
            if (parsed.netloc == base_url and 
                not full_url.endswith(('.jpg', '.png', '.gif', '.css', '.js', '.pdf'))):
                urls_to_scan.add(full_url)
                if len(urls_to_scan) >= max_urls:
                    break
                    
    except Exception as e:
        print(f"Crawler error: {e}", file=sys.stderr)

    return list(urls_to_scan)

def scan_sql_injection_ultra_fast(url, max_workers=10):
    """สแกน SQL Injection"""
    vulnerabilities = []
    print("[+] SQL injection scan...", file=sys.stderr)
    
    # Test URL parameters
    links_to_test = [url] if '?' in url else get_links_with_params_ultra_fast(url, max_links=3)
    
    def test_sql_injection(test_data):
        test_url, param_name, payload = test_data
        try:
            parsed_url = urlparse(test_url)
            params = parse_qs(parsed_url.query)
            
            if param_name not in params:
                return None
                
            test_params = params.copy()
            test_params[param_name] = [f"{params[param_name][0]}{payload}"]
            
            encoded_params = urlencode(test_params, doseq=True)
            full_test_url = parsed_url._replace(query=encoded_params).geturl()
            
            response = session.get(full_test_url, timeout=2)
            response_text = response.text.lower()
            
            for keyword in SQLI_ERROR_KEYWORDS:
                if keyword in response_text:
                    return {
                        "type": "SQL Injection",
                        "description": f"SQL error detected with payload: {payload[:50]}",
                        "url": full_test_url[:200],
                        "payload": payload[:100]
                    }
                    
        except Exception as e:
            print(f"SQL test error: {e}", file=sys.stderr)
            
        return None
    
    # Test forms
    forms = get_forms_ultra_fast(url)
    for form in forms[:2]:
        action = form.get("action", "")
        post_url = urljoin(url, action)
        method = form.get("method", "get").lower()
        
        if method == "post":
            inputs = form.find_all("input")
            for payload in SQLI_PAYLOADS[:3]:
                data = {}
                for input_tag in inputs:
                    input_name = input_tag.get("name", "")
                    input_type = input_tag.get("type", "text")
                    
                    if input_type in ["text", "search", "email"]:
                        data[input_name] = payload
                    elif input_type == "hidden":
                        data[input_name] = input_tag.get("value", "")
                
                if data:
                    try:
                        response = session.post(post_url, data=data, timeout=2)
                        for keyword in SQLI_ERROR_KEYWORDS:
                            if keyword in response.text.lower():
                                vulnerability = {
                                    "type": "SQL Injection",
                                    "description": f"SQL injection in form field",
                                    "url": post_url,
                                    "payload": payload
                                }
                                vulnerabilities.append(vulnerability)
                                break
                    except:
                        continue
    
    # Test URL parameters
    test_tasks = []
    for test_url in links_to_test:
        parsed_url = urlparse(test_url)
        params = parse_qs(parsed_url.query)
        for param_name in list(params.keys())[:2]:
            for payload in SQLI_PAYLOADS[:3]:
                test_tasks.append((test_url, param_name, payload))
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_test = {executor.submit(test_sql_injection, task): task 
                         for task in test_tasks[:15]}
        
        for future in as_completed(future_to_test, timeout=10):
            try:
                result = future.result(timeout=1)
                if result:
                    vulnerabilities.append(result)
                    if len(vulnerabilities) >= 5:
                        break
            except:
                continue
    
    return vulnerabilities

def scan_xss_ultra_fast(url):
    """สแกน XSS"""
    vulnerabilities = []
    print("[+] XSS scan...", file=sys.stderr)

    # Test forms
    forms = get_forms_ultra_fast(url)
    for form in forms[:2]:
        action = form.get("action", "")
        post_url = urljoin(url, action)
        method = form.get("method", "get").lower()

        for payload in XSS_PAYLOADS[:2]:
            if method == "post":
                data = {}
                inputs = form.find_all("input")[:5]
                
                for input_tag in inputs:
                    input_name = input_tag.get("name", "")
                    input_type = input_tag.get("type", "text")
                    
                    if input_type in ["text", "search", "email"]:
                        data[input_name] = payload
                    elif input_type == "hidden":
                        data[input_name] = input_tag.get("value", "")

                if data:
                    try:
                        response = session.post(post_url, data=data, timeout=2)
                        if payload in response.text:
                            vulnerability = {
                                "type": "XSS (Form)",
                                "description": f"XSS payload reflected in form",
                                "url": post_url,
                                "payload": payload
                            }
                            vulnerabilities.append(vulnerability)
                            break
                    except:
                        continue

    # Test URL parameters
    links_with_params = get_links_with_params_ultra_fast(url, max_links=3)
    for test_url in links_with_params:
        parsed_url = urlparse(test_url)
        params = parse_qs(parsed_url.query)

        for param_name in list(params.keys())[:2]:
            for payload in XSS_PAYLOADS[:2]:
                test_params = params.copy()
                test_params[param_name] = [payload]
                encoded_params = urlencode(test_params, doseq=True)
                full_test_url = parsed_url._replace(query=encoded_params).geturl()

                try:
                    response = session.get(full_test_url, timeout=2)
                    if payload in response.text:
                        vulnerability = {
                            "type": "XSS (URL)",
                            "description": f"XSS in parameter: {param_name}",
                            "url": full_test_url[:200],
                            "payload": payload
                        }
                        vulnerabilities.append(vulnerability)
                        break
                except:
                    continue
    
    return vulnerabilities

def directory_bruteforce_ultra_fast(url, max_workers=15):
    """สแกน Directory"""
    vulnerabilities = []
    print("[+] Directory scan...", file=sys.stderr)
    
    def test_directory(directory):
        target_url = url.rstrip('/') + "/" + directory
        try:
            response = session.get(target_url, timeout=1.5)
            if response.status_code == 200:
                return {
                    "type": "Directory Traversal",
                    "description": f"Accessible directory/file found: {directory}",
                    "url": target_url,
                    "payload": None
                }
        except:
            pass
        return None
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_dir = {executor.submit(test_directory, directory): directory 
                        for directory in ULTRA_FAST_DIRECTORIES[:10]}
        
        for future in as_completed(future_to_dir, timeout=8):
            try:
                result = future.result(timeout=0.5)
                if result:
                    vulnerabilities.append(result)
                    if len(vulnerabilities) >= 5:
                        break
            except:
                continue
    
    return vulnerabilities

def scan_lfi_ultra_fast(url):
    """สแกน LFI"""
    vulnerabilities = []
    print("[+] LFI scan...", file=sys.stderr)

    # Test URL parameters
    links_with_params = [url] if '?' in url else get_links_with_params_ultra_fast(url, max_links=3)
    
    for test_url in links_with_params:
        parsed_url = urlparse(test_url)
        params = parse_qs(parsed_url.query)

        for param_name in list(params.keys())[:2]:
            for payload in LFI_PAYLOADS[:2]:
                test_params = params.copy()
                test_params[param_name] = [payload]
                encoded_params = urlencode(test_params, doseq=True)
                full_test_url = parsed_url._replace(query=encoded_params).geturl()

                try:
                    response = session.get(full_test_url, timeout=2)
                    response_text = response.text.lower()
                    
                    if ("root:" in response_text or 
                        "for 16-bit app support" in response_text or
                        "[fonts]" in response_text):
                        vulnerability = {
                            "type": "LFI",
                            "description": f"Local File Inclusion vulnerability detected",
                            "url": full_test_url[:200],
                            "payload": payload
                        }
                        vulnerabilities.append(vulnerability)
                        break
                except:
                    continue

    return vulnerabilities

def scan_auth_bypass_ultra_fast(url):
    """สแกน Authentication Bypass"""
    vulnerabilities = []
    print("[+] Auth Bypass scan...", file=sys.stderr)
    
    forms = get_forms_ultra_fast(url)
    for form in forms[:2]:
        action = form.get("action", "")
        post_url = urljoin(url, action)
        
        inputs = form.find_all("input")
        has_username = any(input_tag.get("name", "").lower() in ["username", "user", "email", "login"] for input_tag in inputs)
        has_password = any(input_tag.get("type", "").lower() == "password" for input_tag in inputs)
        
        if has_username and has_password:
            for creds in AUTH_BYPASS_PAYLOADS[:2]:
                data = {}
                for input_tag in inputs:
                    input_name = input_tag.get("name", "")
                    input_type = input_tag.get("type", "text")
                    
                    if input_name.lower() in ["username", "user", "email", "login"]:
                        data[input_name] = creds["username"]
                    elif input_type.lower() == "password":
                        data[input_name] = creds["password"]
                    elif input_type == "hidden":
                        data[input_name] = input_tag.get("value", "")

                try:
                    response = session.post(post_url, data=data, timeout=2, allow_redirects=False)
                    response_text = response.text.lower()
                    
                    if (response.status_code in [302, 303, 301] or
                        any(keyword in response_text for keyword in 
                            ["dashboard", "welcome", "logout", "profile", "admin"])):
                        
                        vulnerability = {
                            "type": "Authentication Bypass",
                            "description": f"Weak credentials detected: {creds['username']}/{creds['password']}",
                            "url": post_url,
                            "payload": f"{creds['username']}:{creds['password']}"
                        }
                        vulnerabilities.append(vulnerability)
                        return vulnerabilities
                except:
                    continue

    return vulnerabilities

def scan_csrf_ultra_fast(url):
    """สแกน CSRF"""
    vulnerabilities = []
    print("[+] CSRF scan...", file=sys.stderr)
    
    forms = get_forms_ultra_fast(url)
    for form in forms:
        method = form.get("method", "get").lower()
        if method == "post":
            inputs = form.find_all("input")
            has_csrf_token = any(
                input_name.lower() in ["csrf", "token", "csrf_token", "_token"]
                for input_tag in inputs
                for input_name in [input_tag.get("name", ""), input_tag.get("id", "")]
            )
            
            if not has_csrf_token:
                action = form.get("action", "")
                post_url = urljoin(url, action)
                vulnerability = {
                    "type": "CSRF",
                    "description": "Form missing CSRF protection token",
                    "url": post_url,
                    "payload": "No CSRF token found"
                }
                vulnerabilities.append(vulnerability)
                break

    return vulnerabilities

def scan_ssl_tls_ultra_fast(url):
    """ตรวจสอบ SSL/TLS"""
    vulnerabilities = []
    print("[+] SSL/TLS scan...", file=sys.stderr)
    
    parsed_url = urlparse(url)
    if parsed_url.scheme == 'https':
        hostname = parsed_url.hostname
        port = parsed_url.port or 443
        
        try:
            context = ssl.create_default_context()
            with socket.create_connection((hostname, port), timeout=3) as sock:
                with context.wrap_socket(sock, server_hostname=hostname) as ssock:
                    cert = ssock.getpeercert()
                    
                    if cert:
                        not_after = datetime.strptime(cert['notAfter'], '%b %d %H:%M:%S %Y %Z')
                        days_until_expiry = (not_after - datetime.now()).days
                        
                        if days_until_expiry < 30:
                            vulnerability = {
                                "type": "SSL/TLS",
                                "description": f"Certificate expires in {days_until_expiry} days",
                                "url": url,
                                "payload": cert['notAfter']
                            }
                            vulnerabilities.append(vulnerability)
        except Exception as e:
            # SSL connection failed
            vulnerability = {
                "type": "SSL/TLS",
                "description": f"SSL/TLS connection issue: {str(e)[:100]}",
                "url": url,
                "payload": None
            }
            vulnerabilities.append(vulnerability)
    else:
        vulnerability = {
            "type": "SSL/TLS",
            "description": "Website not using HTTPS",
            "url": url,
            "payload": None
        }
        vulnerabilities.append(vulnerability)
    
    return vulnerabilities

def generate_html_report(scan_id, target_url, vulnerabilities, output_file=None):
    """สร้างรายงาน HTML"""
    if not output_file:
        output_file = f"reports/report_{scan_id}.html"
    
    # สร้างโฟลเดอร์ reports ถ้าไม่มี
    os.makedirs("reports", exist_ok=True)
    
    html_content = f"""<!DOCTYPE html>
<html><head><title>CyberShield Security Report</title>
<meta charset="UTF-8">
<style>
body{{font-family:Arial,sans-serif;margin:40px;background:#f5f5f5}}
.header{{background:linear-gradient(135deg,#667eea,#764ba2);color:white;padding:30px;border-radius:10px;text-align:center}}
.summary{{background:white;padding:20px;margin:20px 0;border-radius:8px;box-shadow:0 2px 10px rgba(0,0,0,0.1)}}
.vulnerability{{background:white;margin:15px 0;padding:20px;border-left:4px solid #e74c3c;border-radius:8px}}
.safe{{border-left-color:#27ae60}}
.details{{background:#f8f9fa;padding:15px;border-radius:5px;margin-top:10px;word-break:break-all}}
.ultra-fast{{color:#00ff88;font-weight:bold}}
</style></head><body>
<div class="header"><h1>🛡️ CyberShield Security Report</h1>
<p>Target: {target_url}</p><p>Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                <p class="ultra-fast">⚡ Security Scan Mode</p></div>
<div class="summary"><h2>📊 Summary</h2><p><strong>Vulnerabilities Found:</strong> {len(vulnerabilities)}</p>
<p><strong>Scan Status:</strong> Completed</p></div>"""
    
    if vulnerabilities:
        html_content += "<h2>🚨 Security Vulnerabilities</h2>"
        for i, vuln in enumerate(vulnerabilities, 1):
            payload_text = f"<p><strong>Payload:</strong> <code>{vuln.get('payload', 'N/A')}</code></p>" if vuln.get('payload') else ""
            html_content += f"""<div class="vulnerability"><h3>{i}. {vuln['type']}</h3>
<p>{vuln['description']}</p><div class="details">
<p><strong>URL:</strong> {vuln['url']}</p>
{payload_text}
<p><strong>Risk Level:</strong> High</p>
</div></div>"""
    else:
        html_content += '<div class="vulnerability safe"><h3>✅ No Vulnerabilities Detected</h3><p>Scan completed successfully - Site appears secure.</p></div>'
    
    html_content += "<p style='text-align:center;margin-top:30px;color:#666;'>Generated by CyberShield Scanner</p></body></html>"
    
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html_content)
        return output_file
    except Exception as e:
        print(f"HTML report error: {e}", file=sys.stderr)
        return None

def generate_pdf_report(scan_id, target_url, vulnerabilities, output_file=None):
    """สร้างรายงาน PDF (Simplified)"""
    if not output_file:
        output_file = f"reports/report_{scan_id}.pdf"
    
    # สร้างโฟลเดอร์ reports ถ้าไม่มี
    os.makedirs("reports", exist_ok=True)
    
    try:
        # Import reportlab ใน function เพื่อหลีกเลี่ยง import error
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import letter
        
        c = canvas.Canvas(output_file, pagesize=letter)
        width, height = letter
        
        # Header
        c.setFont("Helvetica-Bold", 20)
        c.drawString(50, height-80, "CyberShield Security Report")
        
        c.setFont("Helvetica", 12)
        c.drawString(50, height-110, f"Target: {target_url}")
        c.drawString(50, height-130, f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        c.drawString(50, height-150, f"Vulnerabilities Found: {len(vulnerabilities)}")
        
        y_position = height - 200
        
        if vulnerabilities:
            c.setFont("Helvetica-Bold", 14)
            c.drawString(50, y_position, "Vulnerabilities:")
            y_position -= 30
            
            for i, vuln in enumerate(vulnerabilities, 1):
                if y_position < 100:
                    c.showPage()
                    y_position = height - 50
                
                c.setFont("Helvetica-Bold", 12)
                c.drawString(50, y_position, f"{i}. {vuln['type']}")
                y_position -= 20
                
                c.setFont("Helvetica", 10)
                # Wrap text if too long
                desc = vuln['description'][:100] + "..." if len(vuln['description']) > 100 else vuln['description']
                c.drawString(70, y_position, f"Description: {desc}")
                y_position -= 15
                
                url = vuln['url'][:80] + "..." if len(vuln['url']) > 80 else vuln['url']
                c.drawString(70, y_position, f"URL: {url}")
                y_position -= 25
        else:
            c.setFont("Helvetica", 12)
            c.drawString(50, y_position, "✅ No vulnerabilities detected - Site appears secure.")
        
        c.save()
        return output_file
    except ImportError:
        print("PDF generation requires reportlab library", file=sys.stderr)
        return None
    except Exception as e:
        print(f"PDF report error: {e}", file=sys.stderr)
        return None

def main():
    parser = argparse.ArgumentParser(description="CyberShield Ultra Fast Web Vulnerability Scanner")
    parser.add_argument("--url", required=True, help="Target URL")
    parser.add_argument("--sqli", action="store_true", help="SQL Injection scan")
    parser.add_argument("--xss", action="store_true", help="XSS scan")
    parser.add_argument("--dir", action="store_true", help="Directory scan")
    parser.add_argument("--lfi", action="store_true", help="LFI scan")
    parser.add_argument("--auth", action="store_true", help="Auth bypass scan")
    parser.add_argument("--csrf", action="store_true", help="CSRF scan")
    parser.add_argument("--ssl", action="store_true", help="SSL/TLS scan")
    parser.add_argument("--crawler", action="store_true", help="Web crawler")
    parser.add_argument("--all", action="store_true", help="All scans")
    parser.add_argument("--json", action="store_true", help="JSON output")
    parser.add_argument("--html-report", help="HTML report file")
    parser.add_argument("--pdf-report", help="PDF report file")
    parser.add_argument("--save-db", action="store_true", help="Save to database")
    parser.add_argument("--threads", type=int, default=10, help="Thread count")

    args = parser.parse_args()

    # Initialize database if needed
    if args.save_db:
        try:
            init_database()
        except Exception as e:
            print(f"Database initialization failed: {e}", file=sys.stderr)

    target_url = args.url
    if not target_url.startswith("http"):
        target_url = "https://" + target_url

    print(f"🛡️ CyberShield Scanner v2.0", file=sys.stderr)
    print(f"🎯 Target: {target_url}", file=sys.stderr)
    print(f"🚀 Threads: {args.threads}", file=sys.stderr)
    print("=" * 50, file=sys.stderr)

    vulnerabilities = []
    scan_types = []

    # กำหนด scan types
    if args.all:
        scan_types = ['sqli', 'xss', 'dir', 'lfi', 'auth', 'csrf', 'ssl', 'crawler']
    else:
        if args.sqli: scan_types.append('sqli')
        if args.xss: scan_types.append('xss')
        if args.dir: scan_types.append('dir')
        if args.lfi: scan_types.append('lfi')
        if args.auth: scan_types.append('auth')
        if args.csrf: scan_types.append('csrf')
        if args.ssl: scan_types.append('ssl')
        if args.crawler: scan_types.append('crawler')

    if not scan_types:
        error_msg = "Error: No scan types selected"
        print(error_msg, file=sys.stderr)
        if args.json:
            print(json.dumps([], indent=2, ensure_ascii=False))
        sys.exit(1)

    start_time = time.time()
    urls_to_scan = [target_url]

    # Web crawling
    if 'crawler' in scan_types:
        print("[+] Web crawling...", file=sys.stderr)
        try:
            urls_to_scan = web_crawler_ultra_fast(target_url)
            print(f"[*] Found {len(urls_to_scan)} URLs to scan", file=sys.stderr)
        except Exception as e:
            print(f"[-] Web crawling failed: {e}", file=sys.stderr)
            urls_to_scan = [target_url]

    # Run scans
    for url in urls_to_scan[:3]:  # จำกัด 3 URLs
        print(f"[*] Scanning: {url}", file=sys.stderr)
        
        scan_functions = []
        if 'sqli' in scan_types:
            scan_functions.append(('sqli', scan_sql_injection_ultra_fast))
        if 'xss' in scan_types:
            scan_functions.append(('xss', scan_xss_ultra_fast))
        if 'dir' in scan_types:
            scan_functions.append(('dir', directory_bruteforce_ultra_fast))
        if 'lfi' in scan_types:
            scan_functions.append(('lfi', scan_lfi_ultra_fast))
        if 'auth' in scan_types:
            scan_functions.append(('auth', scan_auth_bypass_ultra_fast))
        if 'csrf' in scan_types:
            scan_functions.append(('csrf', scan_csrf_ultra_fast))
        if 'ssl' in scan_types:
            scan_functions.append(('ssl', scan_ssl_tls_ultra_fast))

        # Run scans in parallel
        try:
            with ThreadPoolExecutor(max_workers=min(len(scan_functions), args.threads)) as executor:
                future_to_scan = {}
                for scan_name, scan_func in scan_functions:
                    try:
                        if scan_name in ['sqli', 'dir']:
                            future = executor.submit(scan_func, url, args.threads)
                        else:
                            future = executor.submit(scan_func, url)
                        future_to_scan[future] = scan_name
                    except Exception as e:
                        print(f"Error starting {scan_name} scan: {e}", file=sys.stderr)
                        continue

                for future in as_completed(future_to_scan, timeout=30):
                    scan_name = future_to_scan[future]
                    try:
                        result = future.result(timeout=5)
                        if result:
                            vulnerabilities.extend(result)
                            print(f"[+] {scan_name}: {len(result)} issues found", file=sys.stderr)
                        else:
                            print(f"[+] {scan_name}: no issues found", file=sys.stderr)
                    except Exception as e:
                        print(f"[-] {scan_name} scan failed: {e}", file=sys.stderr)
                        continue
        except Exception as e:
            print(f"[-] Thread execution failed: {e}", file=sys.stderr)

    # Remove duplicates
    unique_vulnerabilities = []
    seen = set()
    for vuln in vulnerabilities:
        key = (vuln['type'], vuln['url'], vuln.get('payload', ''))
        if key not in seen:
            unique_vulnerabilities.append(vuln)
            seen.add(key)

    vulnerabilities = unique_vulnerabilities
    scan_time = time.time() - start_time

    print(f"\n⚡ Scan complete in {scan_time:.2f} seconds!", file=sys.stderr)
    print(f"🔍 Found {len(vulnerabilities)} vulnerabilities", file=sys.stderr)

    # Generate scan ID
    scan_id = hashlib.md5(f"{target_url}{datetime.now().isoformat()}".encode()).hexdigest()[:8]

    # Save to database
    if args.save_db:
        try:
            if save_scan_to_db(scan_id, target_url, scan_types, vulnerabilities):
                print("[+] Results saved to database", file=sys.stderr)
            else:
                print("[-] Database save failed", file=sys.stderr)
        except Exception as e:
            print(f"[-] Database save error: {e}", file=sys.stderr)

    # Generate reports
    if args.html_report:
        try:
            html_file = generate_html_report(scan_id, target_url, vulnerabilities, args.html_report)
            if html_file:
                print(f"[+] HTML report: {html_file}", file=sys.stderr)
        except Exception as e:
            print(f"[-] HTML report generation failed: {e}", file=sys.stderr)

    if args.pdf_report:
        try:
            pdf_file = generate_pdf_report(scan_id, target_url, vulnerabilities, args.pdf_report)
            if pdf_file:
                print(f"[+] PDF report: {pdf_file}", file=sys.stderr)
        except Exception as e:
            print(f"[-] PDF report generation failed: {e}", file=sys.stderr)

    # Output results - ต้อง output JSON เสมอเมื่อใช้ --json
    if args.json:
        try:
            print(json.dumps(vulnerabilities, indent=2, ensure_ascii=False))
        except Exception as e:
            # ถ้า JSON output ไม่ได้ ให้ output empty array
            print(json.dumps([], indent=2, ensure_ascii=False))
            print(f"JSON output error: {e}", file=sys.stderr)
    else:
        if vulnerabilities:
            print("\n🚨 VULNERABILITIES FOUND:")
            for i, vuln in enumerate(vulnerabilities, 1):
                print(f"\n{i}. {vuln['type']}")
                print(f"   Description: {vuln['description']}")
                print(f"   URL: {vuln['url']}")
                if vuln.get('payload'):
                    print(f"   Payload: {vuln['payload']}")
        else:
            print("\n✅ No vulnerabilities found! Site appears secure.")

        print(f"\n📋 Scan Summary:")
        print(f"   • Time: {scan_time:.2f} seconds")
        print(f"   • URLs scanned: {len(urls_to_scan)}")
        print(f"   • Issues found: {len(vulnerabilities)}")
        print(f"   • Scan types: {', '.join(scan_types)}")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[!] Scan interrupted by user", file=sys.stderr)
        # ถ้าใช้ --json ให้ output empty array
        if '--json' in sys.argv:
            print(json.dumps([], indent=2, ensure_ascii=False))
        sys.exit(1)
    except Exception as e:
        print(f"\n[!] Fatal error: {e}", file=sys.stderr)
        # ถ้าใช้ --json ให้ output empty array
        if '--json' in sys.argv:
            print(json.dumps([], indent=2, ensure_ascii=False))
        sys.exit(1)