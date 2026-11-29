from dataclasses import dataclass, field
from datetime import datetime
import uuid


class EmailDuplicadoError(ValueError):
    """El email ya está registrado en el sistema."""


def normalizar_email(email: str) -> str:
    """Devuelve el email en minúsculas y sin espacios circundantes."""
    return email.strip().lower()


@dataclass
class Usuario:
    email: str
    password_hash: str
    activo: bool = False
    es_admin: bool = False
    token_version: int = 0
    intentos_fallidos: int = 0
    bloqueado_hasta: datetime | None = None
    id_usuario: str = field(default_factory=lambda: str(uuid.uuid4()))

    def __post_init__(self) -> None:
        self.email = normalizar_email(self.email)
