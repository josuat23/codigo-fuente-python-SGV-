import os
import sys
from pathlib import Path

from dotenv import load_dotenv

if getattr(sys, "frozen", False):  # ejecutable creado con PyInstaller
    APP_DIR = Path(sys.executable).parent           # junto al .exe va el archivo .env
    FRONTEND_DIR = Path(sys._MEIPASS) / "frontend"  # la interfaz viaja dentro del ejecutable
else:
    APP_DIR = Path(__file__).resolve().parent.parent
    FRONTEND_DIR = APP_DIR / "frontend"

load_dotenv(APP_DIR / ".env")


class Settings:
    ORACLE_USER = os.getenv("ORACLE_USER", "sgv")
    ORACLE_PASSWORD = os.getenv("ORACLE_PASSWORD", "Sgv_2026#")
    ORACLE_DSN = os.getenv("ORACLE_DSN", "localhost:1521/XEPDB1")
    NEGOCIO = os.getenv("NEGOCIO_NOMBRE", "Mi Negocio")
    HOST = os.getenv("HOST", "127.0.0.1")
    PORT = int(os.getenv("PORT", "8000"))
    FRONTEND_DIR = FRONTEND_DIR
    ORACLE_CALL_TIMEOUT_MS = int(os.getenv("ORACLE_CALL_TIMEOUT_MS", "30000"))
    ORACLE_POOL_TIMEOUT_MS = int(os.getenv("ORACLE_POOL_TIMEOUT_MS", "15000"))
    ORACLE_POOL_MAX = int(os.getenv("ORACLE_POOL_MAX", "8"))


settings = Settings()
# La tasa de impuestos vive en la base de datos (PKG_VENTAS.c_iva_bp); la API la consulta.
IVA_BP_POR_DEFECTO = 1900
