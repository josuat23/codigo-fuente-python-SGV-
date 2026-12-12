from fastapi import APIRouter, Depends

from ..db import OUT_CURSOR, call
from ..security import CAJERO, current_user

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("")
def dashboard(user: dict = Depends(current_user)):
    solo_propias = 1 if user["rol"] == CAJERO else 0  # el cajero solo ve sus propias ventas
    hoy, bajo, semana, ultimas, caja = call(
        "pkg_dashboard.sp_resumen", user["id"], solo_propias,
        OUT_CURSOR, OUT_CURSOR, OUT_CURSOR, OUT_CURSOR, OUT_CURSOR)
    return {"ventas_hoy": hoy[0] if hoy else {"total": 0, "facturas": 0},
            "bajo_stock": {"cantidad": len(bajo), "lista": bajo[:8]},
            "semana": semana, "ultimas": ultimas, "caja": caja[0] if caja else None}
