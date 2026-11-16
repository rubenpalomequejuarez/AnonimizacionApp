"""Punto de entrada del backend. Ejecutar con:  python backend.py"""
import os

from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

from server import users
from server.auth import init_auth
from server.routes_admin import admin_bp
from server.routes_anonymize import anonymize_bp
from server.routes_lists import lists_bp

# ============================================================
# APP
# ============================================================

# Sin carpeta estática: esta app solo sirve la API
app = Flask(__name__, static_folder=None)

# Sesión + guardia: toda la API exige login salvo /login, /session y /logout.
# No hay CORS: el navegador accede a través del proxy de Vite (mismo origen).
init_auth(app)

app.register_blueprint(anonymize_bp)
app.register_blueprint(lists_bp)
app.register_blueprint(admin_bp)


# ============================================================
# ERRORES (siempre JSON)
# ============================================================

@app.errorhandler(HTTPException)
def _http_error(e):
    return jsonify({"error": e.description or e.name}), e.code


@app.errorhandler(Exception)
def _unexpected_error(e):
    app.logger.exception("Error no controlado")
    return jsonify({"error": "Error interno del servidor"}), 500


# ============================================================
# RUTA RAÍZ
# ============================================================

@app.route('/', methods=['GET'])
def home():
    return "Backend funcionando ✅"


# ============================================================
# ENTRADA
# ============================================================

if __name__ == '__main__':
    if not users.has_users():
        print("⚠️  No hay usuarios. Crea el primero con:")
        print("    python manage_users.py add <usuario> --role admin")
    debug = os.environ.get("FLASK_DEBUG") == "1"   # el depurador de Flask permite ejecutar código: solo si lo pides
    print("🚀 Servidor en http://127.0.0.1:5000")
    app.run(host=os.environ.get("FLASK_HOST", "127.0.0.1"), debug=debug, port=5000)
