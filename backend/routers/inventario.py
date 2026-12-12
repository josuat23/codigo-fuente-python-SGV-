from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from ..db import OUT_CURSOR, OUT_NUMBER, call
from ..security import ADMIN, SUPERVISOR, require

router = APIRouter(prefix="/inventario", tags=["inventario"])

# Primer nivel de validación; el segundo está en PKG_INVENTARIO (RF05).
MOTIVOS = {"ENTRADA": {"COMPRA", "DEVOLUCION", "AJUSTE"}, "SALIDA": {"PERDIDA", "AJUSTE"}}


class MovimientoIn(BaseModel):
    id_producto: int
    tipo: str = Field(pattern="^(ENTRADA|SALIDA)$")
    motivo: str
    cantidad: int = Field(gt=0)
    observacion: str | None = Field(default=None, max_length=200)


@router.get("/existencias")
def existencias(user: dict = Depends(require(ADMIN, SUPERVISOR))):
    rows, = call("pkg_inventario.sp_existencias", OUT_CURSOR)
    return rows


@router.get("/movimientos")
def movimientos(id_producto: int | None = Query(None), user: dict = Depends(require(ADMIN, SUPERVISOR))):
    rows, = call("pkg_inventario.sp_movimientos", id_producto, OUT_CURSOR)
    return rows


@router.post("/movimientos", status_code=201)
def registrar(body: MovimientoIn, user: dict = Depends(require(ADMIN))):
    if body.motivo not in MOTIVOS[body.tipo]:
        raise HTTPException(400, "El motivo no corresponde al tipo de movimiento.")
    stock, = call("pkg_inventario.sp_registrar_movimiento", user["id"], body.id_producto, body.tipo,
                  body.motivo, body.cantidad, body.observacion or None, OUT_NUMBER)
    return {"stock_resultante": int(stock)}
