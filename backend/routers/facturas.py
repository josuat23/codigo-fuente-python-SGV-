from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..db import OUT_CURSOR, call
from ..security import ADMIN, CAJERO, SUPERVISOR, require
from ..utils import check_date

router = APIRouter(prefix="/facturas", tags=["facturas"])


class AnulacionIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=200)


def factura_detalle(id_factura: int):
    cab, items, pagos = call("pkg_facturas.sp_detalle", id_factura, OUT_CURSOR, OUT_CURSOR, OUT_CURSOR)
    if not cab:
        raise HTTPException(404, "Factura no encontrada.")
    factura = cab[0]
    factura["items"] = items
    factura["pagos"] = pagos
    return factura


@router.get("")
def listar(desde: str | None = None, hasta: str | None = None, numero: str | None = None,
           cliente: str | None = None, user: dict = Depends(require(ADMIN, SUPERVISOR, CAJERO))):
    solo_propias = 1 if user["rol"] == CAJERO else 0  # el cajero solo consulta sus propias facturas
    rows, = call("pkg_facturas.sp_listar", user["id"], solo_propias, check_date(desde, "desde"),
                 check_date(hasta, "hasta"), numero or None, cliente or None, OUT_CURSOR)
    return rows


@router.get("/{id_factura}")
def detalle(id_factura: int, user: dict = Depends(require(ADMIN, SUPERVISOR, CAJERO))):
    f = factura_detalle(id_factura)
    if user["rol"] == CAJERO and f["id_cajero"] != user["id"]:
        raise HTTPException(403, "Solo puede consultar sus propias facturas.")
    return f


@router.post("/{id_factura}/anular")
def anular(id_factura: int, body: AnulacionIn, user: dict = Depends(require(ADMIN))):
    """RF09: PKG_FACTURAS anula factura y venta y devuelve el stock con una entrada por devolución."""
    call("pkg_facturas.sp_anular", user["id"], id_factura, body.motivo.strip())
    return factura_detalle(id_factura)
