"""Errores de la API y su conversión a respuestas JSON.

Cómo usarlo en una ruta: en vez de construir la respuesta de error a mano,
se lanza la excepción adecuada y el manejador la convierte en JSON:

    from .errors import PeticionInvalida
    if not word:
        raise PeticionInvalida("Palabra vacía")

Toda respuesta de error tiene la forma {"error": "<mensaje>"} y, si hace
falta, campos extra (p. ej. "retry_after"). Reglas:

  - ApiError y sus subclases: el mensaje está pensado para el usuario y se
    envía tal cual, con su código HTTP.
  - Errores HTTP de Werkzeug (404, 405, 413...): se envía su descripción.
  - Cualquier otra excepción: es un fallo nuestro. Se registra con la traza
    completa en el log del servidor y el cliente solo recibe
    "Error interno del servidor" (nunca detalles internos ni datos).
"""
from flask import jsonify
from werkzeug.exceptions import HTTPException

MENSAJE_ERROR_INTERNO = "Error interno del servidor"


class ApiError(Exception):
    """Error previsto, con un mensaje apto para mostrar al usuario."""
    status = 400

    def __init__(self, message, status=None, **extra):
        super().__init__(message)
        self.message = message
        if status is not None:
            self.status = status
        self.extra = extra          # campos adicionales para el JSON de respuesta

    def to_response(self):
        return jsonify({"error": self.message, **self.extra}), self.status


class PeticionInvalida(ApiError):
    """400 — el cuerpo o los parámetros de la petición no son válidos."""
    status = 400


class NoAutenticado(ApiError):
    """401 — no hay sesión válida."""
    status = 401


class Prohibido(ApiError):
    """403 — hay sesión, pero no permiso para esta acción."""
    status = 403


class DemasiadosIntentos(ApiError):
    """429 — bloqueo temporal (p. ej. tras varios logins fallidos)."""
    status = 429


def json_body(request):
    """Devuelve el cuerpo JSON como dict o lanza PeticionInvalida."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise PeticionInvalida("El cuerpo debe ser un objeto JSON")
    return data


def register_error_handlers(app):
    """Registra los manejadores globales: toda respuesta de error es JSON."""

    @app.errorhandler(ApiError)
    def _api_error(e):
        return e.to_response()

    @app.errorhandler(HTTPException)
    def _http_error(e):
        return jsonify({"error": e.description or e.name}), e.code

    @app.errorhandler(Exception)
    def _unexpected_error(e):
        app.logger.exception("Error no controlado")
        return jsonify({"error": MENSAJE_ERROR_INTERNO}), 500
