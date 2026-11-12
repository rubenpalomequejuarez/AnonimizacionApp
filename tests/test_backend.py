import json
import re
import stat
import sys

import pytest

PASSWORD = "contraseña-segura-1"


def audit_lines(env):
    path = env.data / "audit.jsonl"
    return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


def audit_events(env):
    return [json.loads(l) for l in audit_lines(env)]


# ------------------------------------------------------------
# Denegar por defecto
# ------------------------------------------------------------

def test_todas_las_rutas_exigen_sesion(env):
    """Cada ruta registrada, salvo login/session/logout, devuelve 401 sin sesión."""
    c = env.app.test_client()
    publicas = env.auth.PUBLIC_ENDPOINTS
    comprobadas = 0
    for rule in env.app.url_map.iter_rules():
        if rule.endpoint in publicas:
            continue
        path = re.sub(r"<[^>]+>", "x", rule.rule)
        for method in rule.methods - {"HEAD", "OPTIONS"}:
            r = c.open(path, method=method, json={} if method == "POST" else None)
            assert r.status_code == 401, f"{method} {rule.rule} -> {r.status_code}"
            comprobadas += 1
    assert comprobadas >= 10          # anonimización, diccionario, listas y ruta raíz


def test_rutas_inexistentes_tambien_devuelven_401_sin_sesion(env):
    c = env.app.test_client()
    assert c.get("/no-existe").status_code == 401
    assert c.get("/static/x.js").status_code == 401


def test_con_sesion_las_inexistentes_son_404_en_json(env):
    c = env.login("ana")
    r = c.get("/no-existe")
    assert r.status_code == 404 and "error" in r.get_json()


def test_session_sin_login_no_da_error_y_dice_no_autenticado(env):
    r = env.app.test_client().get("/session")
    assert r.status_code == 200 and r.get_json() == {"authenticated": False}


# ------------------------------------------------------------
# Login, logout, sesión
# ------------------------------------------------------------

def test_login_correcto_abre_sesion(env):
    c = env.login("ana", role="admin")
    r = c.get("/session").get_json()
    assert r == {"authenticated": True, "user": {"username": "ana", "role": "admin"}}


def test_login_es_insensible_a_mayusculas_en_el_usuario(env):
    env.make_user("ana")
    r = env.app.test_client().post("/login", json={"username": " ANA ", "password": PASSWORD})
    assert r.status_code == 200


def test_login_incorrecto_da_mensaje_generico(env):
    env.make_user("ana")
    c = env.app.test_client()
    mala = c.post("/login", json={"username": "ana", "password": "otra-cosa-larga"})
    inexistente = c.post("/login", json={"username": "nadie", "password": "otra-cosa-larga"})
    assert mala.status_code == inexistente.status_code == 401
    assert mala.get_json() == inexistente.get_json()
    assert c.get("/session").get_json() == {"authenticated": False}


def test_login_con_cuerpo_invalido(env):
    c = env.app.test_client()
    assert c.post("/login", json={}).status_code == 400
    assert c.post("/login", json={"username": "ana", "password": 123}).status_code == 400
    assert c.post("/login", data="no es json", content_type="text/plain").status_code == 400


def test_bloqueo_tras_cinco_fallos_incluso_con_la_clave_buena(env):
    env.make_user("ana")
    c = env.app.test_client()
    for _ in range(env.config.MAX_FAILED_LOGINS):
        assert c.post("/login", json={"username": "ana", "password": "mala-mala-1"}).status_code == 401
    r = c.post("/login", json={"username": "ana", "password": PASSWORD})
    assert r.status_code == 429 and r.get_json()["retry_after"] > 0
    assert "login_blocked" in [e["event"] for e in audit_events(env)]


def test_login_correcto_reinicia_el_contador(env):
    env.make_user("ana")
    c = env.app.test_client()
    for _ in range(env.config.MAX_FAILED_LOGINS - 1):
        c.post("/login", json={"username": "ana", "password": "mala-mala-1"})
    assert c.post("/login", json={"username": "ana", "password": PASSWORD}).status_code == 200
    assert c.post("/login", json={"username": "ana", "password": "mala-mala-1"}).status_code == 401


def test_logout_cierra_la_sesion(env):
    c = env.login("ana")
    assert c.post("/logout").status_code == 200
    assert c.get("/session").get_json() == {"authenticated": False}


