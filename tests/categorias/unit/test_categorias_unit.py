from unittest.mock import Mock, patch
import pytest
from pydantic import ValidationError
from app.schemas.categorias_schemas import CategoriaCreate, CategoriaPatch
from app.services.categorias_servicio import CategoriaService
from app.excepciones import BusinessRuleError

@pytest.mark.parametrize("campo,valor", [("nombre_categoria", " "), ("nombre_categoria", "x"*51), ("descripcion", ""), ("descripcion", "x"*256)])
def test_texto_invalido(campo, valor):
    datos = {"nombre_categoria": "Bebidas", "descripcion": "Agua", "activa": True}
    datos[campo] = valor
    with pytest.raises(ValidationError):
        CategoriaCreate(**datos)

def test_normaliza_texto_y_patch():
    datos = CategoriaCreate(nombre_categoria=" Bebidas ", descripcion=" Agua ", activa=True)
    assert datos.nombre_categoria == "Bebidas" and datos.descripcion == "Agua"
    assert CategoriaPatch(activa=False).activa is False

def test_orden_invalido_no_consulta():
    with patch("app.services.categorias_servicio.categoria_repositorio.obtener_todas") as repo:
        with pytest.raises(BusinessRuleError):
            CategoriaService().obtener_categorias(Mock(), ordenar_por="invalido")
    repo.assert_not_called()
