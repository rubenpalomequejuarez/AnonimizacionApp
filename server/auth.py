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
from .errors import DemasiadosIntentos, NoAutenticado, PeticionInvalida, Prohibido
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

# Motivo que se comunica al usuario cuando su cuenta está desactivada. Solo se revela a
# quien demuestra ser el titular (contraseña correcta o sesión válida): así no sirve
# para averiguar qué nombres de usuario existen.
ACCOUNT_DISABLED = "account_disabled"
MSG_DISABLED_LOGIN   = "Tu cuenta está desactivada. Contacta con un administrador."
MSG_DISABLED_SESSION = "Tu cuenta ha sido desactivada. Contacta con un administrador."


def _session_user():
    """(usuario, motivo) de la sesión. Se revalida contra users.json en cada petición,
    de modo que desactivar a un usuario o cambiarle la contraseña cierra su sesión.

    motivo = ACCOUNT_DISABLED si la sesión era válida pero la cuenta se ha desactivado;
    None en cualquier otro caso.
    """
    uid = session.get("uid")
    if not uid:
        return None, None
    user = users.get_user(uid)
    pv_ok = bool(user) and session.get("pv") == user["pv"]
    if pv_ok and user["active"]:
        return user, None
    session.clear()
    return None, (ACCOUNT_DISABLED if pv_ok else None)


def current_user():
    """Usuario de la sesión, o None."""
    return _session_user()[0]


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True)
    data = data if isinstance(data, dict) else {}
    username = users.normalize_username(data.get("username"))
    password = data.get("password")

    if not username or not isinstance(password, str) or not password:
        raise PeticionInvalida("Introduce usuario y contraseña")

    wait = seconds_locked(username)
    if wait:
        audit.log_event("login_blocked", user=username, retry_after=wait)
        raise DemasiadosIntentos("Demasiados intentos fallidos. Inténtalo de nuevo más tarde.",
                                 retry_after=wait)

    user = users.check_credentials(username, password)
    if not user:
        register_failure(username)
        audit.log_event("login_fail", user=username)
        raise NoAutenticado("Usuario o contraseña incorrectos")

    # Contraseña correcta pero cuenta desactivada: se le dice al titular el motivo.
    # No cuenta como intento fallido (no es un ataque de fuerza bruta).
    if not user["active"]:
        audit.log_event("login_disabled", user=user["username"])
        return jsonify({"error": MSG_DISABLED_LOGIN, "reason": ACCOUNT_DISABLED}), 403

    clear_failures(username)
    session.clear()
    session["uid"] = user["username"]
    session["pv"]  = user["pv"]
    session.permanent = True
    audit.log_event("login_ok", user=user["username"])
    return jsonify({"authenticated": True, "user": users.public(user)})


@auth_bp.route("/session", methods=["GET"])
def session_status():
    user, reason = _session_user()
    if reason == ACCOUNT_DISABLED:
        return jsonify({"authenticated": False, "reason": reason, "error": MSG_DISABLED_SESSION})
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
                raise Prohibido("Origen no permitido")

        if request.endpoint in PUBLIC_ENDPOINTS:
            return None

        user, reason = _session_user()
        if reason == ACCOUNT_DISABLED:
            audit.log_event("access_denied", path=request.path, method=request.method, reason=reason)
            return jsonify({"error": MSG_DISABLED_SESSION, "reason": reason}), 401
        if not user:
            audit.log_event("access_denied", path=request.path, method=request.method)
            raise NoAutenticado("No autenticado")
        g.user = users.public(user)
        return None

    @app.after_request
    def _no_store(resp):
        resp.headers["Cache-Control"] = "no-store"
        return resp
