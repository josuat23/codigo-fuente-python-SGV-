"""Acceso a Oracle (python-oracledb en modo thin: no requiere Oracle Client).

Toda la logica de negocio vive en los paquetes PL/SQL (database/02_paquetes_plsql.sql);
Python solo los llama con cursor.callproc() mediante call()."""
import logging
import threading
from contextlib import contextmanager

import oracledb

from .config import settings

log = logging.getLogger("sgv.db")

_pool = None
_pool_lock = threading.Lock()

_REINTENTABLES = ("ORA-04068", "ORA-04061", "ORA-04065", "ORA-06508")


def get_pool():
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                _pool = oracledb.create_pool(
                    user=settings.ORACLE_USER,
                    password=settings.ORACLE_PASSWORD,
                    dsn=settings.ORACLE_DSN,
                    min=1, max=settings.ORACLE_POOL_MAX, increment=1,
                    getmode=oracledb.POOL_GETMODE_TIMEDWAIT,
                    wait_timeout=settings.ORACLE_POOL_TIMEOUT_MS,
                    ping_interval=30,
                )
    return _pool


def _release(conn, failed):
    try:
        if failed:
            try:
                conn.rollback()
            except oracledb.Error:
                pass
        if conn.is_healthy():
            conn.close()
        else:
            get_pool().drop(conn)
    except oracledb.Error as exc:
        log.warning("Conexion descartada del pool: %s", str(exc).splitlines()[0])
        try:
            get_pool().drop(conn)
        except Exception:
            pass


@contextmanager
def connection(action: str = ""):
    conn = get_pool().acquire()
    conn.call_timeout = settings.ORACLE_CALL_TIMEOUT_MS
    try:
        conn.module = "SGV API"
        conn.action = (action or "consulta")[:64]
    except Exception:
        pass
    failed = False
    try:
        yield conn
    except BaseException:
        failed = True
        raise
    finally:
        _release(conn, failed)


def _dicts(cur):
    cols = [d[0].lower() for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def run(cur, sql, params=None):
    """Ejecuta una sentencia y devuelve las filas como lista de dicts (si hay)."""
    cur.execute(sql, params or {})
    return _dicts(cur) if cur.description else []


def fetch_all(sql, params=None):
    with connection() as conn:
        cur = conn.cursor()
        try:
            return run(cur, sql, params)
        finally:
            cur.close()


def fetch_one(sql, params=None):
    rows = fetch_all(sql, params)
    return rows[0] if rows else None


@contextmanager
def transaction():
    """Entrega un cursor; hace COMMIT si todo sale bien y ROLLBACK si hay error."""
    with connection() as conn:
        cur = conn.cursor()
        try:
            yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.close()


def insert_id(cur, sql, params):
    """INSERT ... RETURNING <id> INTO :rid  -> devuelve el id generado."""
    out = cur.var(oracledb.NUMBER)
    cur.execute(sql, {**params, "rid": out})
    return int(out.getvalue()[0])


# ---------------------------------------------------------------------------
# Llamada a procedimientos de paquetes PL/SQL (patron de la clase: callproc)
# ---------------------------------------------------------------------------
OUT_CURSOR, OUT_NUMBER, OUT_STRING = "OUT_CURSOR", "OUT_NUMBER", "OUT_STRING"


def _dict_rows(ref_cursor):
    try:
        cols = [d[0].lower() for d in ref_cursor.description]
        return [dict(zip(cols, row)) for row in ref_cursor.fetchall()]
    finally:
        ref_cursor.close()


def _reintentable(exc) -> bool:
    msg = str(exc)
    return any(code in msg for code in _REINTENTABLES)


def _with_retry(name, fn):
    try:
        return fn()
    except oracledb.DatabaseError as exc:
        if not _reintentable(exc):
            raise
        log.warning("%s: %s -> se repite la llamada", name, str(exc).splitlines()[0])
        return fn()


def call(proc, *args):
    """Ejecuta un procedimiento almacenado, p. ej. call("pkg_caja.sp_actual", uid, OUT_CURSOR).

    Los valores normales se envian como parametros IN, en el MISMO orden del procedimiento.
    OUT_CURSOR / OUT_NUMBER / OUT_STRING marcan los parametros OUT; la funcion devuelve
    una lista con sus resultados en orden (cursores como lista de dicts).
    El procedimiento hace su propio COMMIT/ROLLBACK: aqui no se hace commit."""

    def once():
        with connection(proc) as conn:
            cur = conn.cursor()
            try:
                params, outs = [], []
                for a in args:
                    if a is OUT_CURSOR:
                        v = cur.var(oracledb.CURSOR)
                    elif a is OUT_NUMBER:
                        v = cur.var(oracledb.NUMBER)
                    elif a is OUT_STRING:
                        v = cur.var(oracledb.STRING, 4000)
                    else:
                        params.append(a)
                        continue
                    params.append(v)
                    outs.append((a, v))
                cur.callproc(proc, params)
                results = []
                for kind, v in outs:
                    val = v.getvalue()
                    if kind == OUT_CURSOR:
                        results.append(_dict_rows(val) if val is not None else [])
                    else:
                        results.append(val)
                return results
            finally:
                cur.close()

    return _with_retry(proc, once)


def call_function(func, return_type, *args):
    def once():
        with connection(func) as conn:
            cur = conn.cursor()
            try:
                return cur.callfunc(func, return_type, list(args))
            finally:
                cur.close()

    return _with_retry(func, once)
