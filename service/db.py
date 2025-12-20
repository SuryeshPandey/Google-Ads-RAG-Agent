import psycopg
from psycopg.rows import dict_row
import logging
from .config import PG_DSN

log = logging.getLogger(__name__)

def get_conn():
    """
    Always returns a new psycopg3 connection with dict_row output.
    Autocommit ON (safe for SELECT queries).
    """
    return psycopg.connect(PG_DSN, autocommit=True, row_factory=dict_row)


def fetchall(sql: str, params: tuple = ()):
    """
    Execute a SQL SELECT and return ALL rows as list of dicts.
    """
    log.debug("SQL: %s | params: %s", sql, params)
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()


def fetchone(sql: str, params: tuple = ()):
    """
    Execute a SQL SELECT and return ONE row (or None).
    """
    log.debug("SQL(ONE): %s | params: %s", sql, params)
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()
