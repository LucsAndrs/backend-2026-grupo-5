from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from ..base_datos import obtener_bd
from ..dependencias_autenticacion import admin_actual, obtener_servicio_auth
from ..domain.usuario import Usuario
from ..schemas.auth_schemas import MensajeResponse, UsuarioActivoResponse
from ..services.auth_servicio import ServicioAuth

router = APIRouter(prefix="/usuarios", tags=["Administración de usuarios"])


@router.get(
    "",
    response_model=list[UsuarioActivoResponse],
    dependencies=[Depends(admin_actual)],
)
def listar_usuarios(
    bd: Session = Depends(obtener_bd),
    servicio: ServicioAuth = Depends(obtener_servicio_auth),
) -> list[Usuario]:
    return servicio.listar_usuarios(bd)


@router.post(
    "/{id_usuario}/activar",
    response_model=MensajeResponse,
    dependencies=[Depends(admin_actual)],
)
def activar_usuario(
    id_usuario: str,
    bd: Session = Depends(obtener_bd),
    servicio: ServicioAuth = Depends(obtener_servicio_auth),
) -> MensajeResponse:
    servicio.activar_usuario(bd, id_usuario)
    return MensajeResponse(mensaje="Usuario activado")


@router.post(
    "/{id_usuario}/desactivar",
    response_model=MensajeResponse,
    dependencies=[Depends(admin_actual)],
)
def desactivar_usuario(
    id_usuario: str,
    bd: Session = Depends(obtener_bd),
    servicio: ServicioAuth = Depends(obtener_servicio_auth),
    admin: Usuario = Depends(admin_actual),
) -> MensajeResponse:
    servicio.desactivar_usuario(bd, id_usuario, admin.id_usuario)
    return MensajeResponse(mensaje="Usuario desactivado")
