import pytest

def test_crear_consultar_boleta_y_eliminar(cliente_api, cabecera_usuario, datos_venta):
    respuesta = cliente_api.post("/ventas", json=datos_venta, headers=cabecera_usuario)
    assert respuesta.status_code == 201, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["total"] == 2000 and len(cuerpo["detalles"]) == 1
    ruta = f"/ventas/{cuerpo['id_venta']}"
    consulta = cliente_api.get(ruta, headers=cabecera_usuario)
    assert consulta.status_code == 200
    assert consulta.json()["numero_boleta"] == cuerpo["numero_boleta"]
    boleta = cliente_api.get(ruta + "/boleta", headers=cabecera_usuario)
    assert boleta.status_code == 200 and boleta.json()["total"] == 2000
    eliminada = cliente_api.delete(ruta, headers=cabecera_usuario)
    assert eliminada.status_code == 204 and eliminada.content == b""
    assert cliente_api.get(ruta, headers=cabecera_usuario).status_code == 404

@pytest.mark.parametrize("params", [{"pagina": 0}, {"limite": 101}, {"ordenar_por": "invalido"}])
def test_paginacion_invalida(cliente_api, cabecera_usuario, params):
    r = cliente_api.get("/ventas", params=params, headers=cabecera_usuario)
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"

def test_stock_insuficiente(cliente_api, cabecera_usuario, datos_venta):
    datos_venta["detalles"][0]["cantidad_producto"] = 11
    r = cliente_api.post("/ventas", json=datos_venta, headers=cabecera_usuario)
    assert r.status_code == 400 and r.json()["error"]["code"] == "BUSINESS_RULE_VIOLATION"

def test_listar_ventas(cliente_api, cabecera_usuario, venta):
    r = cliente_api.get("/ventas", params={"limite": 1}, headers=cabecera_usuario)
    assert r.status_code == 200
    assert r.json()["total"] == 1 and r.json()["items"][0]["id_venta"] == venta.id_venta

def test_ventas_exige_token(cliente_api):
    r = cliente_api.get("/ventas")
    assert r.status_code == 401 and r.headers["WWW-Authenticate"].startswith("Bearer")


def test_venta_invalida_devuelve_422(cliente_api, cabecera_usuario):
    r = cliente_api.post("/ventas", json={"cliente": " ", "detalles": []}, headers=cabecera_usuario)
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"

def test_conserva_ejemplos_openapi(cliente_api):
    rutas = cliente_api.get("/openapi.json").json()["paths"]
    casos = [("/ventas", "post", "201", "venta_creada"), ("/ventas", "get", "200", "ventas_paginadas"), ("/ventas/{id_venta}", "get", "200", "venta_encontrada"), ("/ventas/{id_venta}/boleta", "get", "200", "boleta_encontrada")]
    for ruta, metodo, codigo, nombre in casos:
        ejemplos = rutas[ruta][metodo]["responses"][codigo]["content"]["application/json"]["examples"]
        assert nombre in ejemplos
