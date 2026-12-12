import json
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..db import OUT_NUMBER, call
from ..security import ADMIN, CAJERO, require
from .facturas import factura_detalle

router = APIRouter(prefix="/ventas", tags=["ventas"])


class ItemIn(BaseModel):
    id_producto: int
    cantidad: int = Field(gt=0)


class PagoIn(BaseModel):
    metodo: Literal["EFECTIVO", "TARJETA", "TRANSFERENCIA"]
    monto: Decimal = Field(gt=0)


class VentaIn(BaseModel):
    id_cliente: int | None = None
    metodo_pago: Literal["EFECTIVO", "TARJETA", "TRANSFERENCIA", "MIXTO"]
    pagos: list[PagoIn] = []
    items: list[ItemIn] = Field(min_length=1)


@router.post("", status_code=201)
def registrar_venta(body: VentaIn, user: dict = Depends(require(ADMIN, CAJERO))):
    """RF07-RF10. PKG_VENTAS.sp_registrar_venta hace todo en una transacción: valida caja y stock,
    guarda venta, detalle y pagos, genera la factura y descuenta el inventario."""
    items = json.dumps([{"id_producto": i.id_producto, "cantidad": i.cantidad} for i in body.items])
    pagos = None
    if body.metodo_pago == "MIXTO":
        pagos = json.dumps([{"metodo": p.metodo, "monto": float(p.monto)} for p in body.pagos])
    id_factura, = call("pkg_ventas.sp_registrar_venta", user["id"], body.id_cliente, body.metodo_pago,
                       items, pagos, OUT_NUMBER)
    return factura_detalle(int(id_factura))
