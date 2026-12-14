import io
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


def test_usuario_desactivado_con_clave_correcta_recibe_el_motivo(env):
    env.make_user("ana")
    env.users.set_active("ana", False)
    c = env.app.test_client()
    r = c.post("/login", json={"username": "ana", "password": PASSWORD})
    assert r.status_code == 403
    assert r.get_json()["reason"] == "account_disabled" and "desactivada" in r.get_json()["error"]
    assert c.get("/session").get_json() == {"authenticated": False}          # no abre sesión
    assert "login_disabled" in [e["event"] for e in audit_events(env)]


def test_usuario_desactivado_con_clave_incorrecta_recibe_el_mensaje_generico(env):
    """El motivo solo se revela con la contraseña correcta: no sirve para descubrir usuarios."""
    env.make_user("ana")
    env.users.set_active("ana", False)
    c = env.app.test_client()
    desactivado = c.post("/login", json={"username": "ana", "password": "otra-cosa-larga"})
    inexistente = c.post("/login", json={"username": "nadie", "password": "otra-cosa-larga"})
    assert desactivado.status_code == inexistente.status_code == 401
    assert desactivado.get_json() == inexistente.get_json()


def test_login_de_cuenta_desactivada_no_cuenta_como_intento_fallido(env):
    env.make_user("ana")
    env.users.set_active("ana", False)
    c = env.app.test_client()
    for _ in range(env.config.MAX_FAILED_LOGINS + 1):
        assert c.post("/login", json={"username": "ana", "password": PASSWORD}).status_code == 403
    env.users.set_active("ana", True)
    assert c.post("/login", json={"username": "ana", "password": PASSWORD}).status_code == 200


def test_usuario_desactivado_pierde_la_sesion_y_se_le_explica(env):
    c = env.login("ana")
    env.users.set_active("ana", False)
    r = c.post("/anonymize-regex", json={"text": "hola"})
    assert r.status_code == 401 and r.get_json()["reason"] == "account_disabled"
    # La sesión ya se ha cerrado: las siguientes peticiones son un 401 normal
    r = c.post("/anonymize-regex", json={"text": "hola"})
    assert r.status_code == 401 and "reason" not in r.get_json()


def test_session_explica_que_la_cuenta_se_ha_desactivado(env):
    c = env.login("ana")
    env.users.set_active("ana", False)
    r = c.get("/session").get_json()
    assert r["authenticated"] is False and r["reason"] == "account_disabled"
    assert c.get("/session").get_json() == {"authenticated": False}


def test_sesion_con_contrasena_cambiada_no_revela_motivo(env):
    """Si además cambió la contraseña, la sesión vieja ya no prueba ser del titular."""
    c = env.login("ana")
    env.users.set_password("ana", "otra-contraseña-2")
    env.users.set_active("ana", False)
    assert c.get("/session").get_json() == {"authenticated": False}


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
    assert manage_users.main(["disable", "script"]) == 1                     # es el único admin
    env.make_user("jefa", role="admin")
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


@pytest.mark.parametrize("ruta", ["/anonymize", "/anonymize-regex", "/anonymize-dictionary"])
@pytest.mark.parametrize("cuerpo", [None, [], {"text": 123}, {"text": ""}])
def test_anonimizar_con_cuerpo_invalido_da_400(env, ruta, cuerpo):
    c = env.login("ana")
    r = c.post(ruta, json=cuerpo) if cuerpo is not None else c.post(ruta, data="no es json")
    assert r.status_code == 400
    assert "error" in r.get_json()


def test_anonymize_con_tipos_invalidos_da_400(env):
    c = env.login("ana")
    r = c.post("/anonymize", json={"text": "hola", "tipos": "NOMBRE"})
    assert r.status_code == 400


