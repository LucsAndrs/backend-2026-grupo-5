import pytest
from app.excepciones import ConflictError, ResourceNotFoundError
from app.schemas.productos_schemas import ProductoCreate, ProductoPatch
from app.services.productos_servicio import ProductoService

def test_actualizar_stock_y_filtrar(bd, producto):
    servicio = ProductoService()
    servicio.actualizar(bd, producto.id_producto, ProductoPatch(stock=3))
    assert servicio.obtener_por_id(bd, producto.id_producto).stock == 3
    assert servicio.obtener_productos(bd, id_categoria=producto.id_categoria).total == 1
    assert servicio.obtener_productos(bd, nombre="no existe").total == 0

def test_nombre_duplicado(bd, producto):
    datos = ProductoCreate(nombre_producto="AGUA", descripcion="Otra", stock=1, stock_minimo=0, id_categoria=producto.id_categoria, precio=100)
    with pytest.raises(ConflictError):
        ProductoService().crear(bd, datos)
    assert ProductoService().obtener_productos(bd).total == 1

def test_producto_inexistente(bd):
    with pytest.raises(ResourceNotFoundError):
        ProductoService().obtener_por_id(bd, "no-existe")
