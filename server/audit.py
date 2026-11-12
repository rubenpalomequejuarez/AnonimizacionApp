"""Registro de eventos (audit.jsonl): una línea JSON por evento, solo se añade.

Cada evento se escribe al final del archivo; nunca se relee ni se reescribe el
archivo completo. Un fallo a mitad de escritura solo puede afectar a la última
línea.

IMPORTANTE: no se registra nunca el texto de los documentos ni el contenido de
las palabras del diccionario, solo metadatos (quién, qué, cuándo, tamaños).
"""
import os
import json
import threading
from collections import deque
from datetime import datetime, timezone

from flask import request, has_request_context

from .config import AUDIT_FILE

_lock = threading.Lock()

_MAX_STR = 200
_LOOPBACK = ("127.0.0.1", "::1")


def _clip(value):
    if isinstance(value, str) and len(value) > _MAX_STR:
        return value[:_MAX_STR] + "…"
    return value


def client_ip():
    """IP del cliente. Detrás del proxy local de Vite se usa X-Forwarded-For."""
    if not has_request_context():
        return None
    ip = request.remote_addr
    if ip in _LOOPBACK:
        fwd = request.headers.get("X-Forwarded-For", "")
        if fwd:
            ip = fwd.split(",")[0].strip() or ip
    return ip


def log_event(event, user=None, **extra):
    """Añade un evento. Nunca lanza excepciones: un fallo de log no debe tumbar la petición."""
    record = {
        "ts":    datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "event": event,
        "user":  _clip(user),
        "ip":    client_ip(),
    }
    record.update({k: _clip(v) for k, v in extra.items()})
    try:
        line = json.dumps(record, ensure_ascii=False, separators=(",", ":"), default=str)
        with _lock:
            os.makedirs(os.path.dirname(os.path.abspath(AUDIT_FILE)), exist_ok=True)
            with open(AUDIT_FILE, "a", encoding="utf-8") as f:
                f.write(line + "\n")
                f.flush()
                os.fsync(f.fileno())
    except Exception as exc:  # pragma: no cover
        print(f"⚠️ No se pudo escribir en el registro de auditoría: {exc}")


def read_events(limit=100):
    """Últimos `limit` eventos (para el futuro panel de admin). Ignora líneas dañadas."""
    if not os.path.exists(AUDIT_FILE):
        return []
    tail = deque(maxlen=limit)
    with open(AUDIT_FILE, "r", encoding="utf-8") as f:
        for line in f:
            tail.append(line)
    out = []
    for line in tail:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out
