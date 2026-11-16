"""Usuarios y contraseñas (users.json). Los hashes los genera Werkzeug.

Formato del archivo:
{
  "version": 1,
  "users": {
    "ana": {"password_hash": "...", "role": "admin", "active": true, "created": "2026-..Z"}
  }
}
"""
import re
import json
import hashlib
import threading
from datetime import datetime, timezone

from werkzeug.security import generate_password_hash, check_password_hash

from .config import USERS_FILE, ROLES, MIN_PASSWORD_LENGTH, MAX_PASSWORD_LENGTH
from .storage import atomic_write_json

USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,31}$")

# Hash ficticio: al comprobar un usuario que no existe se verifica contra este
# para que el tiempo de respuesta no delate qué usuarios existen.
_DUMMY_HASH = generate_password_hash("contraseña-ficticia-para-igualar-tiempos")

_lock = threading.RLock()


class UserError(ValueError):
    """Error de validación al gestionar usuarios (mensaje apto para mostrar)."""


def normalize_username(name):
    return name.strip().lower() if isinstance(name, str) else ""


def _read():
    try:
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}
    users = data.get("users") if isinstance(data, dict) else None
    if not isinstance(users, dict):
        raise RuntimeError("users.json tiene un formato inválido")
    return users


def _write(users):
    atomic_write_json(USERS_FILE, {"version": 1, "users": users})


def _view(name, raw):
    return {
        "username": name,
        "role":     raw.get("role", "user"),
        "active":   bool(raw.get("active", True)),
        "created":  raw.get("created"),
        "password_hash": raw["password_hash"],
        # Cambia si cambia la contraseña: invalida las sesiones abiertas
        "pv": hashlib.sha256(raw["password_hash"].encode("utf-8")).hexdigest()[:16],
    }


def public(user):
    """Datos del usuario aptos para enviar al navegador."""
    return {"username": user["username"], "role": user["role"]}


def get_user(username):
    name = normalize_username(username)
    raw = _read().get(name)
    return _view(name, raw) if raw else None


def list_users():
    return [
        {k: v for k, v in _view(n, r).items() if k not in ("password_hash", "pv")}
        for n, r in sorted(_read().items())
    ]


def has_users():
    return bool(_read())


def _check_password(password):
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
        raise UserError(f"La contraseña debe tener al menos {MIN_PASSWORD_LENGTH} caracteres")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise UserError("La contraseña es demasiado larga")


def create_user(username, password, role="user"):
    name = normalize_username(username)
    if not USERNAME_RE.match(name):
        raise UserError("Usuario no válido: 3-32 caracteres entre letras, números, '.', '_' y '-'")
    if role not in ROLES:
        raise UserError(f"Rol no válido (usa: {', '.join(ROLES)})")
    _check_password(password)
    with _lock:
        users = _read()
        if name in users:
            raise UserError(f"El usuario '{name}' ya existe")
        users[name] = {
            "password_hash": generate_password_hash(password),
            "role": role,
            "active": True,
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        }
        _write(users)
    return name


def _is_active_admin(raw):
    return raw.get("role", "user") == "admin" and bool(raw.get("active", True))


def _update(username, **changes):
    name = normalize_username(username)
    with _lock:
        users = _read()
        if name not in users:
            raise UserError(f"El usuario '{name}' no existe")
        was_admin = _is_active_admin(users[name])
        users[name].update(changes)
        # Nunca dejar el sistema sin administradores (aplica también al CLI)
        if was_admin and not any(_is_active_admin(r) for r in users.values()):
            raise UserError("Debe quedar al menos un administrador activo")
        _write(users)


def set_password(username, password):
    _check_password(password)
    _update(username, password_hash=generate_password_hash(password))


def set_role(username, role):
    if role not in ROLES:
        raise UserError(f"Rol no válido (usa: {', '.join(ROLES)})")
    _update(username, role=role)


def set_active(username, active):
    _update(username, active=bool(active))


def check_credentials(username, password):
    """Devuelve el usuario si la contraseña es correcta, esté activo o no; si no, None.

    Siempre se verifica un hash (el ficticio si el usuario no existe) para que el
    tiempo de respuesta no delate qué usuarios existen.
    """
    if not isinstance(password, str) or not password or len(password) > MAX_PASSWORD_LENGTH:
        return None
    user = get_user(username)
    ok = check_password_hash(user["password_hash"] if user else _DUMMY_HASH, password)
    return user if (user and ok) else None


def verify_login(username, password):
    """Devuelve el usuario si las credenciales son correctas y está activo; si no, None."""
    user = check_credentials(username, password)
    return user if (user and user["active"]) else None
