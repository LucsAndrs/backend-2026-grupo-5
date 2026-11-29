from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt

from .configuracion_autenticacion import ConfiguracionAuth


ALGORITMO_JWT = "HS256"
TIPO_ACCESS = "access"
VERSION_TOKEN = 1


class TokenInvalidoError(ValueError):
    """El token JWT no es válido, expiró o no corresponde a un access token."""


@dataclass(frozen=True)
class ClaimsAccess:
    id_usuario: str
    token_version: int
    jti: str
    expiracion: datetime


class ServicioJWT:
    def __init__(self, configuracion: ConfiguracionAuth) -> None:
        self._configuracion = configuracion

    def crear_access_token(
        self,
        id_usuario: str,
        token_version: int,
        ahora: datetime | None = None,
    ) -> str:
        ahora = ahora or datetime.now(timezone.utc)
        expiracion = ahora + self._configuracion.access_ttl
        payload = {
            "sub": id_usuario,
            "type": TIPO_ACCESS,
            "ver": token_version,
            "iat": int(ahora.timestamp()),
            "exp": int(expiracion.timestamp()),
            "jti": str(uuid4()),
        }
        return jwt.encode(payload, self._configuracion.jwt_secret, algorithm=ALGORITMO_JWT)

    def decodificar_access_token(self, token: str) -> ClaimsAccess:
        try:
            payload = jwt.decode(
                token,
                self._configuracion.jwt_secret,
                algorithms=[ALGORITMO_JWT],
                options={"require": ["sub", "type", "ver", "iat", "exp", "jti"]},
            )
        except jwt.PyJWTError as exc:
            raise TokenInvalidoError("Token de acceso inválido") from exc

        if payload.get("type") != TIPO_ACCESS:
            raise TokenInvalidoError("Token de acceso inválido")
        id_usuario = payload.get("sub")
        ver = payload.get("ver")
        jti = payload.get("jti")
        if not isinstance(id_usuario, str) or not id_usuario:
            raise TokenInvalidoError("Token de acceso inválido")
        if not isinstance(ver, int) or isinstance(ver, bool) or ver < 0:
            raise TokenInvalidoError("Token de acceso inválido")
        if not isinstance(jti, str) or not jti:
            raise TokenInvalidoError("Token de acceso inválido")
        expiracion = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
        return ClaimsAccess(
            id_usuario=id_usuario,
            token_version=ver,
            jti=jti,
            expiracion=expiracion,
        )
