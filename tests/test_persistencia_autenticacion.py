"""Pruebas de persistencia de usuarios y refresh tokens sobre SQLite aislado."""

import os
from datetime import datetime, timedelta, timezone
import uuid

os.environ.setdefault("DATABASE_URL", "sqlite://")

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.base_datos import Base
from app.domain.refresh_token import (
    RefreshToken,
    TokenHashDuplicadoError,
    hash_refresh_token,
)
from app.domain.usuario import EmailDuplicadoError, Usuario
from app.models.refresh_token_modelos import RefreshTokenBD
from app.models.usuario_modelos import UsuarioBD
from app.repositories.refresh_token_repositorio import RefreshTokenRepositorio
from app.repositories.usuario_repositorio import UsuarioRepositorio


usuarios = UsuarioRepositorio()
refresh_tokens = RefreshTokenRepositorio()

AHORA = datetime(2026, 11, 28, 12, 30, 45, tzinfo=timezone.utc)
EXPIRACION = AHORA + timedelta(days=7)


@pytest.fixture()
def bd():
    motor = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(motor, "connect")
    def activar_claves_foraneas(conexion, _registro):
        cursor = conexion.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=motor)
    SesionPrueba = sessionmaker(autocommit=False, autoflush=False, bind=motor)
    sesion = SesionPrueba()
    try:
        yield sesion
    finally:
        sesion.rollback()
        sesion.close()
        Base.metadata.drop_all(bind=motor)
        motor.dispose()


def crear_usuario(bd, email="cliente@ejemplo.com", **campo):
    datos = {"email": email, "password_hash": "hash-secreto"}
    datos.update(campo)
    return usuarios.crear(bd, Usuario(**datos))


def nuevo_token(usuario, id_familia=None, token_hash=None, fecha_expiracion=None):
    datos = {
        "id_usuario": usuario.id_usuario,
        "token_hash": token_hash or hash_refresh_token(uuid.uuid4().hex),
        "fecha_expiracion": fecha_expiracion or EXPIRACION,
    }
    if id_familia is not None:
        datos["id_familia"] = id_familia
    return RefreshToken(**datos)


def crear_token(bd, usuario, **campo):
    return refresh_tokens.crear(bd, nuevo_token(usuario, **campo))


class TestUsuario:
    def test_crear_leer_listar_y_actualizar(self, bd):
        usuario = crear_usuario(bd, "uno@ejemplo.com")

        assert usuarios.obtener_por_id(bd, usuario.id_usuario) == usuario
        assert usuarios.listar(bd) == [usuario]
        assert usuarios.listar(bd, activo=False) == [usuario]
        assert usuarios.listar(bd, activo=True) == []

        usuario.activo = True
        usuario.es_admin = True
        usuario.token_version = 1
        usuario.intentos_fallidos = 2
        usuario.password_hash = "hash-actualizado"
        usuario.bloqueado_hasta = AHORA
        actualizado = usuarios.actualizar(bd, usuario.id_usuario, usuario)

        assert actualizado == usuario
        recuperado = usuarios.obtener_por_id(bd, usuario.id_usuario)
        assert recuperado.activo is True
        assert recuperado.es_admin is True
        assert recuperado.token_version == 1
        assert recuperado.intentos_fallidos == 2
        assert recuperado.password_hash == "hash-actualizado"
        assert recuperado.bloqueado_hasta == AHORA
        assert usuarios.listar(bd, activo=True) == [recuperado]
        assert usuarios.listar(bd, activo=False) == []

    def test_email_se_normaliza_y_se_busca_sin_mayusculas(self, bd):
        usuario = crear_usuario(bd, "  Usuario@Ejemplo.COM ")

        assert usuario.email == "usuario@ejemplo.com"
        assert bd.query(UsuarioBD).one().email == "usuario@ejemplo.com"
        assert usuarios.obtener_por_email(bd, "USUARIO@ejemplo.com") == usuario
        assert usuarios.obtener_por_email(bd, " usuario@EJEMPLO.com ") == usuario
        assert usuarios.obtener_por_email(bd, "otro@ejemplo.com") is None

    def test_email_duplicado_hace_rollback_y_deja_sesion_utilizable(self, bd):
        crear_usuario(bd, "uno@ejemplo.com")

        with pytest.raises(EmailDuplicadoError):
            crear_usuario(bd, "UNO@ejemplo.com")

        assert bd.query(UsuarioBD).count() == 1
        otro = crear_usuario(bd, "dos@ejemplo.com")
        assert bd.query(UsuarioBD).count() == 2
        assert usuarios.obtener_por_id(bd, otro.id_usuario) == otro

    def test_valores_por_defecto_de_usuario_nuevo(self, bd):
        usuario = Usuario(email="nuevo@ejemplo.com", password_hash="hash")

        assert usuario.activo is False
        assert usuario.es_admin is False
        assert usuario.token_version == 0
        assert usuario.intentos_fallidos == 0
        assert usuario.bloqueado_hasta is None

        guardado = usuarios.crear(bd, usuario)
        assert guardado.activo is False
        assert guardado.es_admin is False
        assert guardado.token_version == 0
        assert guardado.intentos_fallidos == 0
        assert guardado.bloqueado_hasta is None

        bd.execute(
            text(
                "INSERT INTO usuarios (id_usuario, email, password_hash) "
                "VALUES (:id, :email, :hash)"
            ),
            {"id": str(uuid.uuid4()), "email": "sin-valores@ejemplo.com", "hash": "hash"},
        )
        bd.commit()
        fila = bd.query(UsuarioBD).filter_by(email="sin-valores@ejemplo.com").one()
        assert fila.activo is False
        assert fila.es_admin is False
        assert fila.token_version == 0
        assert fila.intentos_fallidos == 0
        assert fila.bloqueado_hasta is None


