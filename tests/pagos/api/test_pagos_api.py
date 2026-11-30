def test_registrar_pago_y_consultar(cliente_api, cabecera_usuario, venta):
    datos = {"id_venta": venta.id_venta, "monto": venta.total, "metodo_pago": "debito"}
    r = cliente_api.post("/pagos", json=datos, headers=cabecera_usuario)
    assert r.status_code == 201 and r.json()["estado_pago"] == "exitoso"
    id_pago = r.json()["id_pago"]
    assert cliente_api.get(f"/pagos/{id_pago}", headers=cabecera_usuario).json() == r.json()
    assert cliente_api.post("/pagos", json=datos, headers=cabecera_usuario).status_code == 409
    assert len(cliente_api.get("/pagos", headers=cabecera_usuario).json()) == 1

def test_pago_invalido(cliente_api, cabecera_usuario, venta):
    r = cliente_api.post("/pagos", json={"id_venta": venta.id_venta, "monto": 0, "metodo_pago": "debito"}, headers=cabecera_usuario)
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"

def test_pago_exige_token(cliente_api):
    assert cliente_api.get("/pagos").status_code == 401
