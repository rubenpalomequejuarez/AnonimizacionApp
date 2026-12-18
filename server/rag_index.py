"""Troceado e indexación de la documentación del chat de ayuda.

Los documentos (Markdown: guía de usuario, preguntas frecuentes...) se indexan
desde la línea de órdenes y el resultado se guarda en RAG_INDEX_FILE. El backend
solo lee ese archivo.

    python -m server.rag_index trozos  RUTA...              # muestra los trozos (no usa los modelos)
    python -m server.rag_index indexar RUTA... [--forzar]   # vectoriza y guarda el índice
    python -m server.rag_index buscar  "pregunta"           # similitudes, para calibrar el umbral

Cada RUTA es un archivo .md o una carpeta (se toman todos sus .md). Por ejemplo:

    python -m server.rag_index indexar docs/ayuda

Si los documentos y el modelo de embedding no han cambiado, "indexar" no hace nada.
"""
import argparse
import hashlib
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

# Un apartado más largo se parte por párrafos; uno más corto se descarta
# (p. ej. la línea de introducción de "4. Área de Trabajo" antes de sus ###).
MAX_PALABRAS = 350
MIN_PALABRAS = 20
SEPARADOR_TITULOS = " › "
PATRON_DOCUMENTOS = "*.md"

_TITULO = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_REGLA = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")          # ---, ***, ___
_ELEMENTO_LISTA = re.compile(r"^\s*([-*+]|\d+[.)])\s+")
_IMAGEN = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_ENLACE = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_ENFASIS = re.compile(r"(\*\*|__)(.+?)\1")
_CODIGO = re.compile(r"`([^`]*)`")
_ESPACIOS = re.compile(r"[ \t]+")
_COMENTARIO_HTML = re.compile(r"<!--.*?-->", re.DOTALL)    # notas para quien edita, no para el chat


def _limpiar_linea(linea):
    """Quita el formato Markdown de una línea y deja solo el texto."""
    linea = _IMAGEN.sub("", linea)
    linea = _ENLACE.sub(r"\1", linea)
    linea = _ENFASIS.sub(r"\2", linea)
    linea = _CODIGO.sub(r"\1", linea)
    return _ESPACIOS.sub(" ", linea).strip()


def _parrafos(lineas):
    """Agrupa las líneas de un apartado en párrafos limpios.

    Las líneas cortadas de un mismo párrafo se unen con un espacio; en las
    listas, cada elemento queda en su propia línea.
    """
    parrafos, actual = [], []

    def cerrar():
        if actual:
            parrafos.append("\n".join(actual))
            actual.clear()

    for linea in lineas:
        if not linea.strip():
            cerrar()
            continue
        es_elemento = bool(_ELEMENTO_LISTA.match(linea))
        limpia = _limpiar_linea(linea)
        if not limpia:              # p. ej. una línea que solo tenía una imagen
            continue
        if es_elemento:
            actual.append("- " + _ELEMENTO_LISTA.sub("", limpia, count=1))
        elif actual:
            actual[-1] += " " + limpia     # continuación de la línea anterior
        else:
            actual.append(limpia)
    cerrar()

    # Un párrafo que termina en ":" presenta lo que sigue (normalmente una lista).
    unidos = []
    for parrafo in parrafos:
        if unidos and unidos[-1].endswith(":"):
            unidos[-1] += "\n" + parrafo
        else:
            unidos.append(parrafo)
    return unidos


def _palabras(texto):
    return len(texto.split())


def _partir(titulo, parrafos):
    """Devuelve los trozos de un apartado: uno solo o varios si es largo."""
    if not parrafos:
        return []
    grupos, actual, cuenta = [], [], 0
    for parrafo in parrafos:
        n = _palabras(parrafo)
        if actual and cuenta + n > MAX_PALABRAS:
            grupos.append(actual)
            actual, cuenta = [], 0
        actual.append(parrafo)
        cuenta += n
    if actual:
        # Un resto muy corto se suma al grupo anterior en vez de quedar suelto.
        if grupos and cuenta < MIN_PALABRAS:
            grupos[-1].extend(actual)
        else:
            grupos.append(actual)

    trozos = []
    for grupo in grupos:
        texto = "\n\n".join(grupo)
        if _palabras(texto) >= MIN_PALABRAS:
            trozos.append({"titulo": titulo, "texto": texto})
    return trozos


def trocear_guia(texto):
    """Divide la guía en trozos [{"titulo": "Guía › 3. Ajustes", "texto": "..."}].

    Cada apartado (#, ##, ###...) es un trozo con la ruta de títulos que lo
    contiene. Si supera MAX_PALABRAS se parte por párrafos; si no llega a
    MIN_PALABRAS se descarta. Una línea "---" cierra el apartado en curso: el
    texto que venga después, hasta el siguiente título, queda bajo el título
    principal.
    """
    texto = _COMENTARIO_HTML.sub("", texto)
    lineas = texto.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    ruta = []           # [(nivel, título)]
    acumuladas = []
    trozos = []

    def cerrar_apartado():
        if acumuladas:
            titulo = SEPARADOR_TITULOS.join(t for _, t in ruta)
            trozos.extend(_partir(titulo, _parrafos(acumuladas)))
            acumuladas.clear()

    for linea in lineas:
        coincidencia = _TITULO.match(linea)
        if coincidencia:
            cerrar_apartado()
            nivel = len(coincidencia.group(1))
            ruta = [(n, t) for n, t in ruta if n < nivel]
            ruta.append((nivel, _limpiar_linea(coincidencia.group(2))))
        elif _REGLA.match(linea):
            cerrar_apartado()
            ruta = ruta[:1]
        else:
            acumuladas.append(linea)
    cerrar_apartado()
    return trozos


