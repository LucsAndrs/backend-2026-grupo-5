def test_filtrar_categorias(cliente_api, cabecera_usuario, categoria):
    r = cliente_api.get("/categorias/", params={"nombre": "beb", "limite": 1}, headers=cabecera_usuario)
    assert r.status_code == 200
    assert r.json()["total"] == 1 and r.json()["items"][0]["id_categoria"] == categoria.id_categoria

def test_duplicado_devuelve_conflicto(cliente_api, cabecera_usuario, categoria):
    r = cliente_api.post("/categorias/", json={"nombre_categoria": "BEBIDAS", "descripcion": "Otra", "activa": True}, headers=cabecera_usuario)
    assert r.status_code == 409 and r.json()["error"]["code"] == "CONFLICT"

def test_categoria_exige_token(cliente_api):
    assert cliente_api.get("/categorias/").status_code == 401
