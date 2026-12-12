from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException

from ..db import OUT_CURSOR, call
from ..security import ADMIN, SUPERVISOR, require
from ..utils import check_date

router = APIRouter(prefix="/reportes", tags=["reportes"])


def col(key, label, kind="text"):
    return {"key": key, "label": label, "type": kind}


DIA = [col("dia", "Día"), col("facturas", "Facturas", "int"), col("total", "Total", "money")]
MES = [col("mes", "Mes"), col("facturas", "Facturas", "int"), col("total", "Total", "money")]
PRODUCTO_VENTAS = [col("codigo", "Código"), col("producto", "Producto"),
                   col("unidades", "Unidades", "int"), col("total", "Total", "money")]

# Los datos los entrega PKG_REPORTES.sp_reporte(tipo, desde, hasta); aquí solo se describen las columnas.
REPORTES = {
    "ventas_diarias": dict(grupo="ventas", label="Ventas diarias", fechas=True, columns=DIA, chart=("dia", "total", "money")),
    "ventas_mensuales": dict(grupo="ventas", label="Ventas mensuales", fechas=True, columns=MES, chart=("mes", "total", "money")),
    "ventas_producto": dict(grupo="ventas", label="Ventas por producto", fechas=True, columns=PRODUCTO_VENTAS, chart=None),
    "ventas_cliente": dict(grupo="ventas", label="Ventas por cliente", fechas=True, chart=None,
                           columns=[col("cliente", "Cliente"), col("documento", "Documento"),
                                    col("compras", "Compras", "int"), col("total", "Total", "money")]),
    "ventas_cajero": dict(grupo="ventas", label="Ventas por cajero", fechas=True, chart=("cajero", "total", "money"),
                          columns=[col("cajero", "Cajero"), col("ventas", "Ventas", "int"), col("total", "Total", "money")]),
    "inv_actual": dict(grupo="inventario", label="Inventario actual", fechas=False, chart=None,
                       columns=[col("codigo", "Código"), col("producto", "Producto"), col("stock", "Stock", "int"),
                                col("minimo", "Mínimo", "int"), col("valor_costo", "Valor a costo", "money")]),
    "inv_bajo": dict(grupo="inventario", label="Productos con bajo stock", fechas=False, chart=("producto", "stock", "int"),
                     columns=[col("codigo", "Código"), col("producto", "Producto"), col("stock", "Stock", "int"),
                              col("minimo", "Mínimo", "int")]),
    "inv_mas_vendidos": dict(grupo="inventario", label="Productos más vendidos", fechas=True,
                             columns=PRODUCTO_VENTAS, chart=("producto", "unidades", "int")),
    "inv_menos_vendidos": dict(grupo="inventario", label="Productos con menos rotación", fechas=True, chart=None,
                               columns=[col("codigo", "Código"), col("producto", "Producto"),
                                        col("unidades", "Unidades vendidas", "int")]),
    "fin_ingresos_diarios": dict(grupo="financieros", label="Ingresos diarios", fechas=True, columns=DIA,
                                 chart=("dia", "total", "money")),
    "fin_ingresos_mensuales": dict(grupo="financieros", label="Ingresos mensuales", fechas=True, columns=MES,
                                   chart=("mes", "total", "money")),
    "fin_ganancias_producto": dict(grupo="financieros", label="Ganancias por producto", fechas=True,
                                   chart=("producto", "ganancia", "money"),
                                   columns=[col("producto", "Producto"), col("ingresos", "Ingresos", "money"),
                                            col("costo", "Costo (precio de compra actual)", "money"),
                                            col("ganancia", "Ganancia", "money")]),
}


@router.get("/tipos")
def tipos(user: dict = Depends(require(ADMIN, SUPERVISOR))):
    return [{"key": k, "grupo": v["grupo"], "label": v["label"], "fechas": v["fechas"]} for k, v in REPORTES.items()]


@router.get("")
def generar(tipo: str, desde: str | None = None, hasta: str | None = None,
            user: dict = Depends(require(ADMIN, SUPERVISOR))):
    rep = REPORTES.get(tipo)
    if not rep:
        raise HTTPException(404, "Tipo de reporte desconocido.")
    d1 = d2 = None
    if rep["fechas"]:
        d1 = check_date(desde, "desde") or (date.today() - timedelta(days=30)).isoformat()
        d2 = check_date(hasta, "hasta") or date.today().isoformat()
    rows, = call("pkg_reportes.sp_reporte", tipo, d1, d2, OUT_CURSOR)
    chart = rep["chart"]
    return {"tipo": tipo, "label": rep["label"], "columns": rep["columns"], "rows": rows,
            "chart": {"label": chart[0], "value": chart[1], "format": chart[2]} if chart else None,
            "desde": d1, "hasta": d2}
