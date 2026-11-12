"""Autenticación: login / sesión / logout y guardia que protege toda la API.

Modelo: sesión en cookie firmada de Flask. Todas las rutas exigen sesión válida
salvo /login, /session y /logout (denegar por defecto: una ruta nueva que se
olvide queda protegida igualmente).
"""
import os
import time
import secrets
import threading
from datetime import timedelta

from flask import Blueprint, request, jsonify, session, g

from . import audit, users
from .config import (
    SECRET_KEY_FILE, SESSION_HOURS, ALLOWED_ORIGINS,
    MAX_FAILED_LOGINS, LOCKOUT_MINUTES,
)

auth_bp = Blueprint("auth", __name__)

PUBLIC_ENDPOINTS = {"auth.login", "auth.session_status", "auth.logout"}
UNSAFE_METHODS   = {"POST", "PUT", "PATCH", "DELETE"}


# ============================================================
# CLAVE SECRETA
# ============================================================

def load_secret_key():
    """ANON_SECRET_KEY si existe; si no, un archivo secret.key (se crea en el primer arranque)."""
    env = os.environ.get("ANON_SECRET_KEY")
    if env:
        return env
    try:
        with open(SECRET_KEY_FILE, "r", encoding="utf-8") as f:
            key = f.read().strip()
        if key:
            return key
    except FileNotFoundError:
        pass
    key = secrets.token_hex(32)
    os.makedirs(os.path.dirname(os.path.abspath(SECRET_KEY_FILE)), exist_ok=True)
    fd = os.open(SECRET_KEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(key)
    return key


# ============================================================
# BLOQUEO TEMPORAL POR INTENTOS FALLIDOS (en memoria)
# ============================================================

_fail_lock = threading.Lock()
_failures  = {}   # usuario -> [instantes de los fallos recientes]
_WINDOW    = LOCKOUT_MINUTES * 60


def _recent(name, now):
    recent = [t for t in _failures.get(name, []) if now - t < _WINDOW]
    if recent:
        _failures[name] = recent
    else:
        _failures.pop(name, None)
    return recent


def seconds_locked(name):
    """Segundos que faltan para poder reintentar (0 = no bloqueado)."""
    now = time.monotonic()
    with _fail_lock:
        recent = _recent(name, now)
        if len(recent) >= MAX_FAILED_LOGINS:
            return max(1, int(_WINDOW - (now - recent[-1])))
    return 0


def register_failure(name):
    now = time.monotonic()
    with _fail_lock:
        if len(_failures) > 1000:                      # evita crecer sin límite
            for k in list(_failures):
                _recent(k, now)
        _failures.setdefault(name, []).append(now)


def clear_failures(name):
    with _fail_lock:
        _failures.pop(name, None)


def reset_lockouts():
    """Solo para tests."""
    with _fail_lock:
        _failures.clear()


# ============================================================
# SESIÓN
# ============================================================

def current_user():
    """Usuario de la sesión, o None. Se revalida contra users.json en cada petición,
    de modo que desactivar a un usuario o cambiarle la contraseña cierra su sesión."""
    uid = session.get("uid")
    if not uid:
        return None
    user = users.get_user(uid)
    if not user or not user["active"] or session.get("pv") != user["pv"]:
        session.clear()
        return None
    return user


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True)
    data = data if isinstance(data, dict) else {}
    username = users.normalize_username(data.get("username"))
    password = data.get("password")

    if not username or not isinstance(password, str) or not password:
        return jsonify({"error": "Introduce usuario y contraseña"}), 400

    wait = seconds_locked(username)
    if wait:
        audit.log_event("login_blocked", user=username, retry_after=wait)
        return jsonify({
            "error": "Demasiados intentos fallidos. Inténtalo de nuevo más tarde.",
            "retry_after": wait,
        }), 429

    user = users.verify_login(username, password)
    if not user:
        register_failure(username)
        audit.log_event("login_fail", user=username)
        return jsonify({"error": "Usuario o contraseña incorrectos"}), 401

    clear_failures(username)
    session.clear()
    session["uid"] = user["username"]
    session["pv"]  = user["pv"]
    session.permanent = True
    audit.log_event("login_ok", user=user["username"])
    return jsonify({"authenticated": True, "user": users.public(user)})


@auth_bp.route("/session", methods=["GET"])
def session_status():
    user = current_user()
    if not user:
        return jsonify({"authenticated": False})
    return jsonify({"authenticated": True, "user": users.public(user)})


@auth_bp.route("/logout", methods=["POST"])
def logout():
    user = current_user()
    if user:
        audit.log_event("logout", user=user["username"])
    session.clear()
    return jsonify({"ok": True})


# ============================================================
# GUARDIA DE LA API
# ============================================================

def init_auth(app):
    """Configura la sesión y registra la guardia 'denegar por defecto'."""
    app.config.update(
        SECRET_KEY=load_secret_key(),
        SESSION_COOKIE_NAME="anon_session",   # nombre propio: las cookies no se aíslan por puerto en localhost
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=False,          # uso local por HTTP; ponlo a True si algún día hay HTTPS
        PERMANENT_SESSION_LIFETIME=timedelta(hours=SESSION_HOURS),
    )
    app.register_blueprint(auth_bp)

    @app.before_request
    def _guard():
        # Defensa extra contra peticiones cruzadas: si el navegador indica un
        # origen y no es uno de los nuestros, se rechaza.
        if request.method in UNSAFE_METHODS:
            origin = request.headers.get("Origin")
            if origin and origin not in ALLOWED_ORIGINS:
                audit.log_event("origin_rejected", origin=origin, path=request.path)
                return jsonify({"error": "Origen no permitido"}), 403

        if request.endpoint in PUBLIC_ENDPOINTS:
            return None

        user = current_user()
        if not user:
            audit.log_event("access_denied", path=request.path, method=request.method)
            return jsonify({"error": "No autenticado"}), 401
        g.user = users.public(user)
        return None

    @app.after_request
    def _no_store(resp):
        resp.headers["Cache-Control"] = "no-store"
        return resp
