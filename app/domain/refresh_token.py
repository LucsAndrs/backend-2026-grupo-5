from dataclasses import dataclass, field
from datetime import datetime
import hashlib
import uuid


class TokenHashDuplicadoError(ValueError):
    """El hash del refresh token ya está registrado."""


def hash_refresh_token(token: str) -> str:
    """Genera el hash SHA-256 que se persiste en lugar del token en claro."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


@dataclass
class RefreshToken:
    id_usuario: str
    token_hash: str
    fecha_expiracion: datetime
    id_familia: str = field(default_factory=lambda: str(uuid.uuid4()))
    fecha_revocacion: datetime | None = None
    id_refresh_token: str = field(default_factory=lambda: str(uuid.uuid4()))
