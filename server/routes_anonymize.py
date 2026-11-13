"""Rutas API — anonimización.

Las tres rutas reciben {"text": "..."} y devuelven {"anonymizedText": "..."}.
Los errores se lanzan como excepciones de server/errors.py y los convierte en
JSON el manejador global (los inesperados, sin exponer detalles internos).
"""
from flask import Blueprint, request, jsonify, g

from . import audit, wordlists
from .anonymizers import (
    anonymize_text, anonymize_text_regex, apply_json_lists,
)
from .config import DICTIONARY_FILE
from .errors import PeticionInvalida, json_body
from .storage import build_regex_from_list

anonymize_bp = Blueprint("anonymize", __name__)

TIPOS_POR_DEFECTO = (
    'NOMBRE', 'LUGAR', 'ORGANIZACION', 'FECHA', 'PROFESION',
    'EDAD', 'EMAIL', 'TEL', 'DNI',
)


# ============================================================
# AUXILIARES
# ============================================================

def _leer_cuerpo():
    """Devuelve el JSON del cuerpo como dict y el texto a anonimizar."""
    data = json_body(request)
    text = data.get('text', '')
    if not isinstance(text, str):
        raise PeticionInvalida("'text' debe ser una cadena")
    if not text:
        raise PeticionInvalida("Texto vacío")
    return data, text


def _leer_tipos(data):
    tipos = data.get('tipos', TIPOS_POR_DEFECTO)
    if not isinstance(tipos, (list, tuple)) or not all(isinstance(t, str) for t in tipos):
        raise PeticionInvalida("'tipos' debe ser una lista de cadenas")
    return set(tipos)


# ============================================================
# RUTAS API — ANONIMIZACIÓN
# ============================================================

@anonymize_bp.route('/anonymize', methods=['POST'])
def anonymize():
    data, text = _leer_cuerpo()
    tipos_permitidos = _leer_tipos(data)
    usuario = g.user["username"]
    result = anonymize_text(text, tipos_permitidos)
    result = apply_json_lists(result, usuario)
    audit.log_event("anonymize", user=usuario, endpoint="/anonymize",
                    chars=len(text), tipos=sorted(tipos_permitidos))
    return jsonify({"anonymizedText": result})


@anonymize_bp.route('/anonymize-regex', methods=['POST'])
def anonymize_regex():
    _, text = _leer_cuerpo()
    usuario = g.user["username"]
    result = anonymize_text_regex(text, usuario)
    audit.log_event("anonymize", user=usuario, endpoint="/anonymize-regex", chars=len(text))
    return jsonify({"anonymizedText": result})


@anonymize_bp.route('/anonymize-dictionary', methods=['POST'])
def anonymize_dictionary():
    _, text = _leer_cuerpo()
    usuario = g.user["username"]
    # Misma regex que las listas: palabras completas, sin distinguir mayúsculas,
    # y las más largas primero (así "Ana" no censura parte de "Mariana").
    rx = build_regex_from_list(wordlists.load_words(DICTIONARY_FILE, usuario))
    result = rx.sub('[CENSURADO]', text) if rx else text
    audit.log_event("anonymize", user=usuario, endpoint="/anonymize-dictionary", chars=len(text))
    return jsonify({"anonymizedText": result})
