"""Chat de ayuda (server/rag.py, server/rag_index.py, server/routes_chat.py).

LM Studio no se usa en los tests: se sustituyen las llamadas de embeddings y de chat.
"""

import pytest


# ============================================================
# CONEXIÓN CON LM STUDIO
# ============================================================

def test_url_de_lm_studio_solo_local(env):
    assert env.config.url_local("http://host.docker.internal:1234/v1/") == "http://host.docker.internal:1234/v1"
    with pytest.raises(ValueError):
        env.config.url_local("https://api.ejemplo.com/v1")
