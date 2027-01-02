"""
HealthSync Core Configuration
Manages environment variables, security keys, token expiry policies, and database connection strings.
"""

import os
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    """System-wide configuration settings with validation and defaults."""
    
    # App Information
    APP_NAME: str = "HealthSync Core API"
    APP_VERSION: str = "2.0.0"
    DEBUG: bool = True
    ENVIRONMENT: str = "development"
    
    # Database Configuration
    DATABASE_URL: str = Field(
        default=os.getenv("DATABASE_URL", "sqlite:///./healthsync.db"),
        description="PostgreSQL Supabase URL or local SQLite fallback"
    )
    
    # JWT Security Configuration (SDS 3.1.1 & US-03)
    JWT_SECRET_KEY: str = Field(
        default=os.getenv("JWT_SECRET_KEY", "healthsync-super-secure-production-secret-key-32chars-min"),
        description="HMAC secret key used for signing HealthSync JWT tokens"
    )
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60  # 60-minute session expiry per SDS
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7     # 7-day refresh token rotation
    QR_TOKEN_EXPIRE_HOURS: int = 24        # 24-hour scoped access token for doctor linking
    
    # Firebase Authentication & Notifications
    FIREBASE_CREDENTIALS_PATH: str = Field(
        default=os.getenv("FIREBASE_CREDENTIALS_PATH", "firebase_credentials.json"),
        description="Path to Firebase Service Account JSON"
    )
    
    # Storage Configuration (Supabase Storage / Local)
    SUPABASE_URL: str = Field(default=os.getenv("SUPABASE_URL", "https://xyz.supabase.co"))
    SUPABASE_KEY: str = Field(default=os.getenv("SUPABASE_KEY", "anon-key"))
    STORAGE_BUCKET_NAME: str = "healthsync-reports"

    # Real Server-Side Email OTP Configuration (Brevo HTTPS API or Gmail SMTP)
    BREVO_API_KEY: str = Field(default=os.getenv("BREVO_API_KEY", ""))
    SMTP_HOST: str = Field(default=os.getenv("SMTP_HOST", "smtp.gmail.com"))
    SMTP_PORT: int = Field(default=int(os.getenv("SMTP_PORT", "587")))
    SMTP_USER: str = Field(default=os.getenv("SMTP_USER", ""))
    SMTP_PASSWORD: str = Field(default=os.getenv("SMTP_PASSWORD", ""))
    SMTP_FROM_EMAIL: str = Field(default=os.getenv("SMTP_FROM_EMAIL", ""))
    SMTP_FROM_NAME: str = Field(default=os.getenv("SMTP_FROM_NAME", "HealthSync Security"))
    ALLOW_DEV_OTP_FALLBACK: bool = Field(
        default=os.getenv("ALLOW_DEV_OTP_FALLBACK", "false").lower() == "true"
    )

    # Multimodal Vision AI for Lab Report Classification & Extraction (Google Gemini Free Tier)
    GEMINI_API_KEY: str = Field(default=os.getenv("GEMINI_API_KEY", ""))
    GEMINI_MODEL: str = Field(default=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))

    # Super Admin Physician Verification Portal (locked to single authorized email via real Email OTP)
    SUPER_ADMIN_EMAIL: str = Field(
        default=os.getenv("SUPER_ADMIN_EMAIL", "msufyanilyas66@gmail.com")
    )
    DOCTOR_PORTAL_URL: str = Field(
        default=os.getenv("DOCTOR_PORTAL_URL", "https://health-sync-fyp-chi.vercel.app/login")
    )
    
    # CORS Configuration
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:8080",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:8080",
        "http://127.0.0.1:5173",
        "https://portal.healthsync.app",
        "*"
    ]

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