def test_los_errores_de_la_api_son_json_y_no_se_cachean(env):
    c = env.login("ana")
    r = c.get("/anonymize")                                   # método no permitido
    assert r.status_code == 405 and "error" in r.get_json()
    r = env.app.test_client().get("/get-dictionary")          # error lanzado en before_request
    assert r.status_code == 401 and r.get_json() == {"error": "No autenticado"}
    assert r.headers["Cache-Control"] == "no-store"
    r = c.get("/get-list/inexistente")
    assert r.status_code == 400 and r.get_json() == {"error": "Tipo inválido"}


def test_api_error_incluye_campos_extra(env):
    from server.errors import ApiError
    with env.app.test_request_context():
        resp, status = ApiError("Espera", status=429, retry_after=30).to_response()
    assert status == 429 and resp.get_json() == {"error": "Espera", "retry_after": 30}


def test_un_error_interno_no_se_muestra_al_cliente(env, monkeypatch):
    import server.routes_anonymize as rutas

    def falla(*_a, **_k):
        raise RuntimeError("detalle interno /ruta/secreta")

    monkeypatch.setattr(rutas, "anonymize_text_regex", falla)
    r = env.login("ana").post("/anonymize-regex", json={"text": "hola"})
    assert r.status_code == 500
    assert r.get_json() == {"error": "Error interno del servidor"}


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


def test_el_diccionario_solo_censura_palabras_completas(env):
    ana = env.login("ana")
    ana.post("/add-to-dictionary", json={"word": "Ana"})
    ana.post("/add-to-dictionary", json={"word": "Ana María"})
    texto = "Mariana habló con ANA y con Ana María."
    r = ana.post("/anonymize-dictionary", json={"text": texto}).get_json()["anonymizedText"]
    assert r == "Mariana habló con [CENSURADO] y con [CENSURADO]."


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


# ------------------------------------------------------------
# Panel de administración — usuarios
# ------------------------------------------------------------

ADMIN_POSTS = [
    ("/admin/users", {"username": "nuevo", "password": PASSWORD, "role": "user"}),
    ("/admin/users/ana/role", {"role": "admin"}),
    ("/admin/users/ana/active", {"active": False}),
    ("/admin/users/ana/password", {"password": "otra-contraseña-2"}),
]


def test_un_usuario_normal_no_accede_al_panel_admin(env):
    c = env.login("ana")
    assert c.get("/admin/users").status_code == 403
    for path, body in ADMIN_POSTS:
        assert c.post(path, json=body).status_code == 403, path
    assert env.users.get_user("ana")["role"] == "user"          # nada ha cambiado
    assert env.users.get_user("nuevo") is None
    prohibidos = [e for e in audit_events(env) if e["event"] == "forbidden"]
    assert len(prohibidos) == 1 + len(ADMIN_POSTS) and prohibidos[0]["action"] == "admin"


def test_admin_lista_usuarios_sin_hashes(env):
    c = env.login("jefa", role="admin")
    env.make_user("ana")
    r = c.get("/admin/users")
    assert r.status_code == 200
    assert [u["username"] for u in r.get_json()] == ["ana", "jefa"]
    assert "password_hash" not in r.get_data(as_text=True) and '"pv"' not in r.get_data(as_text=True)


def test_admin_crea_y_gestiona_usuarios(env):
    c = env.login("jefa", role="admin")
    r = c.post("/admin/users", json={"username": "Luis", "password": PASSWORD, "role": "user"})
    assert r.status_code == 200 and "luis" in [u["username"] for u in r.get_json()["users"]]

    assert c.post("/admin/users/luis/role", json={"role": "admin"}).status_code == 200
    assert env.users.get_user("luis")["role"] == "admin"

    assert c.post("/admin/users/luis/active", json={"active": False}).status_code == 200
    assert env.users.get_user("luis")["active"] is False
    assert c.post("/admin/users/luis/active", json={"active": True}).status_code == 200
    assert env.users.get_user("luis")["active"] is True


