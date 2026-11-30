from app.repositories.usuario_repositorio import UsuarioRepositorio

def test_flujo_registro_login_refresh_logout(cliente_api, bd):
    datos = {"email": "login@example.com", "password": "ContrasenaSegura123!"}
    registro = cliente_api.post("/auth/registro", json=datos)
    assert registro.status_code == 201 and registro.json()["activo"] is False
    assert cliente_api.post("/auth/login", json=datos).status_code == 403
    UsuarioRepositorio().activar(bd, registro.json()["id_usuario"])
    login = cliente_api.post("/auth/login", json=datos)
    assert login.status_code == 200 and "httponly" in login.headers["set-cookie"].lower()
    token = login.json()["access_token"]
    assert cliente_api.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    anterior = login.cookies.get("refresh_token")
    refresh = cliente_api.post("/auth/refresh")
    assert refresh.status_code == 200 and refresh.cookies.get("refresh_token") != anterior
    assert cliente_api.post("/auth/logout").status_code == 200
    assert cliente_api.post("/auth/refresh").status_code == 401

def test_me_sin_token(cliente_api):
    r = cliente_api.get("/auth/me")
    assert r.status_code == 401 and r.json()["error"]["code"] == "UNAUTHORIZED"

def test_openapi_declaracion_bearer(cliente_api):
    esquema = cliente_api.get("/openapi.json").json()
    assert esquema["components"]["securitySchemes"]["BearerAuth"]["scheme"] == "bearer"
    assert {"BearerAuth": []} in esquema["paths"]["/ventas"]["get"]["security"]
    assert not esquema["paths"]["/auth/login"]["post"].get("security")