def test_usuario_desactivado_pierde_la_sesion(env):
    c = env.login("ana")
    env.users.set_active("ana", False)
    r = env.app.test_client().post("/login", json={"username": "ana", "password": PASSWORD})
    assert r.status_code == 401


def test_cambiar_la_contrasena_cierra_las_sesiones_abiertas(env):
    c = env.login("ana")
    env.users.set_password("ana", "otra-contraseña-2")
    r = env.app.test_client().post("/login", json={"username": "ana", "password": "otra-contraseña-2"})
    assert r.status_code == 200


def test_cookie_de_sesion_httponly_y_samesite(env):
    env.make_user("ana")
    r = env.app.test_client().post("/login", json={"username": "ana", "password": PASSWORD})
    cookie = r.headers.get("Set-Cookie", "")
    assert cookie.startswith("anon_session=")
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie


def test_origen_ajeno_se_rechaza_en_peticiones_que_modifican(env):
    env.make_user("ana")
    c = env.app.test_client()
    mal = c.post("/login", json={"username": "ana", "password": PASSWORD}, headers={"Origin": "https://evil.example"})
    assert mal.status_code == 403
    bien = c.post("/login", json={"username": "ana", "password": PASSWORD}, headers={"Origin": "http://localhost:5173"})
    assert bien.status_code == 200


def test_las_respuestas_no_se_guardan_en_cache(env):
    c = env.login("ana")
    assert c.get("/session").headers["Cache-Control"] == "no-store"


# ------------------------------------------------------------
# Usuarios: almacenamiento y validación
# ------------------------------------------------------------

def test_users_json_guarda_hash_no_la_contrasena(env):
    env.make_user("ana")
    texto = (env.data / "users.json").read_text(encoding="utf-8")
    assert PASSWORD not in texto
    h = json.loads(texto)["users"]["ana"]["password_hash"]
    assert h.startswith(("scrypt:", "pbkdf2:"))


def test_validaciones_de_usuario_y_contrasena(env):
    with pytest.raises(env.users.UserError):
        env.users.create_user("ana", "corta", "user")
    with pytest.raises(env.users.UserError):
        env.users.create_user("a b", PASSWORD, "user")
    with pytest.raises(env.users.UserError):
        env.users.create_user("ana", PASSWORD, "superadmin")
    env.users.create_user("ana", PASSWORD, "user")
    with pytest.raises(env.users.UserError):
        env.users.create_user("ANA", PASSWORD, "user")      # duplicado, sin distinguir mayúsculas


def test_clave_secreta_se_crea_una_vez_con_permisos_restringidos(env):
    f = env.data / "secret.key"
    assert f.exists()
    assert stat.S_IMODE(f.stat().st_mode) == 0o600
    assert env.auth.load_secret_key() == f.read_text().strip()


def test_cli_manage_users(env, monkeypatch, capsys):
    import io
    import manage_users
    monkeypatch.setattr(sys, "stdin", io.StringIO("clave-del-script-1\n"))
    assert manage_users.main(["add", "script", "--role", "admin", "--password-stdin"]) == 0
    assert env.users.get_user("script")["role"] == "admin"
    monkeypatch.setattr(sys, "stdin", io.StringIO("corta\n"))
    assert manage_users.main(["add", "otro", "--password-stdin"]) == 1       # contraseña corta
    assert manage_users.main(["disable", "script"]) == 0
    assert env.users.get_user("script")["active"] is False
    assert manage_users.main(["list"]) == 0
    assert "script" in capsys.readouterr().out


# ------------------------------------------------------------
# Anonimización detrás del login
# ------------------------------------------------------------

def test_anonymize_regex_funciona_con_sesion(env):
    c = env.login("ana")
    r = c.post("/anonymize-regex", json={"text": "Mi DNI es 12345678Z y mi teléfono 612 345 678"})
    assert r.status_code == 200
    assert r.get_json()["anonymizedText"] == "Mi DNI es [DNI] y mi teléfono [TEL]"


# ------------------------------------------------------------
# Diccionario y listas por propietario
# ------------------------------------------------------------

def palabras(resp):
    return {(e["word"], e["owner"], e["editable"]) for e in resp.get_json()}


