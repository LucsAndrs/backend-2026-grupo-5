from datetime import datetime, timezone

from sqlalchemy import select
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


def _confirmar(bd: Session, commit: bool) -> None:
    if commit:
        bd.commit()


class RefreshTokenRepositorio:
    def crear(
        self, bd: Session, token: RefreshToken, *, commit: bool = True
    ) -> RefreshToken:
        token_bd = self._a_bd(token)
        try:
            bd.add(token_bd)
            _confirmar(bd, commit)
            if commit:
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

    def actualizar(
        self, bd: Session, token: RefreshToken, *, commit: bool = True
    ) -> RefreshToken:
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
            _confirmar(bd, commit)
            if commit:
                bd.refresh(token_bd)
        except IntegrityError as exc:
            bd.rollback()
            if _es_token_hash_duplicado(exc):
                raise TokenHashDuplicadoError(MENSAJE_TOKEN_HASH_DUPLICADO) from exc
            raise
        return self._a_entidad(token_bd)

    def rotar(
        self,
        bd: Session,
        token_hash_anterior: str,
        token_nuevo: RefreshToken,
        ahora: datetime | None = None,
        *,
        commit: bool = True,
    ) -> RefreshToken | None:
        """Reclama atómicamente el token anterior e inserta el nuevo.

        La condición ``fecha_revocacion IS NULL`` se evalúa dentro de un único
        ``UPDATE``. En PostgreSQL (READ COMMITTED), si dos transacciones
        concurrentes apuntan a la misma fila, la segunda espera al bloqueo de
        la primera y vuelve a evaluar el ``WHERE`` sobre la versión ya
        revocada: su ``rowcount`` es 0 y pierde la carrera. No hay ventana
        entre un ``SELECT`` y un ``UPDATE`` separados.

        Usuario y familia se leen de la fila recién reclamada, en la misma
        transacción, para que el token nuevo conserve ambos valores. La
        revocación y la inserción se confirman juntas con un solo ``commit``.
        """
        momento = _a_utc(ahora) if ahora is not None else _ahora_utc()
        filas_afectadas = (
            bd.query(RefreshTokenBD)
            .filter(
                RefreshTokenBD.token_hash == token_hash_anterior,
                RefreshTokenBD.fecha_revocacion.is_(None),
            )
            .update(
                {RefreshTokenBD.fecha_revocacion: momento},
                synchronize_session=False,
            )
        )
        if filas_afectadas == 0:
            return None

        anterior = bd.execute(
            select(
                RefreshTokenBD.id_usuario,
                RefreshTokenBD.id_familia,
            ).where(RefreshTokenBD.token_hash == token_hash_anterior)
        ).one()

        token_bd = self._a_bd(
            token_nuevo,
            id_usuario=anterior.id_usuario,
            id_familia=anterior.id_familia,
        )

        try:
            bd.add(token_bd)
            _confirmar(bd, commit)
            if commit:
                bd.refresh(token_bd)
        except IntegrityError as exc:
            bd.rollback()
            if _es_token_hash_duplicado(exc):
                raise TokenHashDuplicadoError(MENSAJE_TOKEN_HASH_DUPLICADO) from exc
            raise
        return self._a_entidad(token_bd)

    def revocar_familia_si_revocado(
        self,
        bd: Session,
        id_familia: str,
        token_hash: str,
        ahora: datetime | None = None,
        *,
        commit: bool = True,
    ) -> bool:
        """Revoca toda la familia solo si el token ya estaba revocado.

        Permite detectar reutilización de forma atómica: la comprobación y la
        revocación ocurren en una sola actualización condicional.
        """
        momento = _a_utc(ahora) if ahora is not None else _ahora_utc()
        cantidad = (
            bd.query(RefreshTokenBD)
            .filter(
                RefreshTokenBD.token_hash == token_hash,
                RefreshTokenBD.fecha_revocacion.is_not(None),
            )
            .update(
                {RefreshTokenBD.fecha_revocacion: momento},
                synchronize_session=False,
            )
        )
        if cantidad == 0:
            return False
        (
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
        _confirmar(bd, commit)
        return True

    def revocar_familia(
        self,
        bd: Session,
        id_familia: str,
        ahora: datetime | None = None,
        *,
        commit: bool = True,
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
        _confirmar(bd, commit)
        return cantidad

    def revocar_usuario(
        self,
        bd: Session,
        id_usuario: str,
        ahora: datetime | None = None,
        *,
        commit: bool = True,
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
        _confirmar(bd, commit)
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
