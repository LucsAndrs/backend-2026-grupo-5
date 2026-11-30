def test_admin_lista_usuarios_sin_hash(cliente_api, cabecera_admin, usuario_activo):
    r = cliente_api.get("/usuarios", headers=cabecera_admin)
    assert r.status_code == 200
    usuario = next(u for u in r.json() if u["id_usuario"] == usuario_activo.id_usuario)
    assert usuario["email"] == usuario_activo.email and "password_hash" not in usuario

def test_usuario_normal_no_administra(cliente_api, cabecera_usuario):
    r = cliente_api.get("/usuarios", headers=cabecera_usuario)
    assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN"

def test_desactivar_invalida_acceso(cliente_api, cabecera_admin, cabecera_usuario, usuario_activo):
    ruta = f"/usuarios/{usuario_activo.id_usuario}"
    assert cliente_api.post(ruta + "/desactivar", headers=cabecera_admin).status_code == 200
    assert cliente_api.get("/auth/me", headers=cabecera_usuario).status_code == 403
    assert cliente_api.post(ruta + "/activar", headers=cabecera_admin).status_code == 200
    assert cliente_api.get("/auth/me", headers=cabecera_usuario).status_code == 401
