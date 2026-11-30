import pytest
from app.excepciones import ResourceNotFoundError
from app.services.detalle_venta_servicio import DetalleVentaServicio

def test_detalle_persistido_pertenece_a_venta(bd, venta, producto):
    servicio = DetalleVentaServicio()
    detalles = servicio.obtener_detalles_por_venta(bd, venta.id_venta)
    assert len(detalles) == 1
    detalle = servicio.obtener_detalle_especifico(bd, venta.id_venta, detalles[0].id_detalle)
    assert detalle.id_producto == producto.id_producto and detalle.subtotal == 2000
    with pytest.raises(ResourceNotFoundError):
        servicio.obtener_detalle_especifico(bd, "otra-venta", detalle.id_detalle)

def test_listado_sin_coincidencias(bd):
    assert DetalleVentaServicio().obtener_detalles_por_venta(bd, "no-existe") == []
