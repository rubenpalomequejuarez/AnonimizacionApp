"""Diccionario y listas de palabras, con propietario por entrada.

Cada entrada es {"word": "...", "owner": "usuario" | null}.
  - owner = nombre de usuario  -> palabra de ese usuario.
  - owner = null               -> palabra global (también cualquier palabra
                                  del formato antiguo, que eran cadenas sueltas).

Reglas:
  - Un usuario ve y aplica sus palabras y las globales.
  - Un usuario solo puede eliminar las suyas.
  - Un admin ve y puede añadir/eliminar las de todos (incluidas las globales).
"""
import threading

from .storage import load_json_list, save_json_list

# Sentinela: "no filtrar por propietario" al eliminar
ANY = object()

_lock = threading.RLock()


def _entry(raw):
    """Acepta el formato antiguo (cadena) y el nuevo ({word, owner})."""
    if isinstance(raw, str):
        word, owner = raw.strip(), None
    elif isinstance(raw, dict) and isinstance(raw.get("word"), str):
        word = raw["word"].strip()
        owner = raw.get("owner")
        owner = owner if isinstance(owner, str) and owner else None
    else:
        return None
    return {"word": word, "owner": owner} if word else None


def load_entries(filepath):
    return [e for e in map(_entry, load_json_list(filepath)) if e]


def load_words(filepath, usuario=None):
    """Palabras que aplican a `usuario`: las suyas y las globales.

    Con usuario=None devuelve todas (uso interno / tests).
    """
    seen, words = set(), []
    for e in load_entries(filepath):
        if usuario is not None and e["owner"] not in (None, usuario):
            continue
        key = e["word"].lower()
        if key not in seen:
            seen.add(key)
            words.append(e["word"])
    return words


def visible_entries(filepath, username, role):
    """Entradas que `username` puede ver, con la marca `editable`."""
    out = []
    for e in load_entries(filepath):
        if role != "admin" and e["owner"] not in (None, username):
            continue
        out.append({
            "word": e["word"],
            "owner": e["owner"],
            "editable": role == "admin" or e["owner"] == username,
        })
    return out


def add_entry(filepath, word, owner):
    """Añade la palabra. Devuelve False si ya existía para ese propietario.

    Si el propietario es un usuario y la palabra ya es global, tampoco se
    duplica.
    """
    low = word.strip().lower()
    with _lock:
        entries = load_entries(filepath)
        for e in entries:
            if e["word"].lower() != low:
                continue
            if e["owner"] == owner or (owner is not None and e["owner"] is None):
                return False
        entries.append({"word": word.strip(), "owner": owner})
        save_json_list(filepath, entries)
        return True


def remove_entries(filepath, word, username, role, owner=ANY):
    """Elimina las coincidencias que `username` tenga permiso para borrar.

    Devuelve (eliminadas, bloqueadas). `bloqueadas` son coincidencias que
    existen pero el solicitante no puede borrar (son de otro usuario o globales).
    `owner` solo lo usa un admin para acotar a un propietario concreto
    (None = globales).
    """
    low = word.strip().lower()
    with _lock:
        entries = load_entries(filepath)
        keep, removed, blocked = [], 0, 0
        for e in entries:
            coincide = e["word"].lower() == low and (owner is ANY or e["owner"] == owner)
            if not coincide:
                keep.append(e)
            elif role == "admin" or e["owner"] == username:
                removed += 1
            else:
                blocked += 1
                keep.append(e)
        if removed:
            save_json_list(filepath, keep)
        return removed, blocked
