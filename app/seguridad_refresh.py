from dataclasses import dataclass
import secrets
from datetime import datetime, timezone
from typing import Callable

from .configuracion_autenticacion import ConfiguracionAuth
from .domain.refresh_token import RefreshToken, hash_refresh_token
from .repositories.refresh_token_repositorio import RefreshTokenRepositorio


@dataclass(frozen=True)
class RefreshEmitido:
    token: str
    registro: RefreshToken


class ServicioRefresh:
    """Emite, rota y revoca refresh tokens; solo persiste su hash SHA-256."""

    def __init__(
        self,
        configuracion: ConfiguracionAuth,
        repositorio: RefreshTokenRepositorio | None = None,
        ahora: Callable[[], datetime] | None = None,
    ) -> None:
        self._configuracion = configuracion
        self._repositorio = repositorio or RefreshTokenRepositorio()
        self._ahora = ahora or (lambda: datetime.now(timezone.utc))

    def emitir(self, id_usuario: str, id_familia: str | None = None) -> RefreshEmitido:
        token = secrets.token_urlsafe(32)
        registro = RefreshToken(
            id_usuario=id_usuario,
            token_hash=hash_refresh_token(token),
            fecha_expiracion=self._ahora() + self._configuracion.refresh_ttl,
        )
        if id_familia is not None:
            registro.id_familia = id_familia
        return RefreshEmitido(token=token, registro=registro)
