from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from .base_datos import SesionLocal
from .bootstrap_admin import bootstrap_admin
from .configuracion_autenticacion import ConfiguracionAuth
from .dependencias_autenticacion import configuracion_auth
from .excepciones import ApiError, UnauthorizedError
from .routers import categorias_ruta, productos_ruta, venta_ruta
from .routers.pago_ruta import router as pago_router
from .routers.detalle_venta_ruta import router as detalle_venta_router
from .routers.auth_ruta import router as auth_router
from .routers.usuarios_ruta import router as usuarios_router
from .schemas.common import ERROR_RESPONSES, ErrorDetail, ErrorResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    with SesionLocal() as bd:
        bootstrap_admin(bd, configuracion_auth)
    yield


app = FastAPI(responses=ERROR_RESPONSES, lifespan=lifespan)

if configuracion_auth.cors_origens:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(configuracion_auth.cors_origens),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )


def _envelope(code: str, message: str, details: list[str]) -> dict:
    return ErrorResponse(error=ErrorDetail(code=code, message=message, details=details)).model_dump()


@app.exception_handler(ApiError)
async def controlar_api_error(request: Request, exc: ApiError):
    headers = {}
    if isinstance(exc, UnauthorizedError):
        headers["WWW-Authenticate"] = 'Bearer realm="minimarket-api"'
    return JSONResponse(
        status_code=exc.status_code,
        content=_envelope(exc.code, exc.message, exc.details),
        headers=headers,
    )


@app.exception_handler(RequestValidationError)
async def controlar_validation_error(request: Request, exc: RequestValidationError):
    detalles = [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()]
    return JSONResponse(
        status_code=422,
        content=_envelope("VALIDATION_ERROR", "Los datos no cumplen las validaciones del esquema", detalles),
    )


@app.exception_handler(StarletteHTTPException)
async def controlar_http_error(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content=_envelope("HTTP_ERROR", str(exc.detail), []),
    )


@app.exception_handler(IntegrityError)
async def controlar_integrity_error(request: Request, exc: IntegrityError):
    return JSONResponse(
        status_code=409,
        content=_envelope("CONFLICT", "El cambio viola una restricción de integridad de la base de datos", []),
    )


app.include_router(auth_router)
app.include_router(usuarios_router)
app.include_router(venta_ruta.router)
app.include_router(categorias_ruta.router)
app.include_router(productos_ruta.router)
app.include_router(detalle_venta_router)
app.include_router(pago_router)

_OPERACIONES_SIN_VALIDACION_422 = (
    ("/categorias/{id_categoria}", "get"),
    ("/categorias/{id_categoria}", "delete"),
    ("/productos/{id_producto}", "get"),
    ("/productos/{id_producto}", "delete"),
)

_openapi_original = app.openapi


def openapi() -> dict:
    esquema = _openapi_original()
    for ruta, metodo in _OPERACIONES_SIN_VALIDACION_422:
        operacion = esquema.get("paths", {}).get(ruta, {}).get(metodo)
        if operacion is not None:
            operacion.get("responses", {}).pop("422", None)
    return esquema


app.openapi = openapi

from .models import categoria_modelos, pago_modelos, producto_modelos, venta_modelos
