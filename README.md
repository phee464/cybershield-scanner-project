# ⚡ CyberShield Ultra Fast - Web Vulnerability Scanner

## สแกนเว็บไว ปลอดภัย UI สวย ใช้งานง่าย

**CyberShield Ultra Fast** คือระบบ Web Vulnerability Scanner ที่ออกแบบมาเพื่อความเร็ว ความแม่นยำ และประสบการณ์ผู้ใช้ที่ดีที่สุด เหมาะสำหรับโชว์ผลงานสาย Cybersecurity, Web Security หรือใช้จริงในองค์กร/การเรียนรู้

---

## ฟีเจอร์เด่น

- **สแกนช่องโหว่ยอดนิยม**  
  ตรวจจับช่องโหว่สำคัญของเว็บ เช่น  
  • SQL Injection (SQLi)  
  • Cross-Site Scripting (XSS)  
  • Directory/Path Discovery  
  • Local File Inclusion (LFI)  
  • Authentication Bypass  
  • CSRF  
  • SSL/TLS Misconfiguration

- **UI/UX ทันสมัย**  
  • ดีไซน์ Glassmorphism, สีสันสดใส, Animation ลื่นไหล  
  • Responsive รองรับทุกอุปกรณ์  
  • Real-time Progress Bar, Loading, Alert, Badge

- **รายงานครบ**  
  • ดาวน์โหลดผลลัพธ์เป็น HTML, PDF, JSON  
  • สรุปสถิติช่องโหว่ที่พบ พร้อมรายละเอียด

- **บันทึกประวัติอัตโนมัติ**  
  • เก็บข้อมูลการสแกนทั้งหมดใน SQLite Database  
  • เรียกดูประวัติย้อนหลังได้

- **แจ้งเตือน/แนะนำเมื่อเกิดปัญหา**  
  • ระบบ error handling ครอบคลุม  
  • แนะนำวิธีแก้ไขเมื่อเกิดข้อผิดพลาด

- **ติดตั้งง่าย ใช้งานไว**  
  • มี setup.py สำหรับติดตั้ง dependencies อัตโนมัติ  
  • รองรับการ deploy ทั้ง development และ production

---

## วิธีใช้งาน

1. **ติดตั้ง dependencies อัตโนมัติ**
   ```bash
   python setup.py
   ```
   หรือ ติดตั้งเองด้วย
   ```bash
   pip install -r requirements.txt
   ```

2. **รันเซิร์ฟเวอร์**
   ```bash
   python app.py
   ```

3. **เปิดเบราว์เซอร์**  
   ไปที่ [http://localhost:5000](http://localhost:5000)

4. **เริ่มสแกน**
   - กรอก URL เป้าหมาย
   - เลือกประเภทการสแกน (เลือกได้หลายแบบ)
   - กด "Start Security Scan"

5. **ดูผลลัพธ์แบบ Real-time**
   - เห็น progress และผลลัพธ์ทันที
   - ดาวน์โหลดรายงานได้ทันที (HTML, PDF, JSON)
   - ดูประวัติการสแกนย้อนหลัง

---

## จุดเด่น UI/UX

- ปุ่ม, การ์ด, Progress bar, Alert, Badge มี Animation
- Loading Spinner และ Progress bar มีเอฟเฟกต์พิเศษ
- ผลลัพธ์แต่ละรายการ Slide-in, มีเอฟเฟกต์เมื่อ hover
- รองรับ Responsive Design ใช้งานได้ดีทั้งบนมือถือและ Desktop
- สีสันและดีไซน์สมัยใหม่ (Glassmorphism + Neon)

---

## โครงสร้างโปรเจกต์

```
web_vulnerability_scanner/
├── app.py           # Flask web app (UI+API)
├── scanner.py       # Core scanning engine (Python)
├── setup.py         # ติดตั้ง dependencies อัตโนมัติ
├── requirements.txt # รายการ dependencies
├── reports/         # รายงานที่สร้าง (HTML, PDF)
├── screenshots/     # ภาพหน้าจอ UI
├── wordlists/       # รายการ directory สำหรับสแกน
└── scan_results.db  # ฐานข้อมูล SQLite
```
- **app.py**: ส่วนติดต่อผู้ใช้ (UI) และ API (Flask)
- **scanner.py**: กลไกการสแกนเว็บ (Python)
- **setup.py**: ติดตั้ง dependencies อัตโนมัติ
- **reports/**: เก็บไฟล์รายงานที่สร้าง
- **scan_results.db**: ฐานข้อมูล SQLite สำหรับบันทึกประวัติ

---

## ตัวอย่างหน้าจอ

| Main Page | Scanning | Results | History | API Status |
|-----------|----------|---------|---------|------------|
| ![main](screenshots/main_page.png) | ![scan](screenshots/scanning_page.png) | ![res](screenshots/results_page.png) | ![his](screenshots/history_page.png) | ![api](screenshots/api_status.png) |

- **Main Page**: หน้าแรก UI สวยงาม, กรอก URL และเลือกประเภทการสแกน
- **Scanning**: แสดง progress bar, loading animation, สถานะ real-time
- **Results**: สรุปผลลัพธ์ช่องโหว่, สถิติ, ดาวน์โหลดรายงาน
- **History**: ดูประวัติการสแกนย้อนหลัง
- **API Status**: ตรวจสอบสถานะระบบผ่าน API

---

## เทคนิค/สถาปัตยกรรม

- **Backend**: Python (Flask), ThreadPoolExecutor, Subprocess, SQLite
- **Frontend**: HTML5, CSS3 (Glassmorphism, Neon), JavaScript (AJAX, Animation)
- **Report Generation**: HTML, PDF, JSON
- **Database**: SQLite (รองรับ PostgreSQL/MySQL ใน production)
- **Error Handling**: ครอบคลุมทุกจุด, แจ้งเตือนผู้ใช้ทันที
- **Security**: ป้องกัน input ผิดปกติ, รองรับการ deploy แบบ production (Gunicorn, Docker, Nginx)
- **Testing**: มี test endpoint และ script สำหรับตรวจสอบระบบ

---


> **CyberShield Ultra Fast** – ระบบสแกนเว็บที่ทั้งเร็ว สวย และใช้งานง่าย เหมาะกับการนำเสนอผลงานสาย Cybersecurity และ Web Application Security

---

ถ้าต้องการรายละเอียดเชิงเทคนิคหรือคู่มือ deploy production ดูไฟล์ `DEPLOYMENT.md` เพิ่มเติม
