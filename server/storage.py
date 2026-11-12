"""Utilidades de lectura/escritura de archivos JSON."""
import os
import re
import json
import tempfile

def load_json_list(filepath):
    if not os.path.exists(filepath):
        return []
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def atomic_write_json(filepath, data):
    """Escribe el JSON en un archivo temporal y lo renombra encima del destino.

    Si el proceso se interrumpe a mitad, el archivo original queda intacto
    (nunca se ve un JSON a medias).
    """
    folder = os.path.dirname(os.path.abspath(filepath))
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, filepath)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def save_json_list(filepath, data):
    atomic_write_json(filepath, data)


def build_regex_from_list(words):
    if not words:
        return None
    sorted_words = sorted(words, key=len, reverse=True)
    pattern = '|'.join(re.escape(w) for w in sorted_words)
    return re.compile(
        r'(?<![a-zA-ZáéíóúñÁÉÍÓÚÑ])(' + pattern + r')(?![a-zA-ZáéíóúñÁÉÍÓÚÑ])',
        re.IGNORECASE
    )