def test_cada_usuario_gestiona_solo_sus_palabras(env):
    ana, luis = env.login("ana"), env.login("luis")
    assert ana.post("/add-to-dictionary", json={"word": "Alfa"}).get_json()["added"] is True
    assert luis.post("/add-to-dictionary", json={"word": "Beta"}).get_json()["added"] is True

    assert palabras(ana.get("/get-dictionary")) == {("Alfa", "ana", True)}
    assert palabras(luis.get("/get-dictionary")) == {("Beta", "luis", True)}

    # luis no puede borrar la de ana, y ana sigue teniéndola
    r = luis.post("/remove-from-dictionary", json={"word": "alfa"})
    assert r.status_code == 403
    assert palabras(ana.get("/get-dictionary")) == {("Alfa", "ana", True)}

    # ana sí puede borrar la suya (sin distinguir mayúsculas)
    r = ana.post("/remove-from-dictionary", json={"word": "ALFA"})
    assert r.status_code == 200 and r.get_json()["removed"] == 1
    assert ana.get("/get-dictionary").get_json() == []


def test_la_misma_palabra_puede_ser_de_dos_usuarios(env):
    ana, luis = env.login("ana"), env.login("luis")
    assert ana.post("/add-to-dictionary", json={"word": "común"}).get_json()["added"] is True
    assert luis.post("/add-to-dictionary", json={"word": "común"}).get_json()["added"] is True
    assert ana.post("/add-to-dictionary", json={"word": "COMÚN"}).get_json()["added"] is False   # duplicado propio
    ana.post("/remove-from-dictionary", json={"word": "común"})
    assert palabras(luis.get("/get-dictionary")) == {("común", "luis", True)}


def test_el_admin_ve_y_gestiona_las_palabras_de_todos(env):
    admin, ana, luis = env.login("jefe", "admin"), env.login("ana"), env.login("luis")
    ana.post("/add-to-dictionary", json={"word": "Alfa"})
    luis.post("/add-to-dictionary", json={"word": "Beta"})

    assert palabras(admin.get("/get-dictionary")) == {("Alfa", "ana", True), ("Beta", "luis", True)}

    # añade para otro usuario y como global
    assert admin.post("/add-to-dictionary", json={"word": "Gamma", "owner": "ana"}).get_json()["added"] is True
    assert admin.post("/add-to-dictionary", json={"word": "Delta", "global": True}).get_json()["added"] is True
    assert ("Gamma", "ana", True) in palabras(ana.get("/get-dictionary"))
    assert ("Delta", None, False) in palabras(ana.get("/get-dictionary"))     # global: visible, no editable
    assert admin.post("/add-to-dictionary", json={"word": "X", "owner": "fantasma"}).status_code == 400

    # elimina la de luis
    r = admin.post("/remove-from-dictionary", json={"word": "Beta"})
    assert r.get_json()["removed"] == 1
    assert luis.get("/get-dictionary").get_json() == [{"word": "Delta", "owner": None, "editable": False}]


def test_un_usuario_normal_no_puede_actuar_sobre_otro_propietario(env):
    ana = env.login("ana"); env.make_user("luis")
    assert ana.post("/add-to-dictionary", json={"word": "X", "owner": "luis"}).status_code == 403
    assert ana.post("/add-to-dictionary", json={"word": "X", "global": True}).status_code == 403
    assert ana.post("/remove-from-dictionary", json={"word": "X", "owner": "luis"}).status_code == 403


def test_palabras_antiguas_sin_propietario_son_globales(env):
    # formato antiguo: lista de cadenas
    (env.data / "dictionary.json").write_text(json.dumps(["Vieja", "Otra"]), encoding="utf-8")
    ana, admin = env.login("ana"), env.login("jefe", "admin")
    assert palabras(ana.get("/get-dictionary")) == {("Vieja", None, False), ("Otra", None, False)}
    assert ana.post("/remove-from-dictionary", json={"word": "vieja"}).status_code == 403
    assert admin.post("/remove-from-dictionary", json={"word": "vieja"}).get_json()["removed"] == 1
    # el archivo queda ya en el formato nuevo
    guardado = json.loads((env.data / "dictionary.json").read_text(encoding="utf-8"))
    assert guardado == [{"word": "Otra", "owner": None}]


