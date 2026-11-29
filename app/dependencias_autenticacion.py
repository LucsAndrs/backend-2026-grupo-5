from fastapi import Depends, Header
from sqlalchemy.orm import Session

from .base_datos import obtener_bd
from .configuracion_autenticacion import ConfiguracionAuth, cargar_configuracion_auth
from .domain.usuario import Usuario
from .excepciones import ForbiddenError, UnauthorizedError
from .services.auth_servicio import ServicioAuth


configuracion_auth = cargar_configuracion_auth()
servicio_auth = ServicioAuth(configuracion_auth)


def obtener_configuracion_auth() -> ConfiguracionAuth:
    return configuracion_auth


def obtener_servicio_auth() -> ServicioAuth:
    return servicio_auth


def _extraer_bearer(authorization: str | None) -> str:
    if not authorization:
        raise UnauthorizedError("Se requiere un token Bearer")
    partes = authorization.split()
    if len(partes) != 2 or partes[0].lower() != "bearer" or not partes[1]:
        raise UnauthorizedError("Se requiere un token Bearer")
    return partes[1]


def usuario_actual(
    authorization: str | None = Header(default=None),
    bd: Session = Depends(obtener_bd),
    servicio: ServicioAuth = Depends(obtener_servicio_auth),
) -> Usuario:
    token = _extraer_bearer(authorization)
    usuario, _ = servicio.usuario_actual(bd, token)
    return usuario


def admin_actual(usuario: Usuario = Depends(usuario_actual)) -> Usuario:
    if not usuario.es_admin:
        raise ForbiddenError("Se requieren permisos de administrador")
    return usuario
