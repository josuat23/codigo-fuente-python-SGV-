from fastapi import APIRouter, Depends

from ..db import OUT_CURSOR, call
from ..security import ADMIN, require
from ..utils import check_date

router = APIRouter(prefix="/auditoria", tags=["auditoria"])

EVENTOS = ["INICIO_SESION", "VENTA", "ANULACION", "CAMBIO_INVENTARIO", "CAMBIO_PRODUCTO",
           "CAMBIO_USUARIO", "APERTURA_CAJA", "CIERRE_CAJA"]


@router.get("/eventos")
def eventos(user: dict = Depends(require(ADMIN))):
    return EVENTOS


@router.get("")
def listar(evento: str | None = None, id_usuario: int | None = None, desde: str | None = None,
           hasta: str | None = None, user: dict = Depends(require(ADMIN))):
    rows, = call("pkg_auditoria.sp_listar", evento or None, id_usuario, check_date(desde, "desde"),
                 check_date(hasta, "hasta"), OUT_CURSOR)
    return rows
