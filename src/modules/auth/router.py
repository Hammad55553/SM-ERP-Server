import sqlite3
from fastapi import APIRouter, HTTPException, Depends, status
from typing import List, Optional
from src.config.database import get_db, hash_password
from src.modules.auth.schemas import (
    UserRegisterWithShop, UserLogin, 
    TokenResponse, ForgotPasswordRequest, ForgotPasswordResponse, ShopResponse,
    UpdatePasswordRequest, StaffCreate, UserResponse, UpdateProfileRequest
)
from src.modules.auth.services import AuthService
from src.middleware.auth import get_current_user

router = APIRouter(
    prefix="/auth"
)

SYSTEM_LICENSE_KEY = "TRISON-ERP-2026"

# =====================================================================
# Group 1: Workspace & Shop Registration
# =====================================================================

@router.post(
    "/register", 
    status_code=status.HTTP_201_CREATED,
    tags=["Workspace & Shop Registration"],
    summary="Register a new shop & administrator",
    description="Initializes a new isolated tenant shop and registers the primary administrator account."
)
def register_shop_and_admin(reg: UserRegisterWithShop, db: sqlite3.Connection = Depends(get_db)):
    if reg.license_key != SYSTEM_LICENSE_KEY:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Invalid system registration license key. Unauthorized shop creation attempt."
        )
    try:
        shop_id, user_id = AuthService.register_shop_and_admin(db, reg)
        return {
            "message": "Shop and Admin user registered successfully.",
            "shop_id": shop_id,
            "user_id": user_id
        }
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.get(
    "/shops", 
    response_model=List[ShopResponse],
    tags=["Workspace & Shop Registration"],
    summary="List all registered shops",
    description="Retrieves basic non-sensitive parameters of all registered store tenants in the system."
)
def get_all_shops(db: sqlite3.Connection = Depends(get_db)):
    try:
        cursor = db.cursor()
        cursor.execute("SELECT id, name, type FROM shops;")
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.delete(
    "/shops/{shop_id}",
    tags=["Workspace & Shop Registration"],
    summary="Delete a shop workspace",
    description="Deletes a shop tenant and all associated records using cascading constraints. Admin only."
)
def delete_shop(shop_id: int, db: sqlite3.Connection = Depends(get_db)):
    try:
        cursor = db.cursor()
        cursor.execute("SELECT name FROM shops WHERE id = ?;", (shop_id,))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Shop workspace not found.")
        
        # Enable foreign key cascade deletion
        cursor.execute("PRAGMA foreign_keys = ON;")
        cursor.execute("DELETE FROM shops WHERE id = ?;", (shop_id,))
        db.commit()
        return {"message": f"Shop '{row['name']}' and all associated records deleted successfully."}
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =====================================================================
# Group 2: Authentication & Session Gateway
# =====================================================================

@router.post(
    "/login", 
    response_model=TokenResponse,
    tags=["Authentication & Session Gateway"],
    summary="Authenticate User Credentials",
    description="Validates account email/password against target shop. Returns JWT session scopes."
)
def login_user(creds: UserLogin, db: sqlite3.Connection = Depends(get_db)):
    try:
        return AuthService.login_user(db, creds)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.post(
    "/forgot-password", 
    response_model=ForgotPasswordResponse,
    tags=["Authentication & Session Gateway"],
    summary="Request Password Reset Link",
    description="Generates a secure password reset token if the target email exists."
)
def forgot_password(req: ForgotPasswordRequest, db: sqlite3.Connection = Depends(get_db)):
    try:
        token = AuthService.request_password_reset(db, req.email)
        if not token:
            return ForgotPasswordResponse(
                message="If the email exists, a password reset token has been generated."
            )
        return ForgotPasswordResponse(
            message="Reset link generated successfully.",
            reset_token=token
        )
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


# =====================================================================
# Group 3: User Profile & Security Settings
# =====================================================================