class TestRefreshToken:
    def test_crear_y_buscar_por_hash_sin_guardar_token_en_claro(self, bd):
        usuario = crear_usuario(bd)
        token_claro = "refresh-token-en-claro"
        token = crear_token(bd, usuario, token_hash=hash_refresh_token(token_claro))

        assert token.token_hash == hash_refresh_token(token_claro)
        assert token.token_hash != token_claro
        assert len(token.token_hash) == 64
        assert refresh_tokens.obtener_por_hash(bd, token.token_hash) == token

        fila = bd.query(RefreshTokenBD).one()
        assert token_claro not in (
            fila.id_refresh_token,
            fila.id_usuario,
            fila.token_hash,
            fila.id_familia,
        )

    def test_hash_unico_y_foreign_key(self, bd):
        usuario = crear_usuario(bd)
        primero = crear_token(bd, usuario)

        with pytest.raises(TokenHashDuplicadoError):
            crear_token(bd, usuario, token_hash=primero.token_hash)

        assert bd.query(RefreshTokenBD).count() == 1
        assert refresh_tokens.obtener_por_hash(bd, primero.token_hash) == primero

        id_inexistente = str(uuid.uuid4())
        with pytest.raises(IntegrityError):
            refresh_tokens.crear(
                bd,
                RefreshToken(
                    id_usuario=id_inexistente,
                    token_hash=hash_refresh_token(uuid.uuid4().hex),
                    fecha_expiracion=EXPIRACION,
                ),
            )

        assert bd.query(RefreshTokenBD).count() == 1
        assert refresh_tokens.obtener_por_hash(bd, primero.token_hash) == primero

        bd.execute(
            text("DELETE FROM usuarios WHERE id_usuario = :id"),
            {"id": usuario.id_usuario},
        )
        bd.commit()
        assert bd.query(RefreshTokenBD).count() == 0

    def test_revocar_familia_y_revocar_usuario(self, bd):
        usuario_uno = crear_usuario(bd, "uno@ejemplo.com")
        usuario_dos = crear_usuario(bd, "dos@ejemplo.com")
        familia_a = str(uuid.uuid4())
        familia_b = str(uuid.uuid4())

        token_uno = crear_token(bd, usuario_uno, id_familia=familia_a)
        token_dos = crear_token(bd, usuario_uno, id_familia=familia_a)
        token_tres = crear_token(bd, usuario_uno, id_familia=familia_b)
        token_cuatro = crear_token(bd, usuario_dos, id_familia=familia_a)

        assert refresh_tokens.revocar_familia(bd, familia_a, AHORA) == 3
        for token in (token_uno, token_dos, token_cuatro):
            revocado = refresh_tokens.obtener_por_hash(bd, token.token_hash)
            assert revocado.fecha_revocacion == AHORA
        assert (
            refresh_tokens.obtener_por_hash(bd, token_tres.token_hash).fecha_revocacion
            is None
        )

        assert (
            refresh_tokens.revocar_usuario(
                bd, usuario_uno.id_usuario, AHORA + timedelta(minutes=1)
            )
            == 1
        )
        revocado = refresh_tokens.obtener_por_hash(bd, token_tres.token_hash)
        assert revocado.fecha_revocacion == AHORA + timedelta(minutes=1)

    def test_rotacion_transaccional(self, bd):
        usuario = crear_usuario(bd)
        familia = str(uuid.uuid4())
        anterior = crear_token(bd, usuario, id_familia=familia)

        nuevo_hash = hash_refresh_token("nuevo-token")
        nuevo = RefreshToken(
            id_usuario="id-que-debe-ser-reemplazado",
            token_hash=nuevo_hash,
            id_familia="familia-que-debe-ser-reemplazada",
            fecha_expiracion=EXPIRACION,
        )
        rotado = refresh_tokens.rotar(bd, anterior.token_hash, nuevo)

        assert rotado.id_usuario == usuario.id_usuario
        assert rotado.id_familia == familia
        assert refresh_tokens.obtener_por_hash(bd, nuevo_hash) == rotado
        anterior_guardado = refresh_tokens.obtener_por_hash(bd, anterior.token_hash)
        assert anterior_guardado.fecha_revocacion is not None
        assert bd.query(RefreshTokenBD).count() == 2

    def test_rotacion_fallida_no_deja_cambios_parciales(self, bd):
        usuario = crear_usuario(bd)
        anterior = crear_token(bd, usuario)
        otro = crear_token(bd, usuario)

        conflicto = RefreshToken(
            id_usuario=usuario.id_usuario,
            token_hash=otro.token_hash,
            fecha_expiracion=EXPIRACION,
        )
        with pytest.raises(TokenHashDuplicadoError):
            refresh_tokens.rotar(bd, anterior.token_hash, conflicto)

        assert (
            refresh_tokens.obtener_por_hash(bd, anterior.token_hash).fecha_revocacion
            is None
        )
        assert (
            refresh_tokens.obtener_por_hash(bd, otro.token_hash).fecha_revocacion
            is None
        )
        assert bd.query(RefreshTokenBD).count() == 2

        hash_valido = hash_refresh_token("token-valido-tras-error")
        rotado = refresh_tokens.rotar(
            bd,
            anterior.token_hash,
            RefreshToken(
                id_usuario=usuario.id_usuario,
                token_hash=hash_valido,
                fecha_expiracion=EXPIRACION,
            ),
        )
        assert refresh_tokens.obtener_por_hash(bd, hash_valido) == rotado
        assert (
            refresh_tokens.obtener_por_hash(bd, anterior.token_hash).fecha_revocacion
            is not None
        )

    def test_fechas_utc_se_persisten_en_sqlite(self, bd):
        usuario = crear_usuario(bd, bloqueado_hasta=AHORA)
        token = crear_token(bd, usuario)

        usuario_guardado = usuarios.obtener_por_id(bd, usuario.id_usuario)
        assert usuario_guardado.bloqueado_hasta == AHORA
        assert usuario_guardado.bloqueado_hasta.tzinfo == timezone.utc

        token_guardado = refresh_tokens.obtener_por_hash(bd, token.token_hash)
        assert token_guardado.fecha_expiracion == EXPIRACION
        assert token_guardado.fecha_expiracion.tzinfo == timezone.utc
        assert token_guardado.fecha_revocacion is None

        refresh_tokens.revocar_usuario(bd, usuario.id_usuario, AHORA)
        revocado = refresh_tokens.obtener_por_hash(bd, token.token_hash)
        assert revocado.fecha_revocacion == AHORA
        assert revocado.fecha_revocacion.tzinfo == timezone.utc

        fecha_sqlite = bd.execute(
            text("SELECT fecha_expiracion FROM refresh_tokens WHERE id_refresh_token = :id"),
            {"id": token.id_refresh_token},
        ).scalar()
        assert fecha_sqlite.startswith(EXPIRACION.strftime("%Y-%m-%d %H:%M:%S"))
