from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .base_datos import obtener_bd
from .configuracion_autenticacion import ConfiguracionAuth, cargar_configuracion_auth
from .domain.usuario import Usuario
from .excepciones import ForbiddenError, UnauthorizedError
from .services.auth_servicio import ServicioAuth


configuracion_auth = cargar_configuracion_auth()
servicio_auth = ServicioAuth(configuracion_auth)
bearer = HTTPBearer(auto_error=False, scheme_name="BearerAuth")


def obtener_configuracion_auth() -> ConfiguracionAuth:
    return configuracion_auth


def obtener_servicio_auth() -> ServicioAuth:
    return servicio_auth


def _extraer_bearer(
    credenciales: HTTPAuthorizationCredentials | None,
) -> str:
    if (
        credenciales is None
        or credenciales.scheme.lower() != "bearer"
        or not credenciales.credentials
    ):
        raise UnauthorizedError("Se requiere un token Bearer")
    return credenciales.credentials


def usuario_actual(
    credenciales: HTTPAuthorizationCredentials | None = Depends(bearer),
    bd: Session = Depends(obtener_bd),
    servicio: ServicioAuth = Depends(obtener_servicio_auth),
) -> Usuario:
    token = _extraer_bearer(credenciales)
    usuario, _ = servicio.usuario_actual(bd, token)
    return usuario


def admin_actual(usuario: Usuario = Depends(usuario_actual)) -> Usuario:
    if not usuario.es_admin:
        raise ForbiddenError("Se requieren permisos de administrador")
    return usuario
