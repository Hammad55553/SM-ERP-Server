import sqlite3
import os
from typing import Generator

# We will use hashlib for fast secure PBKDF2 password hashing without requiring external bcrypt/argon2 C binaries
import hashlib
import binascii

DB_PATH = os.environ.get("DATABASE_PATH", "sm_erp.db")

def hash_password(password: str) -> str:
    """Helper method to generate secure PBKDF2 hash for passwords."""
    salt = hashlib.sha256(os.urandom(60)).hexdigest().encode('ascii')
    pwdhash = hashlib.pbkdf2_hmac('sha512', password.encode('utf-8'), salt, 100000)
    pwdhash = binascii.hexlify(pwdhash)
    return (salt + pwdhash).decode('ascii')

def verify_password(stored_password: str, provided_password: str) -> bool:
    """Helper method to verify a password hash against a provided password."""
    salt = stored_password[:64].encode('ascii')
    stored_hash = stored_password[64:]
    pwdhash = hashlib.pbkdf2_hmac('sha512', provided_password.encode('utf-8'), salt, 100000)
    pwdhash = binascii.hexlify(pwdhash).decode('ascii')
    return pwdhash == stored_hash

def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def get_db() -> Generator[sqlite3.Connection, None, None]:
    conn = get_db_connection()
    try:
        yield conn
    finally:
        conn.close()

def init_db() -> None:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("PRAGMA foreign_keys = ON;")
    
    # 1. Create Shops Table (Tenant Isolation)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS shops (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            type TEXT NOT NULL DEFAULT 'branch'
        );
    """)

    # 2. Create Users Table with Roles (Admin, Staff, Salesman)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            shop_id INTEGER NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT CHECK(role IN ('admin', 'staff', 'salesman')) NOT NULL DEFAULT 'salesman',
            name TEXT,
            phone TEXT,
            avatar TEXT,
            FOREIGN KEY (shop_id) REFERENCES shops (id) ON DELETE CASCADE
        );
    """)
    
    # 3. Create Invoices Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sales_invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            shop_id INTEGER NOT NULL,
            invoice_number TEXT UNIQUE NOT NULL,
            customer_name TEXT NOT NULL,
            amount REAL NOT NULL,
            status TEXT NOT NULL,
            date TEXT NOT NULL,
            FOREIGN KEY (shop_id) REFERENCES shops (id) ON DELETE CASCADE
        );
    """)

    # 3b. Create Purchase Invoices Table for Inter-Shop Mirroring
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS purchase_invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            shop_id INTEGER NOT NULL,
            invoice_number TEXT NOT NULL,
            supplier_name TEXT NOT NULL,
            amount REAL NOT NULL,
            status TEXT NOT NULL,
            date TEXT NOT NULL,
            FOREIGN KEY (shop_id) REFERENCES shops (id) ON DELETE CASCADE
        );
    """)
    
    # 4. Create Customers Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            shop_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            email TEXT,
            phone TEXT,
            balance REAL DEFAULT 0.0,
            FOREIGN KEY (shop_id) REFERENCES shops (id) ON DELETE CASCADE
        );
    """)

    # 5. Create Payments Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            shop_id INTEGER NOT NULL,
            payment_number TEXT UNIQUE NOT NULL,
            customer_name TEXT NOT NULL,
            amount REAL NOT NULL,
            method TEXT NOT NULL,
            date TEXT NOT NULL,
            FOREIGN KEY (shop_id) REFERENCES shops (id) ON DELETE CASCADE
        );
    """)

    # 6. Create Journal Entries Table (Tenant Isolated)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS journal_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            shop_id INTEGER NOT NULL,
            voucher_id TEXT NOT NULL UNIQUE,
            posting_date TEXT NOT NULL,
            narration TEXT NOT NULL,
            total_debit REAL NOT NULL,
            total_credit REAL NOT NULL,
            FOREIGN KEY (shop_id) REFERENCES shops (id) ON DELETE CASCADE
        );
    """)

    # 7. Create Journal Entry Items Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS journal_entry_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            journal_entry_id INTEGER NOT NULL,
            account_name TEXT NOT NULL,
            party_type TEXT,
            party_name TEXT,
            debit_amount REAL NOT NULL DEFAULT 0.0,
            credit_amount REAL NOT NULL DEFAULT 0.0,
            FOREIGN KEY (journal_entry_id) REFERENCES journal_entries (id) ON DELETE CASCADE
        );
    """)

    # Dynamic migrations to handle incremental schema changes without database resets
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN name TEXT;")
    except sqlite3.OperationalError:
        pass
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN phone TEXT;")
    except sqlite3.OperationalError:
        pass
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN avatar TEXT;")
    except sqlite3.OperationalError:
        pass
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN theme_primary TEXT;")
    except sqlite3.OperationalError:
        pass
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN theme_hover TEXT;")
    except sqlite3.OperationalError:
        pass
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN theme_font TEXT;")
    except sqlite3.OperationalError:
        pass
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN theme_mode TEXT;")
    except sqlite3.OperationalError:
        pass

    conn.commit()
    conn.close()
    print("SQLite Database schemas initialized successfully.")
