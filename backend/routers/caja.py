from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..db import OUT_CURSOR, OUT_NUMBER, call
from ..security import ADMIN, CAJERO, require

router = APIRouter(prefix="/caja", tags=["caja"])


class AperturaIn(BaseModel):
    monto_inicial: Decimal = Field(ge=0)


class CierreIn(BaseModel):
    monto_contado: Decimal = Field(ge=0)


def _actual(uid: int):
    rows, = call("pkg_caja.sp_actual", uid, OUT_CURSOR)
    return rows[0] if rows else None


@router.get("/actual")
def actual(user: dict = Depends(require(ADMIN, CAJERO))):
    return {"caja": _actual(user["id"])}


@router.post("/abrir", status_code=201)
def abrir(body: AperturaIn, user: dict = Depends(require(ADMIN, CAJERO))):
    call("pkg_caja.sp_abrir", user["id"], body.monto_inicial, OUT_NUMBER)
    return {"caja": _actual(user["id"])}


@router.post("/cerrar")
def cerrar(body: CierreIn, user: dict = Depends(require(ADMIN, CAJERO))):
    rows, = call("pkg_caja.sp_cerrar", user["id"], body.monto_contado, OUT_CURSOR)
    return {"caja": rows[0]}


@router.get("/historial")
def historial(user: dict = Depends(require(ADMIN))):
    rows, = call("pkg_caja.sp_historial", OUT_CURSOR)
    return rows
