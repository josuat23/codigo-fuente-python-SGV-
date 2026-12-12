from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel

from ..db import OUT_CURSOR, call
from ..security import SESSIONS, create_session, current_user

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginIn(BaseModel):
    usuario: str
    contrasena: str


@router.post("/login")
def login(body: LoginIn):
    """RF01. PKG_AUTH valida usuario activo y clave, registra último acceso y auditoría.
    Si falla lanza ORA-20401 (credenciales) u ORA-20403 (inactivo): el manejador de errores los traduce."""
    rows, = call("pkg_auth.sp_login", body.usuario.strip(), body.contrasena, OUT_CURSOR)
    u = rows[0]
    user = {"id": int(u["id"]), "nombre": u["nombre"], "usuario": u["usuario"], "rol": u["rol"]}
    return {"token": create_session(user), "user": user}


@router.get("/me")
def me(user: dict = Depends(current_user)):
    return user


@router.post("/logout")
def logout(authorization: str | None = Header(default=None)):
    if authorization and authorization.startswith("Bearer "):
        SESSIONS.pop(authorization[7:], None)
    return {"ok": True}
