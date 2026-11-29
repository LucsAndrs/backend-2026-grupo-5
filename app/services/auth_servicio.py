from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import secrets
from typing import Callable

from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from ..configuracion_autenticacion import ConfiguracionAuth
from ..domain.refresh_token import RefreshToken, hash_refresh_token
from ..domain.usuario import EmailDuplicadoError, Usuario
from ..excepciones import (
    ConflictError,
    ForbiddenError,
    ResourceNotFoundError,
    UnauthorizedError,
)
from ..repositories.refresh_token_repositorio import RefreshTokenRepositorio
from ..repositories.usuario_repositorio import UsuarioRepositorio
from ..seguridad_jwt import ClaimsAccess, ServicioJWT, TokenInvalidoError
from ..seguridad_passwords import ServicioPasswords
from ..seguridad_refresh import RefreshEmitido, ServicioRefresh

INTENTOS_MAXIMOS = 5
MINUTOS_BLOQUEO = 15

MENSAJE_CREDENCIALES_INVALIDAS = "Email o contraseña incorrectos"
MENSAJE_CUENTA_INACTIVA = "La cuenta está pendiente de activación"
MENSAJE_CUENTA_BLOQUEADA = "La cuenta está bloqueada temporalmente"
MENSAJE_TOKEN_INVALIDO = "Token de acceso inválido o expirado"
MENSAJE_REFRESH_INVALIDO = "Refresh token inválido o expirado"


def _utc(valor: datetime) -> datetime:
    return valor if valor.tzinfo else valor.replace(tzinfo=timezone.utc)


@dataclass(frozen=True)
class ResultadoLogin:
    usuario: Usuario
    access_token: str
    refresh: RefreshEmitido


