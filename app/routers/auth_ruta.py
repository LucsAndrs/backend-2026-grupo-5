from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from ..base_datos import obtener_bd
from ..configuracion_autenticacion import ConfiguracionAuth
from ..dependencias_autenticacion import (
    obtener_configuracion_auth,
    obtener_servicio_auth,
    usuario_actual,
)
from ..domain.usuario import Usuario
from ..excepciones import ForbiddenError, UnauthorizedError
from ..schemas.auth_schemas import (
    LoginRequest,
    MensajeResponse,
    RegistroRequest,
    TokenResponse,
    UsuarioResponse,
)
from ..services.auth_servicio import ServicioAuth

router = APIRouter(prefix="/auth", tags=["Autenticación"])

RUTA_COOKIE_REFRESH = "/auth"


def _establecer_cookie_refresh(
    response: Response, token: str, configuracion: ConfiguracionAuth
) -> None:
    response.set_cookie(
        key="refresh_token",
        value=token,
        httponly=True,
        samesite="strict",
        secure=configuracion.cookie_secure,
        path=RUTA_COOKIE_REFRESH,
        max_age=int(configuracion.refresh_ttl.total_seconds()),
    )


def _obtener_refresh_cookie(request: Request) -> str:
    token = request.cookies.get("refresh_token")
    if not token:
        raise UnauthorizedError("No hay refresh token")
    return token


def _validar_origen(request: Request, configuracion: ConfiguracionAuth) -> None:
    origen = request.headers.get("origin")
    if not origen or not configuracion.cors_origens:
        return
    if origen.rstrip("/") not in configuracion.cors_origens:
        raise ForbiddenError("Origen no permitido para esta operación")


@router.post(
    "/registro",
    response_model=UsuarioResponse,
    status_code=status.HTTP_201_CREATED,
)
def registrar(
    datos: RegistroRequest,
    bd: Session = Depends(obtener_bd),
    servicio: ServicioAuth = Depends(obtener_servicio_auth),
) -> Usuario:
    return servicio.registrar(
        bd, datos.email, datos.password.get_secret_value()
    )


@router.post("/login", response_model=TokenResponse)
def login(
    datos: LoginRequest,
    response: Response,
    bd: Session = Depends(obtener_bd),
    servicio: ServicioAuth = Depends(obtener_servicio_auth),
    configuracion: ConfiguracionAuth = Depends(obtener_configuracion_auth),
) -> TokenResponse:
    resultado = servicio.login(
        bd, datos.email, datos.password.get_secret_value()
    )
    _establecer_cookie_refresh(response, resultado.refresh.token, configuracion)
    return TokenResponse(
        access_token=resultado.access_token,
        expires_in=servicio.acceso_ttl_segundos,
    )


@router.get("/me", response_model=UsuarioResponse)
def me(usuario: Usuario = Depends(usuario_actual)) -> Usuario:
    return usuario


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    request: Request,
    response: Response,
    bd: Session = Depends(obtener_bd),
    servicio: ServicioAuth = Depends(obtener_servicio_auth),
    configuracion: ConfiguracionAuth = Depends(obtener_configuracion_auth),
) -> TokenResponse:
    _validar_origen(request, configuracion)
    token = _obtener_refresh_cookie(request)
    _, access_token, nuevo = servicio.refresh(bd, token)
    _establecer_cookie_refresh(response, nuevo.token, configuracion)
    return TokenResponse(
        access_token=access_token,
        expires_in=servicio.acceso_ttl_segundos,
    )


@router.post("/logout", response_model=MensajeResponse)
def logout(
    request: Request,
    response: Response,
    bd: Session = Depends(obtener_bd),
    servicio: ServicioAuth = Depends(obtener_servicio_auth),
    configuracion: ConfiguracionAuth = Depends(obtener_configuracion_auth),
) -> MensajeResponse:
    _validar_origen(request, configuracion)
    token = request.cookies.get("refresh_token")
    if token:
        servicio.logout(bd, token)
    response.delete_cookie("refresh_token", path=RUTA_COOKIE_REFRESH)
    return MensajeResponse(mensaje="Sesión cerrada")


@router.post("/logout-todos", response_model=MensajeResponse)
def logout_todos(
    request: Request,
    response: Response,
    bd: Session = Depends(obtener_bd),
    servicio: ServicioAuth = Depends(obtener_servicio_auth),
    usuario: Usuario = Depends(usuario_actual),
    configuracion: ConfiguracionAuth = Depends(obtener_configuracion_auth),
) -> MensajeResponse:
    _validar_origen(request, configuracion)
    servicio.logout_todos(bd, usuario.id_usuario)
    response.delete_cookie("refresh_token", path=RUTA_COOKIE_REFRESH)
    return MensajeResponse(mensaje="Se cerraron todas las sesiones")
