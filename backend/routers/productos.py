from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from ..db import OUT_CURSOR, OUT_NUMBER, call
from ..security import ADMIN, CAJERO, SUPERVISOR, current_user, require

router = APIRouter(prefix="/productos", tags=["productos"])
router_cat = APIRouter(prefix="/categorias", tags=["categorias"])


class ProductoIn(BaseModel):
    codigo_producto: str = Field(min_length=1, max_length=30)
    nombre: str = Field(min_length=1, max_length=120)
    descripcion: str | None = Field(default=None, max_length=300)
    precio_compra: Decimal = Field(ge=0)
    precio_venta: Decimal = Field(gt=0)
    stock_minimo: int = Field(default=0, ge=0)
    id_categoria: int
    estado: str = Field(default="ACTIVO", pattern="^(ACTIVO|INACTIVO)$")


def _validar(body: ProductoIn):  # primer nivel de validación (el segundo está en PKG_PRODUCTOS)
    if body.precio_venta <= body.precio_compra:
        raise HTTPException(400, "El precio de venta debe ser mayor al precio de compra.")


def _campos(b: ProductoIn):
    return (b.codigo_producto.strip(), b.nombre.strip(), b.descripcion, b.precio_compra, b.precio_venta,
            b.stock_minimo, b.id_categoria, b.estado)


@router.get("")
def listar(texto: str | None = Query(None, alias="q"), id_categoria: int | None = None,
           user: dict = Depends(require(ADMIN, SUPERVISOR))):
    rows, = call("pkg_productos.sp_listar", texto or None, id_categoria, OUT_CURSOR)
    return rows


@router.get("/buscar")
def buscar(texto: str = Query("", alias="q"), user: dict = Depends(require(ADMIN, CAJERO))):
    """Búsqueda rápida del punto de venta: solo productos activos."""
    rows, = call("pkg_productos.sp_buscar", texto.strip() or None, OUT_CURSOR)
    return rows


@router.post("", status_code=201)
def crear(body: ProductoIn, user: dict = Depends(require(ADMIN))):
    _validar(body)
    new_id, = call("pkg_productos.sp_insertar", user["id"], *_campos(body), OUT_NUMBER)
    return {"id_producto": int(new_id)}


@router.put("/{id_producto}")
def actualizar(id_producto: int, body: ProductoIn, user: dict = Depends(require(ADMIN))):
    _validar(body)
    call("pkg_productos.sp_actualizar", user["id"], id_producto, *_campos(body))
    return {"ok": True}


@router.delete("/{id_producto}")
def desactivar(id_producto: int, user: dict = Depends(require(ADMIN))):
    """RF04: eliminación lógica."""
    call("pkg_productos.sp_desactivar", user["id"], id_producto)
    return {"ok": True}


# ---------------- categorías ----------------
class CategoriaIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=60)


@router_cat.get("")
def categorias(user: dict = Depends(current_user)):
    rows, = call("pkg_productos.sp_categorias", OUT_CURSOR)
    return rows


@router_cat.post("", status_code=201)
def crear_categoria(body: CategoriaIn, user: dict = Depends(require(ADMIN))):
    new_id, = call("pkg_productos.sp_crear_categoria", body.nombre.strip(), OUT_NUMBER)
    return {"id_categoria": int(new_id)}
