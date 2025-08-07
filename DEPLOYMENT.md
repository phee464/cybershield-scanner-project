# 🚀 CyberShield Deployment Guide

 ## คู่มือ deployment สำหรับ production

## 📋 Quick Start

### 1️⃣ Automatic Setup (Recommended)
```bash
# Download and run setup script
python setup.py
```

### 2️⃣ Manual Setup
```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Create directories
mkdir -p wordlists reports static

# 3. Initialize database
python -c "from scanner import init_database; init_database()"

# 4. Start the application
python app.py
```

## 🌐 Production Deployment

### Using Gunicorn (Recommended)
```bash
# Install Gunicorn
pip install gunicorn

# Run with Gunicorn
gunicorn --bind 0.0.0.0:5000 --workers 4 app:app
```

### Using Docker
```dockerfile
FROM python:3.9-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

RUN mkdir -p wordlists reports static
RUN python -c "from scanner import init_database; init_database()"

EXPOSE 5000

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "4", "app:app"]
```

### Nginx Configuration
```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

## 🔧 Environment Configuration

### Environment Variables
```bash
export FLASK_ENV=production
export FLASK_SECRET_KEY=your-secret-key-here
export DATABASE_URL=sqlite:///scan_results.db
export MAX_THREADS=20
export REPORT_PATH=/app/reports
```

### Configuration File (config.py)
```python
import os

class Config:
    SECRET_KEY = os.environ.get('FLASK_SECRET_KEY') or 'dev-secret-key'
    DATABASE_URL = os.environ.get('DATABASE_URL') or 'sqlite:///scan_results.db'
    MAX_THREADS = int(os.environ.get('MAX_THREADS', 10))
    REPORT_PATH = os.environ.get('REPORT_PATH', 'reports')
```

## 🗄️ Database Configuration

### SQLite (Default)
```python
# Automatic setup - no configuration needed
DATABASE_URL = "sqlite:///scan_results.db"
```

### PostgreSQL
```python
# Install psycopg2
pip install psycopg2-binary

# Configuration
DATABASE_URL = "postgresql://user:password@localhost/cybershield"
```

### MySQL
```python
# Install MySQL connector
pip install mysql-connector-python

# Configuration  
DATABASE_URL = "mysql://user:password@localhost/cybershield"
```

## 🔐 Security Hardening

### Application Security
```python
# app.py additions
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

# Rate limiting
limiter = Limiter(
    app,
    key_func=get_remote_address,
    default_limits=["100 per hour"]
)

@app.route('/scan', methods=['POST'])
@limiter.limit("10 per minute")
def start_scan():
    # Existing code
    pass
```

### Firewall Rules
```bash
# Allow only necessary ports
ufw allow 22    # SSH
ufw allow 80    # HTTP
ufw allow 443   # HTTPS
ufw enable
```

### SSL/TLS Setup (Let's Encrypt)
```bash
# Install Certbot
sudo apt install certbot python3-certbot-nginx

# Get certificate
sudo certbot --nginx -d your-domain.com

# Auto-renewal
sudo crontab -e
# Add: 0 12 * * * /usr/bin/certbot renew --quiet
```

## 📊 Monitoring & Logging

### Application Logging
```python
import logging
from logging.handlers import RotatingFileHandler

if not app.debug:
    file_handler = RotatingFileHandler(
        'logs/cybershield.log', 
        maxBytes=10240000, 
        backupCount=10
    )
    file_handler.setFormatter(logging.Formatter(
        '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
    ))
    file_handler.setLevel(logging.INFO)
    app.logger.addHandler(file_handler)
```

### System Monitoring
```bash
# Install monitoring tools
sudo apt install htop iotop nethogs

# Monitor resources
htop           # CPU and memory
iotop          # Disk I/O
nethogs        # Network usage
```

## 🔄 Backup Strategy

### Database Backup
```bash
#!/bin/bash
# backup_db.sh

DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/backups"
DB_FILE="scan_results.db"

# Create backup
cp $DB_FILE $BACKUP_DIR/scan_results_$DATE.db

# Keep only last 30 days
find $BACKUP_DIR -name "scan_results_*.db" -mtime +30 -delete

echo "Database backup completed: $BACKUP_DIR/scan_results_$DATE.db"
```

### Automated Backup Cron
```bash
# Add to crontab
0 2 * * * /path/to/backup_db.sh
```

## 🔧 Performance Optimization

### Application Optimization
```python
# Use connection pooling
from sqlalchemy import create_engine
from sqlalchemy.pool import QueuePool