def test_admin_cambia_la_contrasena_y_cierra_la_sesion_del_usuario(env):
    c = env.login("jefa", role="admin")
    luis = env.login("luis")
    assert c.post("/admin/users/luis/password", json={"password": "nueva-clave-segura"}).status_code == 200
    assert luis.get("/session").get_json() == {"authenticated": False}
    r = env.app.test_client().post("/login", json={"username": "luis", "password": "nueva-clave-segura"})
    assert r.status_code == 200


def test_admin_validaciones_devuelven_400_con_mensaje(env):
    c = env.login("jefa", role="admin")
    env.make_user("ana")
    casos = [
        ("/admin/users", {"username": "ana", "password": PASSWORD}),           # ya existe
        ("/admin/users", {"username": "x", "password": PASSWORD}),             # nombre inválido
        ("/admin/users", {"username": "otro", "password": "corta"}),           # contraseña corta
        ("/admin/users", {"username": "otro", "password": PASSWORD, "role": "root"}),
        ("/admin/users/ana/role", {"role": "root"}),
        ("/admin/users/ana/active", {"active": "no"}),
        ("/admin/users/ana/password", {"password": "corta"}),
        ("/admin/users/nadie/role", {"role": "admin"}),                        # no existe
    ]
    for path, body in casos:
        r = c.post(path, json=body)
        assert r.status_code == 400 and r.get_json()["error"], (path, body)
    assert c.post("/admin/users", data="no es json", content_type="text/plain").status_code == 400


def test_el_admin_no_puede_quitarse_permisos_a_si_mismo(env):
    c = env.login("jefa", role="admin")
    env.make_user("otra", role="admin")                     # aunque haya otro admin
    assert c.post("/admin/users/jefa/role", json={"role": "user"}).status_code == 400
    assert c.post("/admin/users/jefa/active", json={"active": False}).status_code == 400
    assert env.users.get_user("jefa")["role"] == "admin" and env.users.get_user("jefa")["active"]


def test_siempre_queda_al_menos_un_admin_activo(env):
    env.make_user("jefa", role="admin")
    with pytest.raises(env.users.UserError):
        env.users.set_role("jefa", "user")
    with pytest.raises(env.users.UserError):
        env.users.set_active("jefa", False)
    env.make_user("otra", role="admin")
    env.users.set_active("jefa", False)                     # ahora sí: queda "otra"
    with pytest.raises(env.users.UserError):
        env.users.set_role("otra", "user")
    assert env.users.get_user("otra")["role"] == "admin"


def test_auditoria_del_panel_registra_objetivo_sin_contrasenas(env):
    c = env.login("jefa", role="admin")
    c.post("/admin/users", json={"username": "luis", "password": "clave-secreta-luis"})
    c.post("/admin/users/luis/password", json={"password": "otra-clave-secreta"})
    c.post("/admin/users/luis/role", json={"role": "admin"})
    c.post("/admin/users/luis/active", json={"active": False})
    eventos = [e for e in audit_events(env) if e["event"].startswith("admin_")]
    assert [e["event"] for e in eventos] == [
        "admin_user_create", "admin_user_password", "admin_user_role", "admin_user_active"]
    assert all(e["user"] == "jefa" and e["target"] == "luis" for e in eventos)
    texto = (env.data / "audit.jsonl").read_text(encoding="utf-8")
    assert "clave-secreta-luis" not in texto and "otra-clave-secreta" not in texto


def test_los_cambios_del_admin_afectan_al_instante_a_la_sesion_del_usuario(env):
    c = env.login("jefa", role="admin")
    luis = env.login("luis")
    assert luis.get("/admin/users").status_code == 403
    c.post("/admin/users/luis/role", json={"role": "admin"})
    assert luis.get("/admin/users").status_code == 200       # el rol se lee en cada petición
    c.post("/admin/users/luis/active", json={"active": False})
    assert luis.get("/admin/users").status_code == 401       # desactivado: pierde la sesión


# ------------------------------------------------------------
# Panel de administración — estadísticas
# ------------------------------------------------------------

