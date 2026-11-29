from datetime import datetime, timezone

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.usuario import EmailDuplicadoError, Usuario, normalizar_email
from app.excepciones import ResourceNotFoundError
from app.models.usuario_modelos import UsuarioBD


MENSAJE_EMAIL_DUPLICADO = "El email ya está registrado"


def _es_email_duplicado(exc: IntegrityError) -> bool:
    detalle = str(exc.orig) if exc.orig is not None else str(exc)
    detalle = detalle.lower()
    return (
        "uq_usuarios_email" in detalle
        or "unique constraint failed: usuarios.email" in detalle
    )


def _a_utc(valor: datetime | None) -> datetime | None:
    if valor is None:
        return None
    if valor.tzinfo is None:
        return valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(timezone.utc)


def _confirmar(bd: Session, commit: bool) -> None:
    if commit:
        bd.commit()


class UsuarioRepositorio:
    def crear(self, bd: Session, usuario: Usuario, *, commit: bool = True) -> Usuario:
        usuario_bd = self._a_bd(usuario)
        try:
            bd.add(usuario_bd)
            _confirmar(bd, commit)
            if commit:
                bd.refresh(usuario_bd)
        except IntegrityError as exc:
            bd.rollback()
            if _es_email_duplicado(exc):
                raise EmailDuplicadoError(MENSAJE_EMAIL_DUPLICADO) from exc
            raise
        return self._a_entidad(usuario_bd)

    def obtener_por_id(self, bd: Session, id_usuario: str) -> Usuario | None:
        usuario_bd = (
            bd.query(UsuarioBD).filter(UsuarioBD.id_usuario == id_usuario).first()
        )
        return self._a_entidad(usuario_bd) if usuario_bd else None

    def obtener_por_email(self, bd: Session, email: str) -> Usuario | None:
        email_normalizado = normalizar_email(email)
        usuario_bd = (
            bd.query(UsuarioBD)
            .filter(func.lower(UsuarioBD.email) == email_normalizado)
            .first()
        )
        return self._a_entidad(usuario_bd) if usuario_bd else None

    def listar(self, bd: Session, activo: bool | None = None) -> list[Usuario]:
        consulta = bd.query(UsuarioBD)
        if activo is not None:
            consulta = consulta.filter(UsuarioBD.activo == activo)
        usuarios_bd = consulta.order_by(UsuarioBD.email).all()
        return [self._a_entidad(usuario) for usuario in usuarios_bd]

    def actualizar(
        self, bd: Session, id_usuario: str, usuario: Usuario, *, commit: bool = True
    ) -> Usuario:
        usuario_bd = (
            bd.query(UsuarioBD).filter(UsuarioBD.id_usuario == id_usuario).first()
        )
        if usuario_bd is None:
            raise ResourceNotFoundError("No existe un usuario con el ID solicitado")

        usuario_bd.email = normalizar_email(usuario.email)
        usuario_bd.password_hash = usuario.password_hash
        usuario_bd.activo = usuario.activo
        usuario_bd.es_admin = usuario.es_admin
        usuario_bd.token_version = usuario.token_version
        usuario_bd.intentos_fallidos = usuario.intentos_fallidos
        usuario_bd.bloqueado_hasta = _a_utc(usuario.bloqueado_hasta)

        try:
            _confirmar(bd, commit)
            if commit:
                bd.refresh(usuario_bd)
        except IntegrityError as exc:
            bd.rollback()
            if _es_email_duplicado(exc):
                raise EmailDuplicadoError(MENSAJE_EMAIL_DUPLICADO) from exc
            raise
        return self._a_entidad(usuario_bd)

    def registrar_intento_fallido(
        self,
        bd: Session,
        id_usuario: str,
        intentos_fallidos: int,
        bloqueado_hasta: datetime | None = None,
        *,
        commit: bool = True,
    ) -> Usuario:
        usuario_bd = (
            bd.query(UsuarioBD).filter(UsuarioBD.id_usuario == id_usuario).first()
        )
        if usuario_bd is None:
            raise ResourceNotFoundError("No existe un usuario con el ID solicitado")
        usuario_bd.intentos_fallidos = intentos_fallidos
        usuario_bd.bloqueado_hasta = _a_utc(bloqueado_hasta)
        _confirmar(bd, commit)
        if commit:
            bd.refresh(usuario_bd)
        return self._a_entidad(usuario_bd)

    def restablecer_intentos(
        self, bd: Session, id_usuario: str, *, commit: bool = True
    ) -> Usuario:
        return self.registrar_intento_fallido(bd, id_usuario, 0, None, commit=commit)

    def activar(
        self, bd: Session, id_usuario: str, *, commit: bool = True
    ) -> Usuario:
        usuario_bd = (
            bd.query(UsuarioBD).filter(UsuarioBD.id_usuario == id_usuario).first()
        )
        if usuario_bd is None:
            raise ResourceNotFoundError("No existe un usuario con el ID solicitado")
        usuario_bd.activo = True
        usuario_bd.intentos_fallidos = 0
        usuario_bd.bloqueado_hasta = None
        _confirmar(bd, commit)
        if commit:
            bd.refresh(usuario_bd)
        return self._a_entidad(usuario_bd)

    def desactivar(
        self, bd: Session, id_usuario: str, *, commit: bool = True
    ) -> Usuario:
        usuario_bd = (
            bd.query(UsuarioBD).filter(UsuarioBD.id_usuario == id_usuario).first()
        )
        if usuario_bd is None:
            raise ResourceNotFoundError("No existe un usuario con el ID solicitado")
        usuario_bd.activo = False
        _confirmar(bd, commit)
        if commit:
            bd.refresh(usuario_bd)
        return self._a_entidad(usuario_bd)

    def incrementar_token_version(
        self, bd: Session, id_usuario: str, *, commit: bool = True
    ) -> Usuario:
        usuario_bd = (
            bd.query(UsuarioBD).filter(UsuarioBD.id_usuario == id_usuario).first()
        )
        if usuario_bd is None:
            raise ResourceNotFoundError("No existe un usuario con el ID solicitado")
        usuario_bd.token_version = UsuarioBD.token_version + 1
        _confirmar(bd, commit)
        if commit:
            bd.refresh(usuario_bd)
        return self._a_entidad(usuario_bd)

    @staticmethod
    def _a_bd(usuario: Usuario) -> UsuarioBD:
        return UsuarioBD(
            id_usuario=usuario.id_usuario,
            email=normalizar_email(usuario.email),
            password_hash=usuario.password_hash,
            activo=usuario.activo,
            es_admin=usuario.es_admin,
            token_version=usuario.token_version,
            intentos_fallidos=usuario.intentos_fallidos,
            bloqueado_hasta=_a_utc(usuario.bloqueado_hasta),
        )

    @staticmethod
    def _a_entidad(usuario_bd: UsuarioBD) -> Usuario:
        return Usuario(
            id_usuario=usuario_bd.id_usuario,
            email=usuario_bd.email,
            password_hash=usuario_bd.password_hash,
            activo=usuario_bd.activo,
            es_admin=usuario_bd.es_admin,
            token_version=usuario_bd.token_version,
            intentos_fallidos=usuario_bd.intentos_fallidos,
            bloqueado_hasta=_a_utc(usuario_bd.bloqueado_hasta),
        )


usuario_repositorio = UsuarioRepositorio()
