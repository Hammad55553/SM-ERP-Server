from pydantic import BaseModel, Field, EmailStr
from typing import Optional

class ShopBase(BaseModel):
    name: str = Field(..., description="Unique legal name of the shop", example="Model Town Autos")
    type: str = Field("branch", description="Shop category (headquarters or branch)", example="branch")

class ShopCreate(ShopBase):
    pass

class ShopResponse(ShopBase):
    id: int

    class Config:
        from_attributes = True

class UserBase(BaseModel):
    email: EmailStr = Field(..., description="Primary email address", example="john@doe.com")
    role: str = Field("salesman", description="User role boundary (admin, staff, salesman)", example="salesman")

class UserRegister(UserBase):
    shop_id: int = Field(..., description="Target shop ID this user belongs to")
    password: str = Field(..., min_length=6, description="Password (min 6 characters)", example="secret123")

class UserRegisterWithShop(UserBase):
    """Payload to register a new shop along with its primary administrator account."""
    shop_name: str = Field(..., description="Name of the new shop to create")
    shop_type: str = Field("branch", description="Type of the shop (headquarters/branch)")
    password: str = Field(..., min_length=6, description="Admin password", example="admin123")
    license_key: str = Field(..., description="System Registration License Key to authorize shop creation")

class UserLogin(BaseModel):
    email: EmailStr = Field(..., description="Account email", example="admin@trison.com")
    password: str = Field(..., description="Account password", example="admin123")
    shop_id: int = Field(..., description="Target shop ID this user belongs to")

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    shop_id: int
    shop_name: str

class ForgotPasswordRequest(BaseModel):
    email: EmailStr = Field(..., description="Email associated with the account")

class ForgotPasswordResponse(BaseModel):
    message: str
    reset_token: Optional[str] = None

class UpdatePasswordRequest(BaseModel):
    current_password: str = Field(..., description="The current active password")
    new_password: str = Field(..., min_length=6, description="The new password (min 6 characters)")

class StaffCreate(BaseModel):
    email: EmailStr = Field(..., description="Staff email address")
    password: str = Field(..., min_length=6, description="Password (min 6 characters)")
    role: str = Field("salesman", description="Staff role (admin, staff or salesman)")

class UserResponse(BaseModel):
    id: int
    email: EmailStr
    role: str

class UpdateProfileRequest(BaseModel):
    name: Optional[str] = Field(None, description="User full name")
    phone: Optional[str] = Field(None, description="User phone number")
    avatar: Optional[str] = Field(None, description="Base64 encoded avatar image data URI")
    theme_primary: Optional[str] = Field(None, description="Primary accent color hex")
    theme_hover: Optional[str] = Field(None, description="Hover accent color hex")
    theme_font: Optional[str] = Field(None, description="Active typography font family")
    theme_mode: Optional[str] = Field(None, description="Visual mode: light, dark, system")



