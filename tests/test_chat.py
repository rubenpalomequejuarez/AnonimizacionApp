"""Chat de ayuda (server/rag.py, server/rag_index.py, server/routes_chat.py).

LM Studio no se usa en los tests: se sustituyen las llamadas de embeddings y de chat.
"""
import importlib

import pytest


# ============================================================
# CONEXIÓN CON LM STUDIO
# ============================================================

def test_url_de_lm_studio_solo_local(env):
    assert env.config.url_local("http://host.docker.internal:1234/v1/") == "http://host.docker.internal:1234/v1"
    with pytest.raises(ValueError):
        env.config.url_local("https://api.ejemplo.com/v1")


# ============================================================
# INDEXACIÓN
# ============================================================

def test_prefijos_de_embeddinggemma(env, monkeypatch):
    modulo = importlib.import_module("server.rag")
    monkeypatch.setattr(modulo, "RAG_EMBEDDING_MODEL", "text-embedding-embeddinggemma-300m")
    assert modulo._texto_pregunta("hola") == "task: search result | query: hola"
    assert modulo._texto_trozo({"titulo": "T", "texto": "x"}) == "title: T | text: x"
    monkeypatch.setattr(modulo, "RAG_EMBEDDING_MODEL", "otro-modelo")
    assert modulo._texto_pregunta("hola") == "hola"


# Cada apartado necesita al menos MIN_PALABRAS (20) palabras o se descarta.
GUIA = """# Guía de usuario

## Abrir un documento

Pulsa el botón Abrir PDF de la barra superior y elige el archivo que quieras revisar en tu equipo. El texto aparece en el panel izquierdo.
"""


FAQ = """# Preguntas frecuentes

<!-- Nota para quien edita: no debe indexarse ni contar como trozo. -->

## Guardar

### ¿Cómo guardo el resultado?

Pulsa el botón Guardar de la barra superior y elige el formato que prefieras entre PDF, TXT o JSON. Se descarga el resultado de la página actual.
"""


def test_indexa_varios_documentos(env, monkeypatch, tmp_path):
    rag_index = importlib.import_module("server.rag_index")
    rag = importlib.import_module("server.rag")
    monkeypatch.setattr(rag, "vectorizar_trozos", lambda trozos: [[1.0, 0.0, 0.0] for _ in trozos])

    carpeta = tmp_path / "ayuda"
    carpeta.mkdir()
    (carpeta / "guia-usuario.md").write_text(GUIA, encoding="utf-8")
    (carpeta / "preguntas-frecuentes.md").write_text(FAQ, encoding="utf-8")

    indice, cambiado = rag_index.indexar([str(carpeta)])
    assert cambiado
    assert indice["documentos"] == ["guia-usuario.md", "preguntas-frecuentes.md"]
    titulos = {t["documento"]: t["titulo"] for t in indice["trozos"]}
    assert titulos["preguntas-frecuentes.md"] == "Preguntas frecuentes › Guardar › ¿Cómo guardo el resultado?"
    assert len(indice["trozos"]) == 2          # el comentario HTML no es un trozo

    # Sin cambios no se vuelve a vectorizar; al editar un documento, sí.
    assert rag_index.indexar([str(carpeta)])[1] is False
    (carpeta / "preguntas-frecuentes.md").write_text(FAQ + "\n", encoding="utf-8")
    assert rag_index.indexar([str(carpeta)])[1] is True


def test_rechaza_rutas_inexistentes(env, tmp_path):
    rag_index = importlib.import_module("server.rag_index")
    with pytest.raises(SystemExit):
        rag_index.localizar_documentos([str(tmp_path / "no-existe")])