def _set_created(env, name, value):
    """Cambia la fecha de alta guardada en users.json (para simular cuentas antiguas)."""
    path = env.data / "users.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["users"][name]["created"] = value
    path.write_text(json.dumps(data), encoding="utf-8")


def test_un_usuario_normal_no_ve_las_estadisticas(env):
    c = env.login("ana")
    assert c.get("/admin/stats").status_code == 403
    assert [e["action"] for e in audit_events(env) if e["event"] == "forbidden"] == ["admin"]


def test_estadisticas_resumen_de_usuarios(env):
    c = env.login("jefa", role="admin")
    env.make_user("otra", role="admin")
    env.make_user("ana")
    env.make_user("luis")
    env.make_user("inactivo")
    env.users.set_active("inactivo", False)
    env.users.set_active("otra", False)                      # admin desactivada: no cuenta
    _set_created(env, "luis", "2020-01-01T00:00:00Z")       # alta antigua: no es nueva
    _set_created(env, "ana", "fecha-rota")                   # dato dañado: se ignora

    r = c.get("/admin/stats")
    assert r.status_code == 200
    body = r.get_json()
    assert body["period_days"] == env.config.STATS_PERIOD_DAYS
    assert body["users"] == {
        "total": 5, "active": 3, "inactive": 2, "active_admins": 1, "new": 3,
    }


def test_estadisticas_altas_nuevas_respetan_el_periodo(env):
    from datetime import datetime, timedelta, timezone
    env.make_user("ana")
    env.make_user("luis")
    ahora = datetime.now(timezone.utc)
    _set_created(env, "ana", (ahora - timedelta(days=29)).isoformat())
    _set_created(env, "luis", (ahora - timedelta(days=31)).isoformat())
    assert env.stats.summary(now=ahora)["users"]["new"] == 1
    assert env.stats.summary(now=ahora.replace(tzinfo=None))["users"]["new"] == 1   # sin zona: UTC


# ------------------------------------------------------------
# Recursos de los contenedores (Prometheus simulado: no hace falta Docker)
# ------------------------------------------------------------

MiB, GiB = 2**20, 2**30


def _fake_prometheus(env, monkeypatch, *, cores=4, mem_total=8 * GiB, cpu=None, quota=None,
                     mem=None, mem_limit=None, caido=False, proyecto="proyecto"):
    """Sustituye resources.query() por respuestas fijas. Devuelve la lista de consultas PromQL hechas.

    cpu / quota / mem / mem_limit: {servicio: valor}, como los devolvería Prometheus.
    """
    res = env.resources
    monkeypatch.setattr(res, "PROMETHEUS_URL", "http://prometheus:9090")
    monkeypatch.setattr(res, "COMPOSE_PROJECT", proyecto)
    consultas = []

    def por_servicio(datos):
        return [({res.SERVICE_LABEL: s}, float(v)) for s, v in (datos or {}).items()]

    def query(promql, url=None, timeout=None):
        consultas.append(promql)
        if caido:
            raise res.PrometheusError("conexión rechazada")
        if promql == "max(machine_cpu_cores)":
            return [({}, float(cores))] if cores else []
        if promql == "max(machine_memory_bytes)":
            return [({}, float(mem_total))] if mem_total else []
        for metrica, datos in (("container_cpu_usage_seconds_total", cpu),
                               ("container_spec_cpu_quota", quota),
                               ("container_memory_working_set_bytes", mem),
                               ("container_spec_memory_limit_bytes", mem_limit)):
            if metrica in promql:
                return por_servicio(datos)
        raise AssertionError(f"consulta no prevista: {promql}")

    monkeypatch.setattr(res, "query", query)
    return consultas


def _por_servicio(resumen):
    return {c["service"]: c for c in resumen["containers"]}


