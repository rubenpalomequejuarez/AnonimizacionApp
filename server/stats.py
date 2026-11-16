"""Estadísticas del panel de administración.

Solo calcula a partir de los datos (sin Flask), igual que users.py, para poder
probarlo aislado. Cada bloque de estadísticas es una función propia; añadir uno
nuevo (accesos, anonimizaciones…) es añadir otra función y su clave en summary().
"""
from datetime import datetime, timedelta, timezone

from . import users
from .config import STATS_PERIOD_DAYS


def _parse_ts(value):
    """Fecha ISO 8601 ('...Z') a datetime con zona; None si falta o no es válida."""
    if not isinstance(value, str):
        return None
    try:
        ts = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def user_summary(since):
    """Recuento de cuentas. `since` marca desde cuándo se cuentan las altas nuevas."""
    rows = users.list_users()
    active = [u for u in rows if u["active"]]
    created = (_parse_ts(u["created"]) for u in rows)
    return {
        "total":         len(rows),
        "active":        len(active),
        "inactive":      len(rows) - len(active),
        "active_admins": sum(1 for u in active if u["role"] == "admin"),
        "new":           sum(1 for ts in created if ts and ts >= since),
    }


def summary(now=None):
    """Todas las estadísticas del periodo configurado (STATS_PERIOD_DAYS).

    `now` (para tests) se interpreta en UTC si no lleva zona horaria.
    """
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    since = now - timedelta(days=STATS_PERIOD_DAYS)
    return {
        "period_days": STATS_PERIOD_DAYS,
        "users":       user_summary(since),
    }
