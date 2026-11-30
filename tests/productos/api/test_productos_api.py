def test_actualizar_y_consultar_producto(cliente_api, cabecera_usuario, producto):
    ruta = f"/productos/{producto.id_producto}"
    r = cliente_api.patch(ruta, json={"stock": 0}, headers=cabecera_usuario)
    assert r.status_code == 200, r.text
    assert cliente_api.get(ruta, headers=cabecera_usuario).json()["stock"] == 0

def test_categoria_inexistente(cliente_api, cabecera_usuario):
    r = cliente_api.post("/productos/", json=dict(nombre_producto="Jugo", descripcion="Jugo", stock=1, stock_minimo=0, id_categoria="no-existe", precio=100), headers=cabecera_usuario)
    assert r.status_code == 404 and r.json()["error"]["code"] == "RESOURCE_NOT_FOUND"

def test_producto_exige_token(cliente_api):
    assert cliente_api.get("/productos/").status_code == 401
