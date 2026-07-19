import os
import json
import base64
import hmac
import hashlib
import sqlite3
from typing import Tuple, Optional
from src.config.database import hash_password, verify_password
from src.modules.auth.schemas import UserRegisterWithShop, UserLogin

JWT_SECRET = os.environ.get("JWT_SECRET", "supersecretjwtkeyforempisolations")

def base64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode('utf-8').replace('=', '')

def base64url_decode(data: str) -> bytes:
    padding = '=' * (4 - len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)

def create_jwt(payload: dict) -> str:
    """Generates standard JWT token using HMAC-SHA256 signature."""
    header = {"alg": "HS256", "typ": "JWT"}
    header_b64 = base64url_encode(json.dumps(header).encode('utf-8'))
    payload_b64 = base64url_encode(json.dumps(payload).encode('utf-8'))
    signature_input = f"{header_b64}.{payload_b64}".encode('utf-8')
    signature = hmac.new(JWT_SECRET.encode('utf-8'), signature_input, hashlib.sha256).digest()
    signature_b64 = base64url_encode(signature)
    return f"{header_b64}.{payload_b64}.{signature_b64}"

def decode_jwt(token: str) -> dict:
    """Decodes and cryptographically verifies the signature of a JWT token."""
    parts = token.split('.')
    if len(parts) != 3:
        raise ValueError("Invalid JWT format")
    header_b64, payload_b64, signature_b64 = parts
    signature_input = f"{header_b64}.{payload_b64}".encode('utf-8')
    expected_signature = hmac.new(JWT_SECRET.encode('utf-8'), signature_input, hashlib.sha256).digest()
    expected_signature_b64 = base64url_encode(expected_signature)
    if not hmac.compare_digest(signature_b64, expected_signature_b64):
        raise ValueError("JWT Signature validation failed")
    return json.loads(base64url_decode(payload_b64).decode('utf-8'))

class AuthService:
    @staticmethod
    def register_shop_and_admin(conn: sqlite3.Connection, reg: UserRegisterWithShop) -> Tuple[int, int]:
        """Creates a new shop tenant along with its primary Admin user account."""
        cursor = conn.cursor()
        try:
            # 1. Create Shop
            cursor.execute(
                "INSERT INTO shops (name, type) VALUES (?, ?);",
                (reg.shop_name, reg.shop_type)
            )
            shop_id = cursor.lastrowid

            # 2. Create primary Admin User
            p_hash = hash_password(reg.password)
            cursor.execute(
                """
                INSERT INTO users (shop_id, email, password_hash, role)
                VALUES (?, ?, ?, ?);
                """,
                (shop_id, reg.email, p_hash, "admin")
            )
            user_id = cursor.lastrowid
            
            conn.commit()
            return shop_id, user_id
        except sqlite3.IntegrityError as e:
            conn.rollback()
            raise ValueError("Shop name or Email is already registered.")
        except Exception as e:
            conn.rollback()
            raise e

    @staticmethod
    def login_user(conn: sqlite3.Connection, creds: UserLogin) -> dict:
        """Verifies password credentials, loads shop context and returns JWT access details."""
        cursor = conn.cursor()
        
        # Load user and their associated shop details
        cursor.execute(
            """
            SELECT u.id, u.shop_id, u.password_hash, u.role, s.name as shop_name
            FROM users u
            JOIN shops s ON u.shop_id = s.id
            WHERE u.email = ? AND u.shop_id = ?;
            """,
            (creds.email, creds.shop_id)
        )
        row = cursor.fetchone()
        
        if not row:
            raise ValueError("Invalid email, password, or shop selection.")
        
        if not verify_password(row["password_hash"], creds.password):
            raise ValueError("Invalid email or password.")
        
        # Issue JWT with Tenant scope details
        token_payload = {
            "user_id": row["id"],
            "shop_id": row["shop_id"],
            "role": row["role"],
            "email": creds.email
        }
        token = create_jwt(token_payload)
        
        return {
            "access_token": token,
            "token_type": "bearer",
            "role": row["role"],
            "shop_id": row["shop_id"],
            "shop_name": row["shop_name"]
        }

    @staticmethod
    def request_password_reset(conn: sqlite3.Connection, email: str) -> Optional[str]:
        """Checks if email exists and issues a temporary password reset token link."""
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE email = ?;", (email,))
        row = cursor.fetchone()
        if not row:
            return None
        
        # Generate token containing reset scope
        reset_payload = {
            "reset_email": email,
            "scope": "password_reset"
        }
        return create_jwt(reset_payload)

    @staticmethod
    def update_user_password(conn: sqlite3.Connection, user_id: int, current_pwd: str, new_pwd: str) -> None:
        """Verifies current password and updates it to the new hashed password."""
        cursor = conn.cursor()
        cursor.execute("SELECT password_hash FROM users WHERE id = ?;", (user_id,))
        row = cursor.fetchone()
        if not row:
            raise ValueError("User account not found.")
        
        if not verify_password(row["password_hash"], current_pwd):
            raise ValueError("Incorrect current password.")
        
        new_hash = hash_password(new_pwd)
        cursor.execute("UPDATE users SET password_hash = ? WHERE id = ?;", (new_hash, user_id))
        conn.commit()
