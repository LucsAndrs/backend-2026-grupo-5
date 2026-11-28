from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.refresh_token import RefreshToken, TokenHashDuplicadoError
from app.excepciones import ResourceNotFoundError
from app.models.refresh_token_modelos import RefreshTokenBD


MENSAJE_TOKEN_HASH_DUPLICADO = "El hash del refresh token ya está registrado"


def _es_token_hash_duplicado(exc: IntegrityError) -> bool:
    detalle = str(exc.orig) if exc.orig is not None else str(exc)
    detalle = detalle.lower()
    return (
        "uq_refresh_tokens_token_hash" in detalle
        or "unique constraint failed: refresh_tokens.token_hash" in detalle
    )


def _a_utc(valor: datetime | None) -> datetime | None:
    if valor is None:
        return None
    if valor.tzinfo is None:
        return valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(timezone.utc)


def _ahora_utc() -> datetime:
    return datetime.now(timezone.utc)


class RefreshTokenRepositorio:
    def crear(self, bd: Session, token: RefreshToken) -> RefreshToken:
        token_bd = self._a_bd(token)
        try:
            bd.add(token_bd)
            bd.commit()
            bd.refresh(token_bd)
        except IntegrityError as exc:
            bd.rollback()
            if _es_token_hash_duplicado(exc):
                raise TokenHashDuplicadoError(MENSAJE_TOKEN_HASH_DUPLICADO) from exc
            raise
        return self._a_entidad(token_bd)

    def obtener_por_hash(self, bd: Session, token_hash: str) -> RefreshToken | None:
        token_bd = (
            bd.query(RefreshTokenBD)
            .filter(RefreshTokenBD.token_hash == token_hash)
            .first()
        )
        return self._a_entidad(token_bd) if token_bd else None

    def actualizar(self, bd: Session, token: RefreshToken) -> RefreshToken:
        token_bd = (
            bd.query(RefreshTokenBD)
            .filter(RefreshTokenBD.id_refresh_token == token.id_refresh_token)
            .first()
        )
        if token_bd is None:
            raise ResourceNotFoundError("No existe el refresh token solicitado")

        token_bd.id_usuario = token.id_usuario
        token_bd.token_hash = token.token_hash
        token_bd.id_familia = token.id_familia
        token_bd.fecha_expiracion = _a_utc(token.fecha_expiracion)
        token_bd.fecha_revocacion = _a_utc(token.fecha_revocacion)

        try:
            bd.commit()
            bd.refresh(token_bd)
        except IntegrityError as exc:
            bd.rollback()
            if _es_token_hash_duplicado(exc):
                raise TokenHashDuplicadoError(MENSAJE_TOKEN_HASH_DUPLICADO) from exc
            raise
        return self._a_entidad(token_bd)

    def rotar(
        self, bd: Session, token_hash_anterior: str, token_nuevo: RefreshToken
    ) -> RefreshToken:
        """Revoca el token anterior e inserta el nuevo en una sola transacción."""
        anterior_bd = (
            bd.query(RefreshTokenBD)
            .filter(RefreshTokenBD.token_hash == token_hash_anterior)
            .first()
        )
        if anterior_bd is None:
            raise ResourceNotFoundError("No existe el refresh token solicitado")

        anterior_bd.fecha_revocacion = _ahora_utc()
        token_bd = self._a_bd(
            token_nuevo,
            id_usuario=anterior_bd.id_usuario,
            id_familia=anterior_bd.id_familia,
        )

        try:
            bd.add(token_bd)
            bd.commit()
            bd.refresh(anterior_bd)
            bd.refresh(token_bd)
        except IntegrityError as exc:
            bd.rollback()
            if _es_token_hash_duplicado(exc):
                raise TokenHashDuplicadoError(MENSAJE_TOKEN_HASH_DUPLICADO) from exc
            raise
        return self._a_entidad(token_bd)

    def revocar_familia(
        self, bd: Session, id_familia: str, ahora: datetime | None = None
    ) -> int:
        momento = _a_utc(ahora) if ahora is not None else _ahora_utc()
        cantidad = (
            bd.query(RefreshTokenBD)
            .filter(
                RefreshTokenBD.id_familia == id_familia,
                RefreshTokenBD.fecha_revocacion.is_(None),
            )
            .update(
                {RefreshTokenBD.fecha_revocacion: momento},
                synchronize_session=False,
            )
        )
        bd.commit()
        return cantidad

    def revocar_usuario(
        self, bd: Session, id_usuario: str, ahora: datetime | None = None
    ) -> int:
        momento = _a_utc(ahora) if ahora is not None else _ahora_utc()
        cantidad = (
            bd.query(RefreshTokenBD)
            .filter(
                RefreshTokenBD.id_usuario == id_usuario,
                RefreshTokenBD.fecha_revocacion.is_(None),
            )
            .update(
                {RefreshTokenBD.fecha_revocacion: momento},
                synchronize_session=False,
            )
        )
        bd.commit()
        return cantidad

    @staticmethod
    def _a_bd(
        token: RefreshToken,
        id_usuario: str | None = None,
        id_familia: str | None = None,
    ) -> RefreshTokenBD:
        return RefreshTokenBD(
            id_refresh_token=token.id_refresh_token,
            id_usuario=id_usuario if id_usuario is not None else token.id_usuario,
            token_hash=token.token_hash,
            id_familia=id_familia if id_familia is not None else token.id_familia,
            fecha_expiracion=_a_utc(token.fecha_expiracion),
            fecha_revocacion=_a_utc(token.fecha_revocacion),
        )

    @staticmethod
    def _a_entidad(token_bd: RefreshTokenBD) -> RefreshToken:
        return RefreshToken(
            id_refresh_token=token_bd.id_refresh_token,
            id_usuario=token_bd.id_usuario,
            token_hash=token_bd.token_hash,
            id_familia=token_bd.id_familia,
            fecha_expiracion=_a_utc(token_bd.fecha_expiracion),
            fecha_revocacion=_a_utc(token_bd.fecha_revocacion),
        )


refresh_token_repositorio = RefreshTokenRepositorio()
