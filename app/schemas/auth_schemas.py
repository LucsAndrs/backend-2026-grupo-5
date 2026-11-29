from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr


class ConfiguracionEstricta(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegistroRequest(ConfiguracionEstricta):
    email: EmailStr
    password: SecretStr = Field(min_length=12, max_length=128)


class LoginRequest(ConfiguracionEstricta):
    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=128)


class UsuarioResponse(BaseModel):
    id_usuario: str
    email: EmailStr
    activo: bool
    es_admin: bool


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int


class MensajeResponse(BaseModel):
    mensaje: str


class UsuarioActivoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id_usuario: str
    email: EmailStr
    activo: bool
    fecha_bloqueo: datetime | None = Field(
        default=None,
        validation_alias="bloqueado_hasta",
        serialization_alias="fecha_bloqueo",
    )
