"""Concurrencia real de refresh tokens contra PostgreSQL temporal.

Esta prueba NO es secuencial: lanza varias solicitudes HTTP en hilos distintos,
cada una con su propia sesión de SQLAlchemy, y las sincroniza con una barrera
para que competitive por la misma fila al mismo tiempo.

Requiere ``TEST_POSTGRES_URL`` apuntando a una base PostgreSQL desechable.
No se ejecuta por defecto: SQLite no reproduce el bloqueo de filas de
PostgreSQL y no sirve como demostración de este comportamiento.
"""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import secrets
import threading
import uuid

os.environ.setdefault("JWT_SECRET", "secreto-de-prueba-con-al-menos-32-caracteres")
os.environ.setdefault("COOKIE_SECURE", "false")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app import models  # noqa: E402,F401
from app.base_datos import Base, obtener_bd  # noqa: E402
from app.configuracion_autenticacion import ConfiguracionAuth  # noqa: E402
from app.dependencias_autenticacion import obtener_servicio_auth  # noqa: E402
from app.domain.refresh_token import RefreshToken, hash_refresh_token  # noqa: E402
from app.domain.usuario import Usuario  # noqa: E402
from app.main import app  # noqa: E402
from app.models.refresh_token_modelos import RefreshTokenBD  # noqa: E402
from app.repositories.refresh_token_repositorio import (  # noqa: E402
    RefreshTokenRepositorio,
)
from app.repositories.usuario_repositorio import UsuarioRepositorio  # noqa: E402
from app.services.auth_servicio import ServicioAuth  # noqa: E402

URL_PG = os.getenv("TEST_POSTGRES_URL")
ESQUEMA_BASE = "test_concurrencia_refresh"
NUM_SOLICITUDES = 4

pytestmark = pytest.mark.skipif(
    not URL_PG,
    reason=(
        "Se requiere TEST_POSTGRES_URL con una BD PostgreSQL desechable; "
        "SQLite no demuestra el bloqueo de filas de PostgreSQL"
    ),
)


@pytest.fixture()
def bd_postgres():
    esquema = f"{ESQUEMA_BASE}_{uuid.uuid4().hex}"
    motor = create_engine(URL_PG)
    with motor.begin() as conexion:
        conexion.execute(text(f'DROP SCHEMA IF EXISTS "{esquema}" CASCADE'))
        conexion.execute(text(f'CREATE SCHEMA "{esquema}"'))

    motor_mapeado = motor.execution_options(schema_translate_map={None: esquema})
    Base.metadata.create_all(bind=motor_mapeado)
    Sesion = sessionmaker(autocommit=False, autoflush=False, bind=motor_mapeado)
    try:
        yield motor_mapeado, Sesion
    finally:
        with motor.begin() as conexion:
            conexion.execute(text(f'DROP SCHEMA IF EXISTS "{esquema}" CASCADE'))
        motor.dispose()


def test_refresh_concurrente_solo_uno_gana_en_postgres(bd_postgres, monkeypatch):
    _, Sesion = bd_postgres
    configuracion = ConfiguracionAuth(
        jwt_secret=os.environ["JWT_SECRET"],
        cookie_secure=False,
    )
    servicio = ServicioAuth(
        configuracion,
        UsuarioRepositorio(),
        RefreshTokenRepositorio(),
        ahora=lambda: datetime.now(timezone.utc),
    )

    with Sesion() as bd:
        usuario = UsuarioRepositorio().crear(
            bd,
            Usuario(
                email="concurrencia@ejemplo.cl",
                password_hash="hash-de-prueba",
                activo=True,
            ),
        )
        token_plano = "refresh-" + secrets.token_urlsafe(32)
        registro = RefreshTokenRepositorio().crear(
            bd,
            RefreshToken(
                id_usuario=usuario.id_usuario,
                token_hash=hash_refresh_token(token_plano),
                fecha_expiracion=datetime.now(timezone.utc) + timedelta(days=7),
            ),
        )
        id_usuario = usuario.id_usuario
        id_familia = registro.id_familia

    def override_bd():
        bd = Sesion()
        try:
            yield bd
        finally:
            bd.close()

    app.dependency_overrides[obtener_bd] = override_bd
    app.dependency_overrides[obtener_servicio_auth] = lambda: servicio

    # Instrumentación SOLO de prueba: todas las solicitudes leen el token como
    # válido y llegan a `rotar` antes de que cualquiera ejecute el reclamo
    # atómico. Sin esto, el resultado depende de que una llegue antes que otra.
    barrera_lectura = threading.Barrier(NUM_SOLICITUDES)
    barrera_rotacion = threading.Barrier(NUM_SOLICITUDES)
    obtener_original = RefreshTokenRepositorio.obtener_por_hash
    rotar_original = RefreshTokenRepositorio.rotar

    def obtener_sincronizado(self, bd, token_hash):
        resultado = obtener_original(self, bd, token_hash)
        barrera_lectura.wait(timeout=30)
        return resultado

    def rotar_sincronizado(self, bd, token_hash_anterior, token_nuevo, ahora=None):
        barrera_rotacion.wait(timeout=30)
        return rotar_original(self, bd, token_hash_anterior, token_nuevo, ahora)

    monkeypatch.setattr(
        RefreshTokenRepositorio, "obtener_por_hash", obtener_sincronizado
    )
    monkeypatch.setattr(RefreshTokenRepositorio, "rotar", rotar_sincronizado)

    def intentar(_):
        cliente = TestClient(app)
        try:
            respuesta = cliente.post(
                "/auth/refresh",
                headers={"Cookie": f"refresh_token={token_plano}"},
            )
            return respuesta.status_code, respuesta.cookies.get("refresh_token")
        finally:
            cliente.close()

    try:
        with ThreadPoolExecutor(max_workers=NUM_SOLICITUDES) as grupo:
            resultados = list(grupo.map(intentar, range(NUM_SOLICITUDES)))
    finally:
        app.dependency_overrides.clear()

    ganadores = [r for r in resultados if r[0] == 200]
    perdedores = [r for r in resultados if r[0] != 200]
    assert len(ganadores) == 1, resultados
    assert all(r[0] == 401 for r in perdedores), resultados

    token_ganador = ganadores[0][1]
    assert token_ganador and token_ganador != token_plano

    with Sesion() as bd:
        filas = (
            bd.query(RefreshTokenBD)
            .filter(RefreshTokenBD.id_familia == id_familia)
            .all()
        )
        # Solo se inserta una fila nueva: los perdedores no crean tokens.
        assert len(filas) == 2
        # La reutilización de los perdedores revoca toda la familia.
        assert all(f.fecha_revocacion is not None for f in filas)

        hash_ganador = hash_refresh_token(token_ganador)
        nuevas = [f for f in filas if f.token_hash == hash_ganador]
        assert len(nuevas) == 1
        assert nuevas[0].id_usuario == id_usuario
        assert nuevas[0].id_familia == id_familia
        assert all(len(f.token_hash) == 64 for f in filas)
        assert all(token_plano not in f.token_hash for f in filas)
