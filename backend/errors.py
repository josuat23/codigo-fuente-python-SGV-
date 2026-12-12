"""Traduce los errores de Oracle a mensajes claros (equivale a mensaje_error() de la clase)."""
import logging
import re

from fastapi import Request
from fastapi.responses import JSONResponse

log = logging.getLogger("sgv.api")

FRIENDLY = {
    "UQ_USUARIOS_USUARIO": "Ya existe un usuario con ese nombre de usuario.",
    "UQ_CLIENTES_DOCUMENTO": "Ya existe un cliente con ese documento.",
    "UQ_PRODUCTOS_CODIGO": "Ya existe un producto con ese código.",
    "UQ_CATEGORIAS_NOMBRE": "Ya existe una categoría con ese nombre.",
    "UQ_ROLES_NOMBRE": "Ya existe un rol con ese nombre.",
    "UX_CAJAS_ABIERTA": "Ya tiene una caja abierta.",
    "CK_PRODUCTOS_PRECIOS": "El precio de venta debe ser mayor al precio de compra.",
    "CK_PRODUCTOS_STOCK": "El stock no puede quedar negativo.",
    "CK_MOV_STOCK": "El inventario no puede quedar negativo.",
    "CK_CLIENTES_EMAIL": "El correo electrónico no tiene un formato válido.",
}
CONNECTION_CODES = ("DPY-6005", "DPY-4011", "DPY-1001", "ORA-12541", "ORA-12514", "ORA-12154",
                    "ORA-01017", "ORA-28000", "ORA-12170", "ORA-12537", "ORA-12505", "ORA-12516",
                    "ORA-12528", "ORA-01033", "ORA-03113", "ORA-03114", "ORA-03135")
TIMEOUT_CODES = ("DPY-4024", "ORA-01013", "ORA-03156")
PACKAGE_STATE_CODES = ("ORA-04068", "ORA-04061", "ORA-04065", "ORA-06508")
# Códigos propios de los paquetes PL/SQL -> estado HTTP (los demás ORA-200xx son 400)
HTTP_POR_CODIGO = {20401: 401, 20403: 403, 20404: 404}
PROPIO = re.compile(r"ORA-(20\d{3}): (.*)")

MSG_BLOQUEO = ("La base de datos no respondió a tiempo: hay registros bloqueados por otra sesión "
               "con cambios sin confirmar (por ejemplo SQL Developer). Ejecute COMMIT o ROLLBACK "
               "en esa sesión y vuelva a intentarlo.")


def explain(exc) -> tuple[int, str]:
    msg = str(exc)
    first = msg.splitlines()[0] if msg else ""
    # 1) Error propio de un paquete PL/SQL (RAISE_APPLICATION_ERROR -20001 ... -20999)
    m = PROPIO.search(first)
    if m:
        return HTTP_POR_CODIGO.get(int(m.group(1)), 400), m.group(2).strip()
    if any(code in msg for code in TIMEOUT_CODES):
        return 503, MSG_BLOQUEO
    if "DPY-4005" in msg:
        return 503, ("Todas las conexiones con Oracle están ocupadas esperando registros bloqueados. "
                     "Ejecute COMMIT o ROLLBACK en las otras sesiones (SQL Developer) e intente de nuevo.")
    if "ORA-00060" in msg:
        return 409, "Otra operación estaba modificando los mismos datos. Intente de nuevo."
    if any(code in msg for code in CONNECTION_CODES):
        return 503, ("No se pudo conectar con Oracle. Revise que el servicio esté iniciado "
                     "y los datos del archivo .env (usuario, contraseña y DSN).")
    c = re.search(r"\((?:\w+\.)?(\w+)\)", msg)
    name = c.group(1).upper() if c else ""
    if name in FRIENDLY:
        return (409 if "ORA-00001" in msg else 400), FRIENDLY[name]
    if "ORA-02292" in msg:
        return 409, "No se puede eliminar: existen registros relacionados."
    if "ORA-02291" in msg:
        return 400, "Hay un dato relacionado que no existe."
    if "ORA-02290" in msg or "ORA-00001" in msg:
        return 400, "El dato no cumple una regla de la base de datos (" + (name or "restricción") + ")."
    if any(code in msg for code in PACKAGE_STATE_CODES) and "ORA-04063" not in msg:
        return 503, "Los paquetes PL/SQL se acaban de recompilar en Oracle. Intente de nuevo."
    if "PLS-00306" in msg:
        p = re.search(r"'(\w+)'", msg)
        return 500, ("El procedimiento " + (p.group(1) if p else "") + " que existe en Oracle no tiene los "
                     "mismos parámetros que espera la API. Vuelva a ejecutar database/02_paquetes_plsql.sql "
                     "y compruebe con tools/prueba_conexion.py.")
    if "PLS-00201" in msg or "PLS-00302" in msg or "ORA-06550" in msg or "ORA-04063" in msg:
        return 500, ("Falta un paquete PL/SQL o está inválido. Ejecute database/02_paquetes_plsql.sql "
                     "y revise que todos queden en STATUS = VALID.")
    return 500, "Error de base de datos: " + first[:200]


async def oracle_handler(request: Request, exc):
    status, text = explain(exc)
    log.error("%s %s -> %s | %s", request.method, request.url.path, status, " | ".join(str(exc).splitlines()[:3]))
    return JSONResponse(status_code=status, content={"detail": text})


async def unexpected_handler(request: Request, exc: Exception):
    log.exception("%s %s -> error no controlado", request.method, request.url.path, exc_info=exc)
    return JSONResponse(status_code=500,
                        content={"detail": f"Error interno del servidor ({type(exc).__name__}): {str(exc)[:200]}"})
