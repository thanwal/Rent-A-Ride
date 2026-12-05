-- database/schema.sql

-- 1. Students Table (Base for both Renters and Providers)
CREATE TABLE IF NOT EXISTS users (
    student_id SERIAL PRIMARY KEY,
    mnit_email VARCHAR(120) UNIQUE NOT NULL CHECK (mnit_email ~* '^[a-zA-Z0-9._%+-]+@mnit\.ac\.in$'),
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(100),
    mobile_number VARCHAR(20),
    wallet_balance NUMERIC(10, 2) DEFAULT 0.00 CHECK (wallet_balance >= 0),
    total_earnings NUMERIC(10, 2) DEFAULT 0.00,
    is_blocked BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Admins Table
CREATE TABLE IF NOT EXISTS admins (
    admin_id SERIAL PRIMARY KEY,
    admin_email VARCHAR(120) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL
);

-- 3. Cycle Stands Table (With coordinates for Leaflet map)
CREATE TABLE IF NOT EXISTS cycle_stands (
    stand_id SERIAL PRIMARY KEY,
    location_name VARCHAR(100) UNIQUE NOT NULL,
    max_capacity INT NOT NULL CHECK (max_capacity > 0),
    current_inventory INT DEFAULT 0 CHECK (current_inventory >= 0 AND current_inventory <= max_capacity),
    lat DOUBLE PRECISION NOT NULL,
    lng DOUBLE PRECISION NOT NULL
);

-- 4. Cycles Table
CREATE TABLE IF NOT EXISTS cycles (
    cycle_id SERIAL PRIMARY KEY,
    owner_id INT REFERENCES users(student_id) ON DELETE SET NULL, -- NULL = Campus-owned
    stand_id INT REFERENCES cycle_stands(stand_id) ON DELETE SET NULL, -- NULL = In_Transit
    status VARCHAR(20) DEFAULT 'Available' CHECK (status IN ('Available', 'In_Transit', 'Maintenance', 'Owner_Use')),
    model_name VARCHAR(120),
    frame_tag VARCHAR(50),
    damage_note TEXT
);

-- 5. Rental Transactions Table
CREATE TABLE IF NOT EXISTS rental_transactions (
    transaction_id SERIAL PRIMARY KEY,
    renter_id INT NOT NULL REFERENCES users(student_id),
    cycle_id INT NOT NULL REFERENCES cycles(cycle_id),
    pickup_stand_id INT NOT NULL REFERENCES cycle_stands(stand_id),
    dropoff_stand_id INT REFERENCES cycle_stands(stand_id),
    start_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    end_time TIMESTAMP,
    cost NUMERIC(10, 2) DEFAULT 0.00,
    status VARCHAR(20) DEFAULT 'Ongoing' CHECK (status IN ('Ongoing', 'Completed')),
    damage_reported BOOLEAN DEFAULT FALSE,
    damage_note TEXT
);

-- Idempotent migrations for pre-existing database volumes
ALTER TABLE users
    ADD COLUMN IF NOT EXISTS full_name VARCHAR(100),
    ADD COLUMN IF NOT EXISTS mobile_number VARCHAR(20);

ALTER TABLE cycles
    ADD COLUMN IF NOT EXISTS model_name VARCHAR(120),
    ADD COLUMN IF NOT EXISTS frame_tag VARCHAR(50),
    ADD COLUMN IF NOT EXISTS damage_note TEXT;

ALTER TABLE rental_transactions
    ADD COLUMN IF NOT EXISTS damage_reported BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS damage_note TEXT;

-- Seed initial MNIT Cycle Stands
INSERT INTO cycle_stands (location_name, max_capacity, current_inventory, lat, lng)
VALUES 
    ('Hostel 1', 20, 2, 26.8635, 75.8120),
    ('Main Gate', 15, 1, 26.8610, 75.8090),
    ('Library', 25, 0, 26.8645, 75.8135)
ON CONFLICT (location_name) DO NOTHING;