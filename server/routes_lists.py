"""Rutas API — diccionario y listas JSON (con propietario por palabra).

Permisos:
  - user:  ve sus palabras y las globales; añade y elimina solo las suyas.
  - admin: ve todas; añade y elimina las de cualquier usuario o globales.
           Para actuar sobre otro propietario envía "owner": "<usuario>" o
           "global": true en el cuerpo.
"""
from flask import Blueprint, request, jsonify, g

from . import audit, users, wordlists
from .config import DICTIONARY_FILE, FILE_MAP, MAX_WORD_LENGTH
from .errors import PeticionInvalida, Prohibido, json_body

lists_bp = Blueprint("lists", __name__)


# ============================================================
# AUXILIARES
# ============================================================

def _read_word(data):
    word = data.get("word", "")
    return word.strip() if isinstance(word, str) else ""


def _is_admin():
    return g.user["role"] == "admin"


def _forbidden(message, kind, **extra):
    """Registra el intento en la auditoría y lanza 403."""
    audit.log_event("forbidden", user=g.user["username"], action=kind, **extra)
    raise Prohibido(message)


def _filepath(tipo):
    if tipo not in FILE_MAP:
        raise PeticionInvalida("Tipo inválido")
    return FILE_MAP[tipo]


def _get(filepath):
    return jsonify(wordlists.visible_entries(filepath, g.user["username"], g.user["role"]))


def _add(filepath, kind, tipo=None):
    data = json_body(request)
    word = _read_word(data)
    if not word:
        raise PeticionInvalida("Palabra vacía")
    if len(word) > MAX_WORD_LENGTH:
        raise PeticionInvalida(f"La palabra supera {MAX_WORD_LENGTH} caracteres")

    owner = g.user["username"]
    if data.get("global") or "owner" in data:
        if not _is_admin():
            _forbidden("Solo un administrador puede añadir palabras de otros", kind, tipo=tipo)
        if data.get("global"):
            owner = None
        else:
            owner = users.normalize_username(data.get("owner"))
            if not users.get_user(owner):
                raise PeticionInvalida("El usuario indicado no existe")

    added = wordlists.add_entry(filepath, word, owner)
    audit.log_event(f"{kind}_add", user=g.user["username"], tipo=tipo,
                    owner=owner, word_len=len(word), added=added)
    return jsonify({"message": "Añadido" if added else "Ya existe", "added": added})


def _remove(filepath, kind, tipo=None):
    data = json_body(request)
    word = _read_word(data)
    if not word:
        raise PeticionInvalida("Palabra vacía")

    owner = wordlists.ANY
    if data.get("global") or "owner" in data:
        if not _is_admin():
            _forbidden("Solo un administrador puede eliminar palabras de otros", kind, tipo=tipo)
        owner = None if data.get("global") else users.normalize_username(data.get("owner"))

    removed, blocked = wordlists.remove_entries(
        filepath, word, g.user["username"], g.user["role"], owner)
    audit.log_event(f"{kind}_remove", user=g.user["username"], tipo=tipo,
                    word_len=len(word), removed=removed, blocked=blocked)
    if removed == 0 and blocked:
        _forbidden("Solo puedes eliminar tus propias palabras", kind, tipo=tipo)
    return jsonify({"message": "Eliminado", "removed": removed})


# ============================================================
# RUTAS API — DICCIONARIO
# ============================================================

@lists_bp.route('/get-dictionary', methods=['GET'])
def get_dictionary():
    return _get(DICTIONARY_FILE)


@lists_bp.route('/add-to-dictionary', methods=['POST'])
def add_to_dictionary():
    return _add(DICTIONARY_FILE, "dictionary")


@lists_bp.route('/remove-from-dictionary', methods=['POST'])
def remove_from_dictionary():
    return _remove(DICTIONARY_FILE, "dictionary")


# ============================================================
# RUTAS API — LISTAS JSON
# ============================================================

@lists_bp.route('/get-list/<tipo>', methods=['GET'])
def get_list(tipo):
    return _get(_filepath(tipo))


@lists_bp.route('/add-to-list/<tipo>', methods=['POST'])
def add_to_list(tipo):
    return _add(_filepath(tipo), "list", tipo)


@lists_bp.route('/remove-from-list/<tipo>', methods=['POST'])
def remove_from_list(tipo):
    return _remove(_filepath(tipo), "list", tipo)