def test_recursos_sin_limites_usan_los_nucleos_y_la_ram_de_la_maquina(env, monkeypatch):
    _fake_prometheus(env, monkeypatch, cpu={"api": 2.0, "web": 0.04, "ollama": 0.5},
                     mem={"api": GiB, "web": 100 * MiB, "ollama": 2 * GiB},
                     mem_limit={"api": 0, "web": 0, "ollama": 0})
    r = env.resources.summary()
    assert r["available"] is True
    assert [c["service"] for c in r["containers"]] == ["api", "web", "ollama"]
    api, web, ollama = (_por_servicio(r)[name] for name in ("api", "web", "ollama"))
    assert api["running"] is True
    assert api["cpu"] == {"percent": 50.0, "cores_used": 2.0, "cores_limit": 4.0}
    assert api["memory"] == {"percent": 12.5, "used_bytes": GiB, "limit_bytes": 8 * GiB, "limited": False}
    assert web["cpu"]["percent"] == 1.0
    assert web["memory"]["percent"] == 1.2                                 # 100 MiB de 8 GiB
    assert ollama["memory"]["percent"] == 25.0


def test_recursos_con_limites_de_docker(env, monkeypatch):
    # Equivale a cpus: 1.5 y mem_limit: 1g en compose.yaml
    _fake_prometheus(env, monkeypatch, cpu={"api": 0.75}, quota={"api": 1.5},
                     mem={"api": 512 * MiB}, mem_limit={"api": GiB})
    api = _por_servicio(env.resources.summary())["api"]
    assert api["cpu"] == {"percent": 50.0, "cores_used": 0.75, "cores_limit": 1.5}
    assert api["memory"] == {"percent": 50.0, "used_bytes": 512 * MiB, "limit_bytes": GiB, "limited": True}


def test_recursos_cuota_mayor_que_la_maquina_y_porcentaje_acotado(env, monkeypatch):
    _fake_prometheus(env, monkeypatch, cores=4, cpu={"api": 5.0}, quota={"api": 8.0},
                     mem={"api": 9 * GiB}, mem_limit={"api": 0})
    api = _por_servicio(env.resources.summary())["api"]
    assert api["cpu"]["cores_limit"] == 4.0
    assert api["cpu"]["percent"] == 100.0
    assert api["memory"]["percent"] == 100.0


def test_recursos_contenedor_parado(env, monkeypatch):
    _fake_prometheus(env, monkeypatch, cpu={"api": 0.1}, mem={"api": GiB}, mem_limit={"api": 0})
    web = _por_servicio(env.resources.summary())["web"]
    assert web == {"service": "web", "running": False, "cpu": None, "memory": None}


def test_recursos_cpu_aun_sin_datos(env, monkeypatch):
    # Recién arrancado: rate() necesita dos muestras, pero la memoria ya está
    _fake_prometheus(env, monkeypatch, cpu={}, mem={"api": GiB}, mem_limit={"api": 0})
    api = _por_servicio(env.resources.summary())["api"]
    assert api["running"] is True
    assert api["cpu"] is None
    assert api["memory"]["used_bytes"] == GiB


def test_recursos_motivos_de_no_disponible(env, monkeypatch):
    res = env.resources
    _fake_prometheus(env, monkeypatch, caido=True)
    assert res.summary() == {"available": False, "reason": "unreachable"}

    _fake_prometheus(env, monkeypatch, cores=None, mem_total=None)       # Prometheus sin datos de cAdvisor
    assert res.summary() == {"available": False, "reason": "no_data"}

    monkeypatch.setattr(res, "PROMETHEUS_URL", "")
    assert res.summary() == {"available": False, "reason": "not_configured"}


def test_recursos_las_consultas_filtran_por_proyecto_y_servicio(env, monkeypatch):
    consultas = _fake_prometheus(env, monkeypatch, mem={"api": GiB})
    env.resources.summary()
    de_contenedor = [q for q in consultas if "container_" in q]
    assert de_contenedor
    for q in de_contenedor:
        assert 'container_label_com_docker_compose_project="proyecto"' in q
        assert 'container_label_com_docker_compose_service=~"api|web|ollama"' in q
        assert 'container_label_com_docker_compose_oneoff="False"' in q      # fuera `docker run` manuales

    consultas = _fake_prometheus(env, monkeypatch, mem={"api": GiB}, proyecto="")
    env.resources.summary()
    assert not any("compose_project" in q for q in consultas)


