"""Chat de ayuda: responde dudas sobre la aplicación con la guía de usuario y las FAQ.

Funcionamiento (RAG sin base de datos vectorial):
  1. server/rag_index.py trocea los documentos y guarda sus vectores en RAG_INDEX_FILE.
  2. Para cada pregunta se calcula su vector con el mismo modelo de embeddings y se
     compara con todos los trozos (similitud coseno). Con unas decenas de trozos,
     comparar con todos tarda menos de un milisegundo: no hace falta un índice
     aproximado ni una base de datos.

Los dos modelos se ejecutan en LM Studio, en esta máquina (ver url_local en config.py).
"""
import json
import math
import os
import urllib.error
import urllib.request

from .config import (
    RAG_EMBEDDING_MODEL,
    RAG_INDEX_FILE,
    RAG_LMSTUDIO_URL,
    RAG_MIN_SIMILARITY,
    RAG_MODE,
    RAG_TIMEOUT,
    RAG_TOP_K,
)
from .errors import ApiError

LOTE_EMBEDDINGS = 16        # trozos por petición al indexar


class ErrorChat(ApiError):
    """503: el chat no está disponible (LM Studio apagado, índice ausente o desfasado)."""
    status = 503


# ============================================================
# LM STUDIO
# ============================================================

# Sin proxy: la URL ya se ha validado como local y no debe salir de la máquina
# aunque el sistema tenga HTTP_PROXY configurado.
_abrir = urllib.request.build_opener(urllib.request.ProxyHandler({})).open


def _peticion(endpoint, carga):
    request = urllib.request.Request(
        f"{RAG_LMSTUDIO_URL}{endpoint}",
        data=json.dumps(carga).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with _abrir(request, timeout=RAG_TIMEOUT) as respuesta:
            return json.loads(respuesta.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        # LM Studio responde 4xx si el modelo indicado no está descargado o cargado.
        raise ErrorChat(
            f"LM Studio ha rechazado la petición ({exc.code}). Comprueba que el modelo "
            f"'{carga.get('model')}' está descargado y que su identificador es correcto."
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise ErrorChat(
            "El asistente no está disponible: no se puede contactar con LM Studio. "
            "Comprueba que su servidor local está iniciado."
        ) from exc


# EmbeddingGemma se entrenó con estos prefijos: con ellos la búsqueda es más precisa.
# Otros modelos de embeddings reciben el texto sin cambios.
def _es_embeddinggemma():
    return "embeddinggemma" in RAG_EMBEDDING_MODEL.lower()


def _texto_pregunta(pregunta):
    return f"task: search result | query: {pregunta}" if _es_embeddinggemma() else pregunta


def _texto_trozo(trozo):
    if _es_embeddinggemma():
        return f"title: {trozo['titulo'] or 'none'} | text: {trozo['texto']}"
    return f"{trozo['titulo']}\n{trozo['texto']}"


def _vectorizar(textos):
    datos = _peticion("/embeddings", {"model": RAG_EMBEDDING_MODEL, "input": textos})
    items = datos.get("data") if isinstance(datos, dict) else None
    if not isinstance(items, list) or len(items) != len(textos):
        raise ErrorChat("LM Studio no ha devuelto los vectores esperados.")
    return [item["embedding"] for item in sorted(items, key=lambda i: i.get("index", 0))]


def vectorizar_trozos(trozos):
    """Vectores de los trozos, en el mismo orden. Lo usa server/rag_index.py."""
    vectores = []
    for i in range(0, len(trozos), LOTE_EMBEDDINGS):
        lote = trozos[i:i + LOTE_EMBEDDINGS]
        vectores.extend(_vectorizar([_texto_trozo(t) for t in lote]))
    return vectores


# ============================================================
# ÍNDICE
# ============================================================

_cache = {"clave": None, "indice": None}


def leer_indice():
    """Devuelve el índice (dict) o None si todavía no se ha creado.

    Se guarda en memoria y solo se vuelve a leer si el archivo cambia, así que
    reindexar no obliga a reiniciar el backend.
    """
    try:
        info = os.stat(RAG_INDEX_FILE)
    except FileNotFoundError:
        _cache.update(clave=None, indice=None)
        return None
    clave = (info.st_mtime_ns, info.st_size)
    if _cache["clave"] != clave:
        with open(RAG_INDEX_FILE, "r", encoding="utf-8") as f:
            indice = json.load(f)
        for trozo in indice.get("trozos", []):
            trozo["norma"] = math.sqrt(sum(x * x for x in trozo["vector"]))
        _cache.update(clave=clave, indice=indice)
    return _cache["indice"]


# ============================================================
# RECUPERACIÓN
# ============================================================

def _indice_utilizable():
    indice = leer_indice()
    if not indice or not indice.get("trozos"):
        raise ErrorChat("La guía de ayuda todavía no está indexada. Avisa a un administrador.")
    if indice.get("modelo_embedding") != RAG_EMBEDDING_MODEL:
        # Vectores de modelos distintos no son comparables: hay que reindexar.
        raise ErrorChat(
            "El índice de la guía se creó con otro modelo de embeddings. "
            "Hay que volver a indexarlo."
        )
    return indice


def _coseno(a, norma_a, b, norma_b):
    if not norma_a or not norma_b:
        return 0.0
    return sum(x * y for x, y in zip(a, b)) / (norma_a * norma_b)


def similitudes(pregunta):
    """[(similitud, trozo)] de mayor a menor, e índice usado. Búsqueda exacta."""
    indice = _indice_utilizable()
    vector = _vectorizar([_texto_pregunta(pregunta)])[0]
    norma = math.sqrt(sum(x * x for x in vector))
    if len(vector) != indice.get("dimensiones"):
        raise ErrorChat("El índice de la guía no coincide con el modelo actual. Hay que reindexarlo.")
    puntuados = [(_coseno(vector, norma, t["vector"], t["norma"]), t) for t in indice["trozos"]]
    puntuados.sort(key=lambda par: par[0], reverse=True)
    return puntuados, indice


def _fuente(trozo, similitud=None):
    fuente = {"titulo": trozo["titulo"], "documento": trozo.get("documento")}
    if similitud is not None:
        fuente["similitud"] = round(similitud, 3)
    return fuente


def _seleccionar(pregunta):
    """Trozos que se envían al modelo y las fuentes que se muestran al usuario."""
    if RAG_MODE == "completo":
        indice = _indice_utilizable()
        trozos = indice["trozos"]
        return trozos, [_fuente(t) for t in trozos]
    puntuados, _ = similitudes(pregunta)
    elegidos = [(s, t) for s, t in puntuados[:RAG_TOP_K] if s >= RAG_MIN_SIMILARITY]
    return [t for _, t in elegidos], [_fuente(t, s) for s, t in elegidos]
