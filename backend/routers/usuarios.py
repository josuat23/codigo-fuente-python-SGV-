from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..db import OUT_CURSOR, OUT_NUMBER, call
from ..security import ADMIN, SESSIONS, require

router = APIRouter(prefix="/usuarios", tags=["usuarios"])
router_roles = APIRouter(prefix="/roles", tags=["roles"])


class UsuarioIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    usuario: str = Field(min_length=3, max_length=50)
    contrasena: str | None = Field(default=None, max_length=100)
    id_rol: int
    estado: str = Field(default="ACTIVO", pattern="^(ACTIVO|INACTIVO)$")


@router.get("")
def listar(user: dict = Depends(require(ADMIN))):
    rows, = call("pkg_usuarios.sp_listar", OUT_CURSOR)
    return rows


@router.post("", status_code=201)
def crear(body: UsuarioIn, user: dict = Depends(require(ADMIN))):
    if not body.contrasena or len(body.contrasena) < 6:
        raise HTTPException(400, "La clave debe tener al menos 6 caracteres.")
    new_id, = call("pkg_usuarios.sp_insertar", user["id"], body.nombre.strip(), body.usuario.strip(),
                   body.contrasena, body.id_rol, body.estado, OUT_NUMBER)
    return {"id_usuario": int(new_id)}


@router.put("/{id_usuario}")
def actualizar(id_usuario: int, body: UsuarioIn, user: dict = Depends(require(ADMIN))):
    call("pkg_usuarios.sp_actualizar", user["id"], id_usuario, body.nombre.strip(), body.usuario.strip(),
         body.contrasena or None, body.id_rol, body.estado)
    if body.estado != "ACTIVO":  # cerrar las sesiones abiertas del usuario desactivado
        for tok in [t for t, u in SESSIONS.items() if u["id"] == id_usuario]:
            SESSIONS.pop(tok, None)
    return {"ok": True}


@router_roles.get("")
def roles(user: dict = Depends(require(ADMIN))):
    rows, = call("pkg_usuarios.sp_roles", OUT_CURSOR)
    return rows
