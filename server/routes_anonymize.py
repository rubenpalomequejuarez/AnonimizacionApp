"""Rutas API — anonimización."""
import re

from flask import Blueprint, request, jsonify, g

from . import audit, wordlists
from .anonymizers import (
    anonymize_text, anonymize_text_regex, apply_json_lists,
)
from .config import DICTIONARY_FILE

anonymize_bp = Blueprint("anonymize", __name__)


# ============================================================
# RUTAS API — ANONIMIZACIÓN
# ============================================================

@anonymize_bp.route('/anonymize', methods=['POST'])
def anonymize():
    try:
        data = request.get_json()
        text = data.get('text', '')
        tipos_permitidos = set(data.get('tipos', [
            'NOMBRE','LUGAR','ORGANIZACION','FECHA','PROFESION',
            'EDAD','EMAIL','TEL','DNI'
        ]))
        if not text:
            return jsonify({"error": "Texto vacío"}), 400
        usuario = g.user["username"]
        result = anonymize_text(text, tipos_permitidos)
        result = apply_json_lists(result, usuario)
        audit.log_event("anonymize", user=usuario, endpoint="/anonymize",
                        chars=len(text), tipos=sorted(tipos_permitidos))
        return jsonify({"anonymizedText": result})
    except Exception as e:
        print("❌ ERROR /anonymize:", e)
        return jsonify({"error": str(e)}), 500


@anonymize_bp.route('/anonymize-regex', methods=['POST'])
def anonymize_regex():
    try:
        data = request.get_json()
        text = data.get('text', '')
        if not text:
            return jsonify({"error": "Texto vacío"}), 400
        usuario = g.user["username"]
        result = anonymize_text_regex(text, usuario)
        audit.log_event("anonymize", user=usuario, endpoint="/anonymize-regex", chars=len(text))
        return jsonify({"anonymizedText": result})
    except Exception as e:
        print("❌ ERROR /anonymize-regex:", e)
        return jsonify({"error": str(e)}), 500


@anonymize_bp.route('/anonymize-dictionary', methods=['POST'])
def anonymize_dictionary():
    try:
        data = request.get_json()
        text = data.get('text', '')
        if not text:
            return jsonify({"error": "Texto vacío"}), 400
        usuario = g.user["username"]
        dictionary = wordlists.load_words(DICTIONARY_FILE, usuario)
        for palabra in dictionary:
            if palabra.strip():
                text = re.sub(re.escape(palabra), '[CENSURADO]', text, flags=re.IGNORECASE)
        audit.log_event("anonymize", user=usuario, endpoint="/anonymize-dictionary",
                        chars=len(data.get('text', '')))
        return jsonify({"anonymizedText": text})
    except Exception as e:
        print("❌ ERROR /anonymize-dictionary:", e)
        return jsonify({"error": str(e)}), 500
