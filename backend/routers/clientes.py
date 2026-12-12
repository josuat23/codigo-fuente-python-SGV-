from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from ..db import OUT_CURSOR, OUT_NUMBER, OUT_STRING, call
from ..security import ADMIN, CAJERO, SUPERVISOR, current_user, require

router = APIRouter(prefix="/clientes", tags=["clientes"])


class ClienteIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=120)
    documento: str = Field(min_length=1, max_length=20)
    telefono: str | None = Field(default=None, max_length=20)
    email: str | None = Field(default=None, max_length=120)
    direccion: str | None = Field(default=None, max_length=200)


def _campos(b: ClienteIn):
    return (b.nombre.strip(), b.documento.strip(), b.telefono or None, b.email or None, b.direccion or None)


@router.get("")
def listar(texto: str | None = Query(None, alias="q"), user: dict = Depends(current_user)):
    rows, = call("pkg_clientes.sp_listar", texto or None, OUT_CURSOR)
    return rows


@router.post("", status_code=201)
def crear(body: ClienteIn, user: dict = Depends(require(ADMIN, CAJERO))):
    new_id, = call("pkg_clientes.sp_insertar", *_campos(body), OUT_NUMBER)
    return {"id_cliente": int(new_id)}


@router.put("/{id_cliente}")
def actualizar(id_cliente: int, body: ClienteIn, user: dict = Depends(require(ADMIN, CAJERO))):
    call("pkg_clientes.sp_actualizar", id_cliente, *_campos(body))
    return {"ok": True}


@router.get("/{id_cliente}/historial")
def historial(id_cliente: int, user: dict = Depends(require(ADMIN, CAJERO, SUPERVISOR))):
    facturas, total, top = call("pkg_clientes.sp_historial", id_cliente, OUT_CURSOR, OUT_NUMBER, OUT_STRING)
    return {"facturas": facturas, "total_comprado": total or 0, "producto_mas_comprado": top}
