import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from src.config.database import init_db
from src.modules.accounting.router import router as accounting_router
from src.modules.auth.router import router as auth_router

# Initialize database schema and seeds
init_db()

app = FastAPI(
    title="SM-ERP API Gateway",
    description="High-Performance Python FastAPI Gateway Backend",
    version="1.0.0"
)

# Enable CORS for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, restrict this to the frontend domains
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register modular routers
app.include_router(accounting_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")

@app.get("/")
def read_root():
    return {
        "message": "Welcome to SM-ERP FastAPI Gateway.",
        "docs_url": "/docs",
        "status": "Running"
    }
