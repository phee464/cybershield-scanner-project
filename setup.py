"""
CyberShield Setup Script
========================
Automated setup and installation script for CyberShield Web Vulnerability Scanner
"""

import os
import sys
import subprocess
import sqlite3
from pathlib import Path

def print_banner():
    """แสดง banner ของ CyberShield"""
    banner = """
    ╔══════════════════════════════════════════════════════════════════════════╗
    ║                                                                          ║
    ║                    🛡️  CyberShield Setup Wizard                          ║
    ║                Advanced Web Vulnerability Scanner                        ║
    ║                                                                          ║
    ║                        Version 1.2.0                                    ║
    ║                    Created for Educational Purposes                      ║
    ║                                                                          ║
    ╚══════════════════════════════════════════════════════════════════════════╝
    """
    print(banner)

def check_python_version():
    """ตรวจสอบเวอร์ชัน Python"""
    print("📋 Checking Python version...")
    # Allow a wider range of Python 3 versions but warn about new ones
    if sys.version_info < (3, 8):
        print("❌ Error: Python 3.8 or higher is required.")
        print(f"   Your version: {sys.version}")
        sys.exit(1)
    if sys.version_info >= (3, 13):
        print("⚠️ Warning: Your Python version (3.13) is very new and may have compatibility issues with some packages.")
    
    print(f"✅ Python {sys.version.split()[0]} detected")

def create_directories():
    """สร้างไดเรกทอรีที่จำเป็น"""
    print("📁 Creating necessary directories...")
    directories = [
        "wordlists",
        "reports", 
        "static",
        "templates"
    ]
    
    for directory in directories:
        Path(directory).mkdir(exist_ok=True)
        print(f"   ✅ Created: {directory}/")

def create_wordlist():
    """สร้างไฟล์ wordlist สำหรับ directory scanning"""
    print("📝 Creating wordlist files...")
    
    wordlist_path = Path("wordlists/directories.txt")
    if not wordlist_path.exists():
        directories = [
            ".DS_Store", ".env", ".git/", ".gitignore", ".htaccess", ".htpasswd",
            ".svn/", ".vscode/", "admin/", "api/", "app/", "backup/", "bin/",
            "cache/", "config/", "data/", "db/", "dev/", "docs/", "download/",
            "etc/", "files/", "fonts/", "img/", "includes/", "js/", "lib/",
            "logs/", "media/", "old/", "phpmyadmin/", "scripts/", "stats/",
            "templates/", "temp/", "tmp/", "upload/", "uploads/", "vendor/",
            "web-inf/", "wp-admin/", "wp-content/", "wp-includes/", ".well-known/",
            ".ssh/", "CHANGELOG.md", "README.md", "about.php", "admin.bak",
            "admin.php", "backup.zip", "config.bak", "config.php", "database.sql",
            "dashboard.php", "index.php.bak", "info.php", "install.php",
            "login.php", "log.txt", "phpinfo.php", "sitemap.xml", "test.php"
        ]
        
        with open(wordlist_path, 'w') as f:
            for directory in directories:
                f.write(directory + '\n')
        
        print(f"   ✅ Created: wordlists/directories.txt ({len(directories)} entries)")
    else:
        print("   ✅ Wordlist already exists")

def install_requirements():
    """ติดตั้ง Python packages ที่จำเป็น"""
    print("📦 Installing Python dependencies...")
    
    requirements = [
        "Flask==2.3.3",
        "requests==2.31.0", 
        "beautifulsoup4==4.12.2",
        "reportlab==4.0.4",
        "Pillow==10.0.1",
        "lxml==4.9.3"
    ]
    
    try:
        # Use sys.executable to ensure the correct python is used
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", "pip", "setuptools"], 
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        
        for package in requirements:
            print(f"   Installing {package}...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", package], 
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("   ✅ All dependencies installed successfully")
    except subprocess.CalledProcessError as e:
        print(f"   ❌ Error installing dependencies: {e}")
        print("   💡 Possible issues: permissions, missing system libraries, or Python version compatibility.")
        print("   💡 Try running: `python -m pip install -r requirements.txt` manually or install Python from python.org.")
        return False
    return True

def create_requirements_file():
    """สร้างไฟล์ requirements.txt"""
    print("📄 Creating requirements.txt...")
    
    requirements_content = """Flask==2.3.3
requests==2.31.0
beautifulsoup4==4.12.2
Jinja2==3.1.2
Werkzeug==2.3.7
MarkupSafe==2.1.3
itsdangerous==2.1.2
click==8.1.7
blinker==1.6.3
soupsieve==2.5
urllib3==2.0.7
lxml==4.9.3
reportlab==4.0.4
Pillow==10.0.1
"""
    with open("requirements.txt", "w") as f:
        f.write(requirements_content)
    print("   ✅ requirements.txt created")

def setup_database():
    """ตั้งค่าฐานข้อมูล SQLite"""
    print("🗄️ Setting up database...")
    try:
        conn = sqlite3.connect('scan_results.db')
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
        print("   ✅ Database setup complete")
    except Exception as e:
        print(f"   ❌ Error setting up database: {e}")
        return False
    return True

def main():
    """ฟังก์ชันหลักสำหรับเรียกใช้งานการตั้งค่าทั้งหมด"""
    print_banner()
    check_python_version()
    
    if not install_requirements():
        print("🛑 Setup failed due to dependency installation error. Please fix the issue and try again.")
        sys.exit(1)

    create_directories()
    create_wordlist()
    create_requirements_file()
    
    if not setup_database():
        print("🛑 Setup failed due to database configuration error. Please fix the issue and try again.")
        sys.exit(1)
    
    print("\n🎉 CyberShield setup completed successfully!")
    print("🚀 You can now run the application with: python app.py")

if __name__ == '__main__':
    main()