def test_recursos_valores_entre_comillas_escapados(env):
    assert env.resources._quote('a"b\\c') == '"a\\"b\\\\c"'


class _Respuesta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def test_query_lee_la_respuesta_de_prometheus(env, monkeypatch):
    pedidas = []

    def urlopen(url, timeout):
        pedidas.append((url, timeout))
        return _Respuesta(json.dumps({"status": "success", "data": {"resultType": "vector", "result": [
            {"metric": {"container_label_com_docker_compose_service": "api"}, "value": [1700000000.0, "0.25"]},
        ]}}).encode())

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    r = env.resources.query('sum(rate(x{a="b"}[40s]))', url="http://prom:9090", timeout=2)
    assert r == [({"container_label_com_docker_compose_service": "api"}, 0.25)]
    url, timeout = pedidas[0]
    assert url.startswith("http://prom:9090/api/v1/query?query=")
    assert "%7Ba%3D%22b%22%7D" in url                                     # la consulta va codificada
    assert timeout == 2


@pytest.mark.parametrize("respuesta", [
    {"status": "error", "error": "parse error"},
    {"status": "success", "data": {"result": [{"metric": {}}]}},           # sin "value"
    ["no", "es", "un", "objeto"],
])
def test_query_respuestas_no_validas(env, monkeypatch, respuesta):
    monkeypatch.setattr("urllib.request.urlopen", lambda url, timeout: _Respuesta(json.dumps(respuesta).encode()))
    with pytest.raises(env.resources.PrometheusError):
        env.resources.query("up", url="http://prom:9090")


def test_query_sin_conexion(env, monkeypatch):
    import urllib.error

    def urlopen(url, timeout):
        raise urllib.error.URLError("Name or service not known")

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    with pytest.raises(env.resources.PrometheusError):
        env.resources.query("up", url="http://prometheus:9090")


# ------------------------------------------------------------
# Ruta GET /admin/resources
# ------------------------------------------------------------

def test_recursos_sin_sesion_dan_401(env):
    assert env.app.test_client().get("/admin/resources").status_code == 401


def test_un_usuario_normal_no_ve_los_recursos(env, monkeypatch):
    consultas = _fake_prometheus(env, monkeypatch, mem={"api": GiB})
    c = env.login("ana")
    r = c.get("/admin/resources")
    assert r.status_code == 403
    assert "containers" not in r.get_json()
    assert consultas == []                                                 # ni siquiera se consulta a Prometheus
    assert [e["action"] for e in audit_events(env) if e["event"] == "forbidden"] == ["admin"]


def test_admin_ve_los_recursos(env, monkeypatch):
    _fake_prometheus(env, monkeypatch, cpu={"api": 1.0, "web": 0.0, "ollama": 0.2},
                     mem={"api": GiB, "web": 100 * MiB, "ollama": 2 * GiB},
                     mem_limit={"api": 0, "web": 0, "ollama": 0})
    c = env.login("jefa", role="admin")
    r = c.get("/admin/resources")
    assert r.status_code == 200
    body = r.get_json()
    assert body["available"] is True
    assert _por_servicio(body)["api"]["cpu"]["percent"] == 25.0
    assert _por_servicio(body)["web"]["memory"]["used_bytes"] == 100 * MiB
    assert _por_servicio(body)["ollama"]["memory"]["used_bytes"] == 2 * GiB


def test_admin_sin_monitor_configurado_recibe_no_disponible(env, monkeypatch):
    monkeypatch.setattr(env.resources, "PROMETHEUS_URL", "")
    c = env.login("jefa", role="admin")
    r = c.get("/admin/resources")
    assert r.status_code == 200
    assert r.get_json() == {"available": False, "reason": "not_configured"}
