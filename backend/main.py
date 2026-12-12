import logging

import oracledb
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

from .config import IVA_BP_POR_DEFECTO, settings
from .db import call_function, fetch_one
from .errors import explain, oracle_handler, unexpected_handler
from .routers import (auditoria, auth, caja, clientes, dashboard, facturas,
                      inventario, productos, reportes, usuarios, ventas)

_log = logging.getLogger("sgv")
if not _log.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    _log.addHandler(_h)
    _log.setLevel(logging.INFO)
    _log.propagate = False

app = FastAPI(title="SGV - Sistema de Gestión de Ventas", version="2.0")
app.add_exception_handler(oracledb.Error, oracle_handler)
app.add_exception_handler(Exception, unexpected_handler)


@app.middleware("http")
async def no_cache_frontend(request: Request, call_next):
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


API = "/api"
for r in (auth.router, dashboard.router, productos.router, productos.router_cat, clientes.router,
          inventario.router, caja.router, ventas.router, facturas.router, reportes.router,
          usuarios.router, usuarios.router_roles, auditoria.router):
    app.include_router(r, prefix=API)


@app.get(f"{API}/config")
def config():
    """La tasa de impuestos se lee de PKG_VENTAS para que la pantalla calcule igual que la base de datos."""
    try:
        iva_bp = int(call_function("pkg_ventas.fn_iva_bp", oracledb.NUMBER))
    except Exception:  # noqa: BLE001
        iva_bp = IVA_BP_POR_DEFECTO
    return {"iva_bp": iva_bp, "negocio": settings.NEGOCIO}


@app.get(f"{API}/health")
def health():
    """Indica si la base de datos responde (se muestra en la pantalla de login)."""
    try:
        fetch_one("SELECT 1 AS ok FROM dual")
        return {"ok": True, "db": True}
    except Exception as exc:  # noqa: BLE001
        return {"ok": True, "db": False, "error": explain(exc)[1]}


# La interfaz (HTML/CSS/JS) se sirve desde la misma aplicación.
app.mount("/", StaticFiles(directory=settings.FRONTEND_DIR, html=True), name="frontend")
