"""Sesiones en memoria y control de acceso por rol.
El cifrado de contraseñas lo hace Oracle (STANDARD_HASH en PKG_AUTH y PKG_USUARIOS)."""
import secrets

from fastapi import Depends, Header, HTTPException

ADMIN, CAJERO, SUPERVISOR = "ADMINISTRADOR", "CAJERO", "SUPERVISOR"

# Suficiente para una aplicación de escritorio de un solo equipo.
SESSIONS: dict[str, dict] = {}


def create_session(user: dict) -> str:
    token = secrets.token_urlsafe(32)
    SESSIONS[token] = user
    return token


def current_user(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "No autenticado")
    user = SESSIONS.get(authorization[7:])
    if not user:
        raise HTTPException(401, "Sesión no válida o expirada")
    return user


def require(*roles):
    def dependency(user: dict = Depends(current_user)) -> dict:
        if roles and user["rol"] not in roles:
            raise HTTPException(403, "No tiene permiso para esta acción")
        return user
    return dependency
