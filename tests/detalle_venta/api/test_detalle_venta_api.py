def test_listar_y_consultar_detalle(cliente_api, cabecera_usuario, venta):
    ruta = f"/ventas/{venta.id_venta}/detalles"
    r = cliente_api.get(ruta, headers=cabecera_usuario)
    assert r.status_code == 200 and len(r.json()) == 1
    detalle = r.json()[0]
    assert detalle["id_venta"] == venta.id_venta and detalle["subtotal"] == 2000
    assert cliente_api.get(ruta + "/" + detalle["id_detalle"], headers=cabecera_usuario).json() == detalle

def test_detalle_no_existe(cliente_api, cabecera_usuario):
    r = cliente_api.get("/ventas/inexistente/detalles/inexistente", headers=cabecera_usuario)
    assert r.status_code == 404 and r.json()["error"]["code"] == "RESOURCE_NOT_FOUND"
    assert cliente_api.get("/ventas/inexistente/detalles", headers=cabecera_usuario).json() == []

def test_detalle_exige_token(cliente_api):
    assert cliente_api.get("/ventas/v/detalles").status_code == 401
