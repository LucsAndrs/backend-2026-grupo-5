from unittest.mock import Mock, patch
import pytest
from pydantic import ValidationError
from app.schemas.productos_schemas import ProductoCreate
from app.services.productos_servicio import ProductoService
from app.excepciones import BusinessRuleError, ResourceNotFoundError

DATOS = dict(nombre_producto="Agua", descripcion="Agua mineral", stock=10, stock_minimo=2, id_categoria="cat", precio=1000)

@pytest.mark.parametrize("campo", ["stock", "stock_minimo", "precio"])
def test_valor_negativo(campo):
    with pytest.raises(ValidationError):
        ProductoCreate(**{**DATOS, campo: -1})

@pytest.mark.parametrize("campo", ["stock", "stock_minimo", "precio"])
def test_cero_es_valido(campo):
    assert getattr(ProductoCreate(**{**DATOS, campo: 0}), campo) == 0

def test_categoria_inexistente_no_guarda():
    with patch("app.services.productos_servicio.categoria_repositorio.obtener_por_id", side_effect=ResourceNotFoundError("No existe")), patch("app.services.productos_servicio.producto_repositorio.crear") as crear:
        with pytest.raises(ResourceNotFoundError):
            ProductoService().crear(Mock(), ProductoCreate(**DATOS))
    crear.assert_not_called()

def test_orden_no_valido():
    with pytest.raises(BusinessRuleError):
        ProductoService().obtener_productos(Mock(), ordenar_por="invalido")
