# 🚲 Rent-A-Ride — Campus Cycle Rental & P2P Sharing Platform

**Rent-A-Ride** is a full-stack, object-oriented campus mobility and peer-to-peer (P2P) bicycle sharing web application built for **MNIT Jaipur**. Students can locate available cycles across campus stands on an interactive live map, unlock rides via a digital wallet, or list their own bicycles to earn passive income.

## Features

* **Campus-Verified OTP Auth:** Exclusive registration and login for `@mnit.ac.in` email addresses with 5-minute Redis-backed OTP verification, password reset via OTP, and stateless JWT authentication (with Redis token blacklisting on logout).

* **Interactive Live Stand Map:** Leaflet.js map displaying real-time cycle inventory and dock availability across campus stands (Dean Gate, VLTC Back Porch, ECE Department, Aurobindo Hostel, and Back Gate).

* **Tiered UTC Fare Engine & Digital Wallet:** Real-time trip timer with a flat **₹20.00** charge for the first hour and **₹10.00/hour** pro-rated afterward. Enforces a minimum ₹20.00 wallet balance before unlocking a cycle.

* **Peer-to-Peer (P2P) Provider Hub:** Students can list personal cycles at campus stands, earn an **80% revenue share** on every completed ride (with 20% retained for platform maintenance), and toggle `Owner_Use` mode for personal rides.

* **Automated Damage Reporting & Locking:** Riders can report mechanical issues during drop-off, automatically moving the cycle into a `Maintenance` state to block future bookings until repaired by the owner or an admin.

* **Admin Governance Dashboard (`/admin`):** Manage campus cycle stands (coordinates & dock capacities), monitor fleet status, and moderate student accounts.

## Architecture & Design

The backend is structured around a decoupled four-layer architecture (**Presentation → REST Controllers → Domain Models → Repositories & Persistence**):

* **Domain Models (`/models`):** Pure Python OOP classes (`Student`, `Renter`, `Provider`, `Admin`, `CycleStand`, `Cycle`, and `RentalTransaction`) encapsulating business invariants like dock capacity checks, minimum balance validation, and tiered fare math.

* **Role Polymorphism & Inheritance:** `Renter` and `Provider` inherit shared identity and wallet state from the base `Student` class, allowing a single account to seamlessly rent and lend bicycles.

* **Cycle Lifecycle State Machine:** `Cycle.update_status()` enforces valid transitions across `Available`, `In_Transit`, `Maintenance`, and `Owner_Use`.

* **Repository Pattern (`/database`):** Isolates all PostgreSQL queries and object hydration inside dedicated repository classes, keeping REST controllers free of raw SQL.

## Tech Stack

* **Backend:** Python 3, Flask, PyJWT, `psycopg2-binary`, Gunicorn

* **Database & Cache:** PostgreSQL 16, Redis 7

* **Frontend:** HTML5, CSS3, Vanilla JavaScript, Leaflet.js

## Project Structure

```
Rent-A-Ride/
├── app.py                  # Flask entry point & blueprint registration
├── config.py               # Database, Redis, JWT, and SMTP configuration
├── controllers/            # REST API routes (auth, rentals, provider, admin)
├── models/                 # OOP domain models & state machine logic
├── database/
│   ├── schema.sql          # PostgreSQL tables, constraints, and indexes
│   ├── db_connection.py    # Connection management & cursor context manager
│   └── repositories.py     # Data-access layer & subclass hydration
├── templates/              # Student portal & admin dashboard HTML views
└── static/                 # Stylesheets, client-side JS, and map assets

```

## Quickstart

### 1. Prerequisites

* Python 3.10+

* PostgreSQL 16+

* Redis 7+

### 2. Configure Database & Cache

Start PostgreSQL and Redis, create the database, and load the schema:

```
sudo systemctl enable --now postgresql redis-server
sudo -u postgres psql -c "ALTER USER postgres WITH PASSWORD 'postgres';"
sudo -u postgres psql -c "CREATE DATABASE mnit_cycles;"
sudo -u postgres psql -d mnit_cycles < database/schema.sql

```

Update `config.py` with your PostgreSQL password, JWT secret key, and Gmail SMTP app password for OTP emails.

### 3. Install Dependencies

```
python3 -m venv venv
source venv/bin/activate
pip install flask PyJWT psycopg2-binary redis python-dotenv flask-cors gunicorn

```

### 4. Seed Admin Account

```
python3 -c '
from werkzeug.security import generate_password_hash
from database.db_connection import get_db_cursor

pw = generate_password_hash("admin123")
with get_db_cursor(commit=True) as cur:
    cur.execute("""
        INSERT INTO admins (admin_email, password_hash)
        VALUES (%s, %s)
        ON CONFLICT (admin_email) DO UPDATE SET password_hash = EXCLUDED.password_hash
    """, ("admin@mnit.ac.in", pw))
print("Admin seeded: admin@mnit.ac.in / admin123")
'

```

### 5. Start the Server

```
# Development
python3 app.py

# Production (Gunicorn)
gunicorn -w 1 --threads 4 -b 0.0.0.0:5000 app:app

```

Open `http://localhost:5000` for the student portal and `http://localhost:5000/admin` for the admin dashboard.

## Authors

* **Abhishek Meena** — System Design, Database Schema, Domain Models & Backend Architecture

* **AI (Gemini)** — Frontend UI (`HTML / CSS / JS / Leaflet Map`)