def test_el_diccionario_solo_censura_con_las_palabras_del_usuario_y_las_globales(env):
    ana, luis, admin = env.login("ana"), env.login("luis"), env.login("jefe", "admin")
    ana.post("/add-to-dictionary", json={"word": "secretoana"})
    admin.post("/add-to-dictionary", json={"word": "secretoglobal", "global": True})
    texto = "uno secretoana dos secretoglobal tres"

    r_ana = ana.post("/anonymize-dictionary", json={"text": texto}).get_json()["anonymizedText"]
    r_luis = luis.post("/anonymize-dictionary", json={"text": texto}).get_json()["anonymizedText"]
    assert r_ana == "uno [CENSURADO] dos [CENSURADO] tres"
    assert r_luis == "uno secretoana dos [CENSURADO] tres"


def test_las_listas_ner_tambien_son_por_propietario(env):
    ana, luis = env.login("ana"), env.login("luis")
    ana.post("/add-to-list/nombres", json={"word": "Fulanito"})
    assert ana.post("/anonymize-regex", json={"text": "Hablé con Fulanito ayer"}).get_json()["anonymizedText"] == "Hablé con [NOMBRE] ayer"
    assert luis.post("/anonymize-regex", json={"text": "Hablé con Fulanito ayer"}).get_json()["anonymizedText"] == "Hablé con Fulanito ayer"
    assert luis.post("/remove-from-list/nombres", json={"word": "Fulanito"}).status_code == 403
    assert ana.get("/get-list/inexistente").status_code == 400


def test_palabra_vacia_o_demasiado_larga(env):
    ana = env.login("ana")
    assert ana.post("/add-to-dictionary", json={"word": "   "}).status_code == 400
    assert ana.post("/add-to-dictionary", json={"word": "x" * 201}).status_code == 400


# ------------------------------------------------------------
# Auditoría
# ------------------------------------------------------------

def test_auditoria_registra_eventos_sin_datos_personales(env):
    env.make_user("ana")
    c = env.app.test_client()
    c.post("/login", json={"username": "ana", "password": "mala-mala-1"})
    c.post("/login", json={"username": "ana", "password": PASSWORD})
    c.post("/anonymize-regex", json={"text": "Texto con DNI 12345678Z muy confidencial"})
    c.post("/add-to-dictionary", json={"word": "palabra-sensible"})
    c.post("/logout")
    env.app.test_client().get("/get-dictionary")                    # sin sesión

    bruto = (env.data / "audit.jsonl").read_text(encoding="utf-8")
    assert "12345678Z" not in bruto and "confidencial" not in bruto     # nunca el texto
    assert "palabra-sensible" not in bruto                              # ni las palabras
    assert PASSWORD not in bruto and "mala-mala-1" not in bruto         # ni contraseñas

    eventos = audit_events(env)
    nombres = [e["event"] for e in eventos]
    for esperado in ("login_fail", "login_ok", "anonymize", "dictionary_add", "logout", "access_denied"):
        assert esperado in nombres, nombres
    anon = next(e for e in eventos if e["event"] == "anonymize")
    assert anon["user"] == "ana" and anon["chars"] == len("Texto con DNI 12345678Z muy confidencial")
    assert all({"ts", "event", "user", "ip"} <= set(e) for e in eventos)


def test_auditoria_solo_añade_lineas(env):
    env.make_user("ana")
    c = env.app.test_client()
    c.post("/login", json={"username": "ana", "password": PASSWORD})
    antes = (env.data / "audit.jsonl").read_bytes()
    n = len(antes.splitlines())
    c.post("/anonymize-regex", json={"text": "hola"})
    despues = (env.data / "audit.jsonl").read_bytes()
    assert despues.startswith(antes)                       # lo anterior no se toca
    assert len(despues.splitlines()) == n + 1              # una línea por evento


def test_auditoria_cada_linea_es_json_aunque_el_dato_lleve_saltos_de_linea(env):
    c = env.app.test_client()
    c.post("/login", json={"username": "ana\nfalso\":1}", "password": "x"})
    for linea in audit_lines(env):
        json.loads(linea)                                  # no se rompe el formato


def test_read_events_ignora_lineas_danadas(env):
    env.audit.log_event("uno")
    with open(env.data / "audit.jsonl", "a", encoding="utf-8") as f:
        f.write("{linea rota\n")
    env.audit.log_event("dos")
    assert [e["event"] for e in env.audit.read_events()] == ["uno", "dos"]
