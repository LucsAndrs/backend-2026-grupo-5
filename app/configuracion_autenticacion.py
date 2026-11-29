from dataclasses import dataclass
from datetime import timedelta
import os


class ConfiguracionAuthInvalidaError(ValueError):
    """La configuración de autenticación no es segura o es inconsistente."""


def _entero_positivo(nombre: str, valor: str) -> int:
    try:
        resultado = int(valor)
    except ValueError as exc:
        raise ConfiguracionAuthInvalidaError(f"{nombre} debe ser un entero") from exc
    if resultado <= 0:
        raise ConfiguracionAuthInvalidaError(f"{nombre} debe ser mayor a cero")
    return resultado


def _booleano(nombre: str, valor: str) -> bool:
    normalizado = valor.strip().lower()
    if normalizado in {"1", "true", "yes", "on", "si", "sí"}:
        return True
    if normalizado in {"0", "false", "no", "off"}:
        return False
    raise ConfiguracionAuthInvalidaError(f"{nombre} debe ser verdadero o falso")


@dataclass(frozen=True)
class ConfiguracionAuth:
    jwt_secret: str
    access_token_minutos: int = 15
    refresh_token_dias: int = 7
    cookie_secure: bool = True
    admin_email: str | None = None
    admin_password: str | None = None
    cors_origens: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.jwt_secret or len(self.jwt_secret) < 32:
            raise ConfiguracionAuthInvalidaError(
                "JWT_SECRET debe tener al menos 32 caracteres"
            )
        if self.access_token_minutos <= 0:
            raise ConfiguracionAuthInvalidaError(
                "ACCESS_TOKEN_MINUTOS debe ser mayor a cero"
            )
        if self.refresh_token_dias <= 0:
            raise ConfiguracionAuthInvalidaError(
                "REFRESH_TOKEN_DIAS debe ser mayor a cero"
            )
        if (self.admin_email is None) != (self.admin_password is None):
            raise ConfiguracionAuthInvalidaError(
                "ADMIN_EMAIL y ADMIN_PASSWORD deben configurarse juntos"
            )
        if self.admin_password is not None and len(self.admin_password) < 12:
            raise ConfiguracionAuthInvalidaError(
                "ADMIN_PASSWORD debe tener al menos 12 caracteres"
            )
        normalizadas = tuple(
            dict.fromkeys(origen.rstrip("/") for origen in self.cors_origens)
        )
        if any(origen == "*" for origen in normalizadas):
            raise ConfiguracionAuthInvalidaError(
                "CORS_ORIGINS no admite '*' cuando se usan credenciales"
            )
        object.__setattr__(self, "cors_origens", normalizadas)

    @property
    def access_ttl(self) -> timedelta:
        return timedelta(minutes=self.access_token_minutos)

    @property
    def refresh_ttl(self) -> timedelta:
        return timedelta(days=self.refresh_token_dias)


def cargar_configuracion_auth() -> ConfiguracionAuth:
    """Lee la configuración desde el entorno; JWT_SECRET no tiene valor por defecto."""
    return ConfiguracionAuth(
        jwt_secret=os.getenv("JWT_SECRET", ""),
        access_token_minutos=_entero_positivo(
            "ACCESS_TOKEN_MINUTOS", os.getenv("ACCESS_TOKEN_MINUTOS", "15")
        ),
        refresh_token_dias=_entero_positivo(
            "REFRESH_TOKEN_DIAS", os.getenv("REFRESH_TOKEN_DIAS", "7")
        ),
        cookie_secure=_booleano(
            "COOKIE_SECURE", os.getenv("COOKIE_SECURE", "true")
        ),
        admin_email=os.getenv("ADMIN_EMAIL") or None,
        admin_password=os.getenv("ADMIN_PASSWORD") or None,
        cors_origens=tuple(
            origen.strip()
            for origen in os.getenv("CORS_ORIGINS", "").split(",")
            if origen.strip()
        ),
    )
