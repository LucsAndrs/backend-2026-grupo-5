import pytest
from unittest.mock import patch
from app.excepciones import BusinessRuleError, ConflictError, ResourceNotFoundError
from app.repositories.venta_repositorio import venta_repositorio
from app.repositories.productos_repositorio import producto_repositorio
from app.schemas.venta_esquemas import VentaCreada
from app.schemas.pago_schemas import CrearPago
from app.services.venta_servicio import VentaServicio
from app.services.pago_servicio import procesar_pago

def test_stock_acumulado_de_producto_repetido(bd, producto):
    datos = VentaCreada(cliente="Ana", detalles=[{"id_producto": producto.id_producto, "cantidad_producto": 6}, {"id_producto": producto.id_producto, "cantidad_producto": 5}])
    with pytest.raises(BusinessRuleError):
        VentaServicio().crear_venta(bd, datos)
    assert producto_repositorio.obtener_por_id(bd, producto.id_producto).stock == 10
    assert venta_repositorio.listar_todas(bd) == []

def test_venta_persistida_descuenta_stock_y_genera_boleta(bd, producto, venta):
    guardada = venta_repositorio.obtener_por_id(bd, venta.id_venta)
    boleta = VentaServicio().generar_boleta(bd, venta.id_venta)
    assert guardada.total == 2000
    assert producto_repositorio.obtener_por_id(bd, producto.id_producto).stock == 8
    assert boleta.numero_boleta == guardada.numero_boleta
    assert boleta.items[0].cantidad == 2

def test_venta_pagada_no_se_elimina(bd, producto, venta):
    procesar_pago(bd, CrearPago(id_venta=venta.id_venta, monto=venta.total, metodo_pago="debito"))
    with pytest.raises(ConflictError):
        VentaServicio().eliminar_venta(bd, venta.id_venta)
    assert venta_repositorio.obtener_por_id(bd, venta.id_venta).id_venta == venta.id_venta
    assert producto_repositorio.obtener_por_id(bd, producto.id_producto).stock == 8

def test_rollback_si_falla_guardado(bd, producto, datos_venta):
    with patch.object(venta_repositorio, "crear_venta", side_effect=RuntimeError("fallo simulado")):
        with pytest.raises(RuntimeError):
            VentaServicio().crear_venta(bd, VentaCreada.model_validate(datos_venta))
    assert producto_repositorio.obtener_por_id(bd, producto.id_producto).stock == 10
    assert venta_repositorio.listar_todas(bd) == []

def test_listado_filtra_y_pagina(bd, venta, datos_venta):
    servicio = VentaServicio()
    segunda = servicio.crear_venta(bd, VentaCreada.model_validate({**datos_venta, "cliente": "Otro Cliente"}))
    pagina = servicio.listar_venta(bd, cliente="otro", pagina=1, limite=1)
    assert pagina.total == 1 and pagina.total_paginas == 1
    assert pagina.items[0].id_venta == segunda.id_venta