class ServicioAuth:
    def __init__(
        self,
        configuracion: ConfiguracionAuth,
        repositorio_usuarios: UsuarioRepositorio | None = None,
        repositorio_refresh: RefreshTokenRepositorio | None = None,
        servicio_passwords: ServicioPasswords | None = None,
        servicio_jwt: ServicioJWT | None = None,
        servicio_refresh: ServicioRefresh | None = None,
        ahora: Callable[[], datetime] | None = None,
    ) -> None:
        self._configuracion = configuracion
        self._usuarios = repositorio_usuarios or UsuarioRepositorio()
        self._refresh_repo = repositorio_refresh or RefreshTokenRepositorio()
        self._passwords = servicio_passwords or ServicioPasswords()
        self._jwt = servicio_jwt or ServicioJWT(configuracion)
        self._ahora = ahora or (lambda: datetime.now(timezone.utc))
        self._servicio_refresh = servicio_refresh or ServicioRefresh(
            configuracion, self._refresh_repo, self._ahora
        )
        self._hash_dummy = PasswordHash.recommended().hash(secrets.token_urlsafe(32))

    @property
    def acceso_ttl_segundos(self) -> int:
        return int(self._configuracion.access_ttl.total_seconds())

    def registrar(self, bd: Session, email: str, password: str) -> Usuario:
        usuario = Usuario(
            email=email,
            password_hash=self._passwords.hash(password),
            activo=False,
            es_admin=False,
        )
        try:
            return self._usuarios.crear(bd, usuario)
        except EmailDuplicadoError as exc:
            raise ConflictError("El email ya está registrado") from exc

    def login(
        self, bd: Session, email: str, password: str
    ) -> ResultadoLogin:
        ahora = _utc(self._ahora())
        usuario = self._usuarios.obtener_por_email(bd, email)
        password_hash = usuario.password_hash if usuario else self._hash_dummy
        coincidence = self._passwords.verificar(password, password_hash)

        if usuario is None or not coincidence:
            if usuario is not None:
                self._registrar_fallo(bd, usuario, ahora)
            raise UnauthorizedError(MENSAJE_CREDENCIALES_INVALIDAS)

        if not usuario.activo:
            raise ForbiddenError(MENSAJE_CUENTA_INACTIVA)

        if usuario.bloqueado_hasta and _utc(usuario.bloqueado_hasta) > ahora:
            raise ForbiddenError(MENSAJE_CUENTA_BLOQUEADA)

        intentos = self._usuarios.restablecer_intentos(bd, usuario.id_usuario)
        access_token = self._jwt.crear_access_token(
            intentos.id_usuario, intentos.token_version, ahora
        )
        refresh = self._servicio_refresh.emitir(intentos.id_usuario)
        self._refresh_repo.crear(bd, refresh.registro)
        return ResultadoLogin(
            usuario=intentos,
            access_token=access_token,
            refresh=refresh,
        )

    def _registrar_fallo(
        self, bd: Session, usuario: Usuario, ahora: datetime
    ) -> None:
        if usuario.bloqueado_hasta and _utc(usuario.bloqueado_hasta) > ahora:
            return
        if usuario.bloqueado_hasta and _utc(usuario.bloqueado_hasta) <= ahora:
            actualizado = self._usuarios.restablecer_intentos(bd, usuario.id_usuario)
            intentos = actualizado.intentos_fallidos
        else:
            intentos = usuario.intentos_fallidos
        intentos += 1
        bloqueado_hasta = (
            ahora + timedelta(minutes=MINUTOS_BLOQUEO)
            if intentos >= INTENTOS_MAXIMOS
            else None
        )
        self._usuarios.registrar_intento_fallido(
            bd, usuario.id_usuario, intentos, bloqueado_hasta
        )

    def usuario_actual(
        self, bd: Session, token: str
    ) -> tuple[Usuario, ClaimsAccess]:
        try:
            claims = self._jwt.decodificar_access_token(token)
        except TokenInvalidoError as exc:
            raise UnauthorizedError(MENSAJE_TOKEN_INVALIDO) from exc
        usuario = self._usuarios.obtener_por_id(bd, claims.id_usuario)
        if usuario is None:
            raise UnauthorizedError(MENSAJE_TOKEN_INVALIDO)
        if not usuario.activo:
            raise ForbiddenError(MENSAJE_CUENTA_INACTIVA)
        if usuario.token_version != claims.token_version:
            raise UnauthorizedError(MENSAJE_TOKEN_INVALIDO)
        return usuario, claims

    def refresh(
        self, bd: Session, token: str
    ) -> tuple[Usuario, str, RefreshEmitido]:
        token_hash = hash_refresh_token(token)
        registro = self._refresh_repo.obtener_por_hash(bd, token_hash)
        ahora = _utc(self._ahora())
        if (
            registro is None
            or registro.fecha_revocacion is not None
            or _utc(registro.fecha_expiracion) <= ahora
        ):
            if registro is not None and registro.fecha_revocacion is not None:
                self._refresh_repo.revocar_familia_si_revocado(
                    bd, registro.id_familia, token_hash, ahora
                )
            raise UnauthorizedError(MENSAJE_REFRESH_INVALIDO)

        usuario = self._usuarios.obtener_por_id(bd, registro.id_usuario)
        if usuario is None or not usuario.activo:
            raise UnauthorizedError(MENSAJE_REFRESH_INVALIDO)

        nuevo = self._servicio_refresh.emitir(usuario.id_usuario)
        rotado = self._refresh_repo.rotar(
            bd, token_hash, nuevo.registro, ahora
        )
        if rotado is None:
            self._refresh_repo.revocar_familia(
                bd, registro.id_familia, ahora
            )
            raise UnauthorizedError(MENSAJE_REFRESH_INVALIDO)

        access_token = self._jwt.crear_access_token(
            usuario.id_usuario, usuario.token_version, ahora
        )
        return usuario, access_token, nuevo

    def logout(self, bd: Session, token: str) -> None:
        token_hash = hash_refresh_token(token)
        registro = self._refresh_repo.obtener_por_hash(bd, token_hash)
        if registro is not None and registro.fecha_revocacion is None:
            self._refresh_repo.revocar_familia(
                bd, registro.id_familia, self._ahora()
            )

    def logout_todos(self, bd: Session, id_usuario: str) -> None:
        try:
            self._refresh_repo.revocar_usuario(
                bd, id_usuario, self._ahora(), commit=False
            )
            self._usuarios.incrementar_token_version(
                bd, id_usuario, commit=False
            )
            bd.commit()
        except Exception:
            bd.rollback()
            raise

    def listar_usuarios(self, bd: Session) -> list[Usuario]:
        return self._usuarios.listar(bd)

    def activar_usuario(self, bd: Session, id_usuario: str) -> Usuario:
        try:
            return self._usuarios.activar(bd, id_usuario)
        except ResourceNotFoundError:
            raise

    def desactivar_usuario(
        self, bd: Session, id_usuario: str, id_admin_actual: str
    ) -> Usuario:
        if id_usuario == id_admin_actual:
            raise ForbiddenError("Un administrador no puede desactivarse a sí mismo")
        try:
            actualizado = self._usuarios.desactivar(bd, id_usuario, commit=False)
            self._refresh_repo.revocar_usuario(
                bd, id_usuario, self._ahora(), commit=False
            )
            self._usuarios.incrementar_token_version(
                bd, id_usuario, commit=False
            )
            bd.commit()
        except Exception:
            bd.rollback()
            raise
        return self._usuarios.obtener_por_id(bd, id_usuario) or actualizado

    def verificar_admin(self, usuario: Usuario) -> None:
        if not usuario.es_admin:
            raise ForbiddenError("Se requieren permisos de administrador")
