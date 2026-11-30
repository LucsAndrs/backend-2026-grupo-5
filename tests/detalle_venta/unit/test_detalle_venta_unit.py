from unittest.mock import Mock, patch
import pytest
from pydantic import ValidationError
from app.domain.detalleventa import DetalleVenta
from app.schemas.detalle_venta_esquema import DetalleVentaCrear, DetalleVentaConsulta
from app.services.detalle_venta_servicio import DetalleVentaServicio
from app.excepciones import ResourceNotFoundError

def test_dto_consulta_conserva_id_venta():
    detalle = DetalleVenta("p", "v", 2, 2000, 1000, 0, 0)
    datos = DetalleVentaConsulta.model_validate(detalle)
    assert datos.id_venta == "v" and datos.subtotal == 2000

def test_cantidad_no_entera_rechazada():
    with pytest.raises(ValidationError):
        DetalleVentaCrear(id_producto="p", cantidad_producto="dos")

def test_servicio_envia_ambos_identificadores():
    bd = Mock()
    with patch("app.services.detalle_venta_servicio.detalle_venta_repositorio.obtener_por_id", side_effect=ResourceNotFoundError("No existe")) as repo:
        with pytest.raises(ResourceNotFoundError):
            DetalleVentaServicio().obtener_detalle_especifico(bd, "venta", "detalle")
    repo.assert_called_once_with(bd, "venta", "detalle")
