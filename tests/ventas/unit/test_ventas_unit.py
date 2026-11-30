from datetime import date
from unittest.mock import Mock, patch
import pytest
from pydantic import ValidationError
from app.domain.venta import Venta
from app.domain.detalleventa import DetalleVenta
from app.excepciones import BusinessRuleError, InternalError
from app.schemas.venta_esquemas import VentaCreada
from app.services.venta_servicio import VentaServicio

@pytest.mark.parametrize("cliente", ["  ", "ab", "x" * 91])
def test_cliente_invalido(cliente):
    with pytest.raises(ValidationError):
        VentaCreada(cliente=cliente, detalles=[{"id_producto": "p", "cantidad_producto": 1}])

@pytest.mark.parametrize("longitud", [3, 90])
def test_limites_cliente(longitud):
    datos = VentaCreada(cliente=" " + "x" * longitud + " ", detalles=[{"id_producto": "p", "cantidad_producto": 1}])
    assert len(datos.cliente) == longitud

def test_venta_sin_detalles_rechazada():
    with pytest.raises(ValidationError):
        VentaCreada(cliente="Ana", detalles=[])

def test_calcular_total_y_agregar_detalle():
    venta = Venta("Ana", date(2026, 1, 1), "BOL-20260101-ABCD1234")
    servicio = VentaServicio()
    for cantidad, precio in [(2, 1000), (1, 500)]:
        detalle = DetalleVenta("p", venta.id_venta, cantidad, cantidad * precio, precio, 0, 0)
        servicio.agregar_detalle(venta, detalle)
    assert venta.total == 2500
    assert len(venta.detalles) == 2

@pytest.mark.parametrize("cantidad", [0, -1])
def test_agregar_detalle_invalido_no_modifica_venta(cantidad):
    venta = Venta("Ana", date.today(), "BOL-20260101-ABCD1234")
    detalle = DetalleVenta("p", venta.id_venta, cantidad, 0, 100, 0, 0)
    with pytest.raises(BusinessRuleError):
        VentaServicio().agregar_detalle(venta, detalle)
    assert venta.detalles == []
    assert venta.total == 0

def test_colisiones_boleta_agotan_intentos():
    with patch("app.services.venta_servicio.venta_repositorio.existe_numero_boleta", return_value=True) as existe:
        with pytest.raises(InternalError):
            VentaServicio()._generar_numero_boleta(Mock(), date(2026, 1, 1))
    assert existe.call_count == 5

def test_orden_invalido_no_consulta_repositorio():
    with patch("app.services.venta_servicio.venta_repositorio.listar_todas") as listar:
        with pytest.raises(BusinessRuleError):
            VentaServicio().listar_venta(Mock(), ordenar_por="desconocido")
    listar.assert_not_called()
