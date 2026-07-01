# FinSecure: FinTech Digital Transaction Management System

FinSecure is a transaction management system tailored for Non-Banking Financial Organizations (NBFOs). It offers an immutable digital transaction ledger, automated interest billing accruals, and U.S. Rule Method loan repayments. Designed with robust session-based multi-role logins, the system ensures physical audit compliance (no physical deletions allowed on borrowers) and high financial precision.

---

## 🛠️ Technology Stack
*   **Backend:** Python 3.11 + Django 6.0
*   **Database:** MySQL 8.0 (integrated using PyMySQL client mocking)
*   **Frontend:** Vanilla HTML5, CSS3, and modern ES6+ JavaScript
*   **Authentication:** Custom Session-based Role authentication

---

## 🏗️ Project Architecture

![Project Architecture Diagram](project_architecture_diagram.png)

---

## 🚀 How to Run

### 1. Install Dependencies
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install django pymysql python-dotenv cryptography
```

### 2. Set Up MySQL Database
Initialize and start a local MySQL instance:
```powershell
"C:\Program Files\MySQL1\bin\mysqld.exe" --initialize-insecure --datadir="d:\Bharath-user\RVCE\Semester-2\FP\FP_project\.mysql_data"

"C:\Program Files\MySQL1\bin\mysqld.exe" --datadir="d:\Bharath-user\RVCE\Semester-2\FP\FP_project\.mysql_data" --innodb-data-home-dir="d:\Bharath-user\RVCE\Semester-2\FP\FP_project\.mysql_data" --innodb-log-group-home-dir="d:\Bharath-user\RVCE\Semester-2\FP\FP_project\.mysql_data" --innodb-undo-directory="d:\Bharath-user\RVCE\Semester-2\FP\FP_project\.mysql_data" --port=3306
```
Create the database:
```powershell
"C:\Program Files\MySQL1\bin\mysql.exe" -u root -h 127.0.0.1 -e "CREATE DATABASE IF NOT EXISTS fintech_db;"
```

### 3. Migrate and Seed Operators
Configure your MySQL credentials in a root `.env` file, then run:
```powershell
python manage.py migrate
python manage.py seed_operators
```
*   **Admin Operator:** `admin@ad.sca.in` / password: `qwerty`
*   **Employee Operator:** `emp1@em.sca.in` / password: `qwerty`

### 4. Run Server
```powershell
python manage.py runserver
```
Visit `http://127.0.0.1:8000/` to test.

### 5. Run Tests & Simulations
*   **Unit Tests:** `python manage.py test`
*   **Simulate Interest Accrual:** `python manage.py run_interest_accrual --date 2026-08-01`