# ============================================================
# INDEXACIÓN (usa el modelo de embeddings para los vectores)
# ============================================================

def localizar_documentos(rutas):
    """Archivos .md a indexar: los indicados y todos los .md de las carpetas indicadas."""
    documentos = []
    for ruta in map(Path, rutas):
        if ruta.is_file():
            documentos.append(ruta)
        elif ruta.is_dir():
            encontrados = sorted(ruta.glob(PATRON_DOCUMENTOS))
            if not encontrados:
                raise SystemExit(f"No hay ningún archivo {PATRON_DOCUMENTOS} en {ruta}")
            documentos.extend(encontrados)
        else:
            raise SystemExit(f"No existe: {ruta}")
    unicos = list(dict.fromkeys(p.resolve() for p in documentos))
    nombres = [p.name for p in unicos]
    if len(set(nombres)) != len(nombres):
        raise SystemExit("Hay dos documentos con el mismo nombre: renombra uno para distinguir las fuentes.")
    return unicos


def trocear_documentos(documentos):
    """Trozos de todos los documentos; cada uno indica de qué archivo viene."""
    trozos = []
    for doc in documentos:
        for trozo in trocear_guia(doc.read_text(encoding="utf-8-sig")):
            trozos.append({"documento": doc.name, **trozo})
    return trozos


def _huella(documentos):
    """Cambia si cambia el contenido, el nombre o el número de documentos."""
    h = hashlib.sha256()
    for doc in documentos:
        h.update(doc.name.encode("utf-8") + b"\0" + doc.read_bytes() + b"\0")
    return h.hexdigest()


def indexar(rutas, forzar=False):
    """Trocea y vectoriza los documentos y guarda el índice. Devuelve (índice, si_ha_cambiado)."""
    from . import rag
    from .config import RAG_EMBEDDING_MODEL, RAG_INDEX_FILE
    from .storage import atomic_write_json

    documentos = localizar_documentos(rutas)
    huella = _huella(documentos)

    previo = rag.leer_indice()
    if (not forzar and previo and previo.get("sha256") == huella
            and previo.get("modelo_embedding") == RAG_EMBEDDING_MODEL):
        return previo, False

    trozos = trocear_documentos(documentos)
    if not trozos:
        raise SystemExit("No se ha obtenido ningún trozo de texto de los documentos.")
    vectores = rag.vectorizar_trozos(trozos)
    indice = {
        "version": 2,
        "documentos": [doc.name for doc in documentos],
        "sha256": huella,
        "modelo_embedding": RAG_EMBEDDING_MODEL,
        "dimensiones": len(vectores[0]),
        "creado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "trozos": [
            {**trozo, "vector": [round(x, 6) for x in vector]}
            for trozo, vector in zip(trozos, vectores)
        ],
    }
    atomic_write_json(RAG_INDEX_FILE, indice)
    return indice, True


def _main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(prog="python -m server.rag_index", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="orden", required=True)
    p = sub.add_parser("trozos", help="muestra cómo se trocean los documentos (no usa los modelos)")
    p.add_argument("rutas", nargs="+", metavar="RUTA")
    p = sub.add_parser("indexar", help="vectoriza los documentos y guarda el índice")
    p.add_argument("rutas", nargs="+", metavar="RUTA")
    p.add_argument("--forzar", action="store_true", help="reindexa aunque nada haya cambiado")
    p = sub.add_parser("buscar", help="muestra la similitud de cada trozo con una pregunta")
    p.add_argument("pregunta")
    args = parser.parse_args(argv)

    if args.orden == "trozos":
        trozos = trocear_documentos(localizar_documentos(args.rutas))
        for i, trozo in enumerate(trozos, 1):
            print(f"[{i}] {_palabras(trozo['texto']):>4} palabras | {trozo['titulo']}")
        print(f"\n{len(trozos)} trozos")
        return

    from . import rag
    from .config import RAG_INDEX_FILE, RAG_MIN_SIMILARITY

    try:
        if args.orden == "indexar":
            indice, cambiado = indexar(args.rutas, args.forzar)
            estado = "Índice creado" if cambiado else "Nada ha cambiado; el índice ya estaba al día"
            print(f"{estado}: {len(indice['trozos'])} trozos de {', '.join(indice['documentos'])} "
                  f"({indice['modelo_embedding']}, {indice['dimensiones']} dimensiones)")
            print(f"Archivo: {RAG_INDEX_FILE}")
        else:
            similitudes, _ = rag.similitudes(args.pregunta)
            for similitud, trozo in similitudes:
                marca = "✔" if similitud >= RAG_MIN_SIMILARITY else " "
                print(f"{marca} {similitud:.3f}  {trozo['titulo']}")
            print(f"\nUmbral actual (ANON_RAG_MIN_SIMILITUD): {RAG_MIN_SIMILARITY}")
    except rag.ApiError as exc:
        raise SystemExit(exc.message)


if __name__ == "__main__":
    _main()