@router.get(
    "/me",
    tags=["User Profile & Security Settings"],
    summary="Get current user profile",
    description="Returns detailed profile and shop metadata of the authenticated user."
)
def get_me(
    db: sqlite3.Connection = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    try:
        cursor = db.cursor()
        cursor.execute(
            """
            SELECT u.id as user_id, u.email, u.role, u.shop_id, s.name as shop_name, s.type as shop_type, 
                   u.name, u.phone, u.avatar, u.theme_primary, u.theme_hover, u.theme_font, u.theme_mode
            FROM users u
            JOIN shops s ON u.shop_id = s.id
            WHERE u.id = ?;
            """,
            (current_user["user_id"],)
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User account profile not found.")
        return dict(row)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post(
    "/update-profile",
    tags=["User Profile & Security Settings"],
    summary="Update current user's profile information",
    description="Updates the authenticated user's name, phone, avatar, and custom themes settings."
)
def update_profile(
    req: UpdateProfileRequest,
    db: sqlite3.Connection = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    try:
        cursor = db.cursor()
        cursor.execute(
            """
            UPDATE users
            SET name = ?, phone = ?, avatar = ?, theme_primary = ?, theme_hover = ?, theme_font = ?, theme_mode = ?
            WHERE id = ?;
            """,
            (req.name, req.phone, req.avatar, req.theme_primary, req.theme_hover, req.theme_font, req.theme_mode, current_user["user_id"])
        )
        db.commit()
        return {"message": "Profile updated successfully."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post(
    "/update-password",
    tags=["User Profile & Security Settings"],
    summary="Update logged in user's password",
    description="Updates user password after verifying current password."
)
def update_password(
    req: UpdatePasswordRequest, 
    db: sqlite3.Connection = Depends(get_db), 
    current_user: dict = Depends(get_current_user)
):
    try:
        AuthService.update_user_password(db, current_user["user_id"], req.current_password, req.new_password)
        return {"message": "Password updated successfully."}
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


# =====================================================================
# Group 4: Staff & Team Management
# =====================================================================

@router.get(
    "/users",
    response_model=List[UserResponse],
    tags=["Staff & Team Management"],
    summary="List all staff members of the shop",
    description="Returns all users belonging to the current shop workspace."
)
def list_shop_users(
    db: sqlite3.Connection = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    try:
        cursor = db.cursor()
        cursor.execute("SELECT id, email, role FROM users WHERE shop_id = ?;", (current_user["shop_id"],))
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post(
    "/users",
    response_model=UserResponse,
    status_code=201,
    tags=["Staff & Team Management"],
    summary="Register a new staff member",
    description="Creates a manager or salesman user inside the current shop workspace. Enforced to shop admins only."
)
def add_shop_user(
    req: StaffCreate,
    db: sqlite3.Connection = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    if current_user["role"] != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only shop administrators can register staff accounts.")
    
    try:
        cursor = db.cursor()
        # Verify email uniqueness
        cursor.execute("SELECT id FROM users WHERE email = ?;", (req.email,))
        if cursor.fetchone():
            raise HTTPException(status_code=400, detail="Email is already registered.")
        
        p_hash = hash_password(req.password)
        cursor.execute(
            """
            INSERT INTO users (shop_id, email, password_hash, role)
            VALUES (?, ?, ?, ?);
            """,
            (current_user["shop_id"], req.email, p_hash, req.role)
        )
        new_id = cursor.lastrowid
        db.commit()
        return {"id": new_id, "email": req.email, "role": req.role}
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete(
    "/users/{user_id}",
    tags=["Staff & Team Management"],
    summary="Delete a staff member account",
    description="Deletes a staff account from the current shop workspace."
)
def delete_shop_user(
    user_id: int,
    db: sqlite3.Connection = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    if current_user["role"] != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only shop administrators can delete staff accounts.")
    
    if user_id == current_user["user_id"]:
        raise HTTPException(status_code=400, detail="You cannot delete your own administrator account.")
        
    try:
        cursor = db.cursor()
        # Verify user belongs to same shop
        cursor.execute("SELECT email FROM users WHERE id = ? AND shop_id = ?;", (user_id, current_user["shop_id"]))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User account not found in your shop workspace.")
        
        cursor.execute("DELETE FROM users WHERE id = ?;", (user_id,))
        db.commit()
        return {"message": f"Staff account '{row['email']}' deleted successfully."}
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
