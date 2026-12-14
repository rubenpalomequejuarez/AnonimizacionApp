"""Rutas API — panel de administración (solo rol admin).

La guardia global de auth.py ya exige sesión; aquí se añade la comprobación
de rol para todo /admin/*. Ocultar el botón en el navegador es solo comodidad:
la protección real es este before_request.

Usuarios:
  GET  /admin/users                     -> lista (sin hashes)
  POST /admin/users                     {username, password, role}
  POST /admin/users/<name>/role         {role}
  POST /admin/users/<name>/active       {active}
  POST /admin/users/<name>/password     {password}

Estadísticas:
  GET  /admin/stats                     -> resumen del periodo (STATS_PERIOD_DAYS)

Recursos de los contenedores (datos de cAdvisor guardados en Prometheus):
  GET  /admin/resources                 -> CPU y memoria de api, web y ollama

Nunca se registra la contraseña en la auditoría.
"""
from flask import Blueprint, request, jsonify, g

from . import audit, resources, stats, users

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


# ============================================================
# AUXILIARES
# ============================================================

@admin_bp.before_request
def _solo_admin():
    if g.user["role"] != "admin":
        audit.log_event("forbidden", user=g.user["username"], action="admin", path=request.path)
        return jsonify({"error": "Solo un administrador puede acceder a esta sección"}), 403
    return None


@admin_bp.errorhandler(users.UserError)
def _user_error(e):
    return jsonify({"error": str(e)}), 400


def _body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def _target(name):
    """Usuario existente sobre el que se actúa (normalizado) o UserError."""
    user = users.get_user(name)
    if not user:
        raise users.UserError("El usuario indicado no existe")
    return user["username"]


def _es_uno_mismo(name):
    return name == g.user["username"]


def _ok(event, target, **extra):
    audit.log_event(event, user=g.user["username"], target=target, **extra)
    return jsonify({"ok": True, "users": users.list_users()})


# ============================================================
# RUTAS API — USUARIOS
# ============================================================

@admin_bp.route("/users", methods=["GET"])
def list_users():
    return jsonify(users.list_users())


@admin_bp.route("/users", methods=["POST"])
def create_user():
    data = _body()
    role = data.get("role", "user")
    name = users.create_user(data.get("username"), data.get("password"), role)
    return _ok("admin_user_create", name, role=role)


@admin_bp.route("/users/<name>/role", methods=["POST"])
def set_role(name):
    name = _target(name)
    role = _body().get("role")
    if _es_uno_mismo(name) and role != "admin":
        raise users.UserError("No puedes quitarte permisos a ti mismo")
    users.set_role(name, role)
    return _ok("admin_user_role", name, role=role)


@admin_bp.route("/users/<name>/active", methods=["POST"])
def set_active(name):
    name = _target(name)
    active = _body().get("active")
    if not isinstance(active, bool):
        raise users.UserError("El campo 'active' debe ser true o false")
    if _es_uno_mismo(name) and not active:
        raise users.UserError("No puedes quitarte permisos a ti mismo")
    users.set_active(name, active)
    return _ok("admin_user_active", name, active=active)


@admin_bp.route("/users/<name>/password", methods=["POST"])
def set_password(name):
    name = _target(name)
    users.set_password(name, _body().get("password"))
    return _ok("admin_user_password", name)


# ============================================================
# RUTAS API — ESTADÍSTICAS
# ============================================================

@admin_bp.route("/stats", methods=["GET"])
def get_stats():
    return jsonify(stats.summary())


# ============================================================
# RUTAS API — RECURSOS DE LOS CONTENEDORES
# ============================================================

@admin_bp.route("/resources", methods=["GET"])
def get_resources():
    return jsonify(resources.summary())