engine = create_engine(
    DATABASE_URL,
    poolclass=QueuePool,
    pool_size=20,
    max_overflow=30
)
```

### System Optimization
```bash
# Increase file descriptors
echo "* soft nofile 65536" >> /etc/security/limits.conf
echo "* hard nofile 65536" >> /etc/security/limits.conf

# Optimize network settings
echo "net.core.somaxconn = 1024" >> /etc/sysctl.conf
echo "net.ipv4.tcp_max_syn_backlog = 1024" >> /etc/sysctl.conf
sysctl -p
```

## 🐛 Troubleshooting

### Common Issues

#### Port Already in Use
```bash
# Find process using port 5000
sudo lsof -i :5000

# Kill process
sudo kill -9 <PID>
```

#### Permission Denied
```bash
# Fix file permissions
chmod +x run_cybershield.sh
chmod 755 scanner.py app.py
```

#### Database Connection Error
```bash
# Check database file
ls -la scan_results.db

# Reset database
rm scan_results.db
python -c "from scanner import init_database; init_database()"
```

#### Memory Issues
```bash
# Monitor memory usage
free -m
ps aux --sort=-%mem | head

# Restart application if needed
sudo systemctl restart cybershield
```

### Log Analysis
```bash
# View application logs
tail -f logs/cybershield.log

# Search for errors
grep -i error logs/cybershield.log

# Monitor real-time logs
journalctl -u cybershield -f
```

## 📈 Scaling

### Horizontal Scaling
```yaml
# docker-compose.yml
version: '3.8'

services:
  cybershield-app:
    build: .
    ports:
      - "5000-5003:5000"
    environment:
      - DATABASE_URL=postgresql://user:pass@db:5432/cybershield
    depends_on:
      - db
    deploy:
      replicas: 4

  db:
    image: postgres:13
    environment:
      POSTGRES_DB: cybershield
      POSTGRES_USER: user
      POSTGRES_PASSWORD: password
    volumes:
      - postgres_data:/var/lib/postgresql/data

  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
    depends_on:
      - cybershield-app
```

### Load Balancing with Nginx
```nginx
upstream cybershield_servers {
    server 127.0.0.1:5000;
    server 127.0.0.1:5001;
    server 127.0.0.1:5002;
    server 127.0.0.1:5003;
}

server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://cybershield_servers;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

## 🔐 Authentication & Authorization

### Basic Authentication
```python
from flask_httpauth import HTTPBasicAuth
from werkzeug.security import generate_password_hash, check_password_hash

auth = HTTPBasicAuth()

users = {
    "admin": generate_password_hash("secure_password_here")
}

@auth.verify_password
def verify_password(username, password):
    if username in users and check_password_hash(users.get(username), password):
        return username

@app.route('/scan', methods=['POST'])
@auth.login_required
def start_scan():
    # Existing code
    pass
```

### JWT Authentication
```python
import jwt
from functools import wraps

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization')
        if not token:
            return jsonify({'message': 'Token is missing!'}), 401
        try:
            data = jwt.decode(token, app.config['SECRET_KEY'], algorithms=["HS256"])
        except:
            return jsonify({'message': 'Token is invalid!'}), 401
        return f(*args, **kwargs)
    return decorated
```

## 🌍 Multi-Language Support

### Internationalization Setup
```python
from flask_babel import Babel, gettext

babel = Babel(app)

@babel.localeselector
def get_locale():
    return request.args.get('lang', 'en')

# In templates
{{ _('Scan Complete') }}
```

## 📱 API Documentation

### Swagger/OpenAPI Integration
```python
from flask_restx import Api, Resource

api = Api(app, doc='/docs/')

@api.route('/scan')
class ScanAPI(Resource):
    def post(self):
        """Start a new security scan"""
        # Implementation
        pass
```

## ✅ Testing

### Unit Tests
```python
import unittest
from app import app

class CyberShieldTestCase(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
    
    def test_index(self):
        response = self.app.get('/')
        self.assertEqual(response.status_code, 200)
    
    def test_scan_endpoint(self):
        response = self.app.post('/scan', 
            json={'url': 'https://example.com', 'scan_types': ['sqli']}
        )
        self.assertEqual(response.status_code, 200)

if __name__ == '__main__':
    unittest.main()
```

### Integration Tests
```bash
# Install testing tools
pip install pytest pytest-flask

# Run tests
pytest tests/
```

---

## 🎯 Summary

CyberShield can be deployed in various environments:

1. **Development**: Simple `python app.py`
2. **Production**: Gunicorn + Nginx + SSL
3. **Containerized**: Docker + Docker Compose
4. **Scaled**: Load balancers + Multiple instances

Choose the deployment method that best fits your requirements and security needs.

**Remember**: Always follow security best practices and keep your system updated!

---

 Check the [README.md](README.md) or open an issue on GitHub.