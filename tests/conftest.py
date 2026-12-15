"""Fixtures de los tests del backend.

Se usa una carpeta de datos temporal (ANON_DATA_DIR) y se sustituye server.models
por una versión simulada: los tests no cargan modelos de IA ni tocan tus datos reales.
"""
import sys
import types
import importlib
import pathlib
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _purge():
    for name in list(sys.modules):
        if name in ("backend", "server") or name.startswith("server."):
            del sys.modules[name]


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("ANON_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("ANON_SECRET_KEY", raising=False)
    _purge()

    fake = types.ModuleType("server.models")
    fake.ner = lambda text: []
    fake.nlp = None
    sys.modules["server.models"] = fake

    backend = importlib.import_module("backend")
    ns = SimpleNamespace(
        app=backend.app,
        data=tmp_path,
        users=importlib.import_module("server.users"),
        audit=importlib.import_module("server.audit"),
        auth=importlib.import_module("server.auth"),
        # Expone el blueprint del chat para probar sus rutas y lógica aislada.
        chat=importlib.import_module("server.chat"),
        config=importlib.import_module("server.config"),
        stats=importlib.import_module("server.stats"),
        resources=importlib.import_module("server.resources"),
    )
    ns.auth.reset_lockouts()

    def make_user(name, role="user", password="contraseña-segura-1"):
        ns.users.create_user(name, password, role)
        return password

    def login(name, role="user", password="contraseña-segura-1", client=None):
        """Crea el usuario (si no existe) y devuelve un cliente con sesión iniciada."""
        if not ns.users.get_user(name):
            make_user(name, role, password)
        c = client or ns.app.test_client()
        r = c.post("/login", json={"username": name, "password": password})
        assert r.status_code == 200, r.get_json()
        return c

    ns.make_user, ns.login = make_user, login
    yield ns
    _purge()
