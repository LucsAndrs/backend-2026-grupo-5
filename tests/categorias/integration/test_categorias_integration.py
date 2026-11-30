import pytest
from app.excepciones import ConflictError, ResourceNotFoundError
from app.schemas.categorias_schemas import CategoriaCreate, CategoriaPatch
from app.services.categorias_servicio import CategoriaService

def test_nombre_duplicado_sin_distinguir_mayusculas(bd, categoria):
    servicio = CategoriaService()
    with pytest.raises(ConflictError):
        servicio.crear(bd, CategoriaCreate(nombre_categoria="BEBIDAS", descripcion="Otra", activa=True))
    assert servicio.obtener_categorias(bd).total == 1

def test_actualizar_y_contar_productos(bd, categoria, producto):
    servicio = CategoriaService()
    servicio.actualizar(bd, categoria.id_categoria, CategoriaPatch(activa=False))
    respuesta = servicio.obtener_por_id(bd, categoria.id_categoria)
    assert respuesta.activa is False and respuesta.cantidad_productos == 1
    assert servicio.obtener_categorias(bd, activa=True).total == 0

def test_eliminar_categoria_sin_productos(bd, categoria):
    servicio = CategoriaService()
    servicio.eliminar(bd, categoria.id_categoria)
    with pytest.raises(ResourceNotFoundError):
        servicio.obtener_por_id(bd, categoria.id_categoria)
