"""Fixtures compartidos. Nunca usa las credenciales ni la BD de desarrollo."""
import os

# Los módulos existentes importan app durante la recolección de pytest.
# Configurar el proceso de pruebas ANTES de importar app.
os.environ.update(DATABASE_URL="sqlite://", JWT_SECRET="solo-pruebas-no-produccion-32-caracteres", ACCESS_TOKEN_MINUTOS="15", REFRESH_TOKEN_DIAS="7", COOKIE_SECURE="false", CORS_ORIGINS="http://frontend.test")
os.environ.pop("ADMIN_EMAIL", None)
os.environ.pop("ADMIN_PASSWORD", None)

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.base_datos import Base, obtener_bd
from app.models import categoria_modelos, producto_modelos, venta_modelos, detalle_venta_modelos, pago_modelos, usuario_modelos, refresh_token_modelos
from app.domain.categorias import Categoria
from app.domain.productos import Producto
from app.repositories.categorias_repositorio import categoria_repositorio
from app.repositories.productos_repositorio import producto_repositorio
from app.schemas.venta_esquemas import VentaCreada
from app.services.venta_servicio import VentaServicio
from app.domain.usuario import Usuario
from app.repositories.usuario_repositorio import UsuarioRepositorio
from app.configuracion_autenticacion import ConfiguracionAuth
from app.seguridad_jwt import ServicioJWT

@pytest.fixture
def sesion_prueba():
    motor = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    @event.listens_for(motor, "connect")
    def activar_fk(conexion, _):
        conexion.execute("PRAGMA foreign_keys=ON")
    try:
        Base.metadata.create_all(motor)
        yield sessionmaker(bind=motor, autoflush=False)
    finally:
        motor.dispose()

@pytest.fixture
def bd(sesion_prueba):
    with sesion_prueba() as session:
        yield session

@pytest.fixture
def categoria(bd):
    return categoria_repositorio.crear(bd, Categoria("Bebidas", "Bebidas de prueba", True))

@pytest.fixture
def producto(bd, categoria):
    return producto_repositorio.crear(bd, Producto("Agua", "Agua de prueba", 10, 2, categoria.id_categoria, 1000))

@pytest.fixture
def datos_venta(producto):
    return {"cliente": "Cliente Prueba", "detalles": [{"id_producto": producto.id_producto, "cantidad_producto": 2}]}

@pytest.fixture
def venta(bd, datos_venta):
    return VentaServicio().crear_venta(bd, VentaCreada.model_validate(datos_venta))

@pytest.fixture
def config_prueba():
    return ConfiguracionAuth(jwt_secret=os.environ["JWT_SECRET"], cookie_secure=False, cors_origens=("http://frontend.test",))

@pytest.fixture
def cliente_api(sesion_prueba, config_prueba, monkeypatch):
    from fastapi.testclient import TestClient
    import app.main as principal
    from app.dependencias_autenticacion import obtener_servicio_auth, obtener_configuracion_auth
    from app.services.auth_servicio import ServicioAuth
    servicio = ServicioAuth(config_prueba)
    def override_bd():
        with sesion_prueba() as session:
            yield session
    # El lifespan llama directamente a SesionLocal: aislarlo también.
    monkeypatch.setattr(principal, "SesionLocal", sesion_prueba)
    monkeypatch.setattr(principal, "configuracion_auth", config_prueba)
    app = principal.app
    previos = app.dependency_overrides.copy()
    app.dependency_overrides[obtener_bd] = override_bd
    app.dependency_overrides[obtener_servicio_auth] = lambda: servicio
    app.dependency_overrides[obtener_configuracion_auth] = lambda: config_prueba
    try:
        with TestClient(app) as cliente:
            yield cliente
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previos)

@pytest.fixture
def usuario_activo(bd):
    return UsuarioRepositorio().crear(bd, Usuario("operador@example.com", "hash-ficticio-no-usado", activo=True))

@pytest.fixture
def cabecera_usuario(usuario_activo, config_prueba):
    token = ServicioJWT(config_prueba).crear_access_token(usuario_activo.id_usuario, usuario_activo.token_version)
    return {"Authorization": f"Bearer {token}"}

@pytest.fixture
def administrador(bd):
    return UsuarioRepositorio().crear(bd, Usuario("admin@example.com", "hash-ficticio-no-usado", activo=True, es_admin=True))

@pytest.fixture
def cabecera_admin(administrador, config_prueba):
    token = ServicioJWT(config_prueba).crear_access_token(administrador.id_usuario, administrador.token_version)
    return {"Authorization": f"Bearer {token}"}
