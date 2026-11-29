from typing import Annotated, Literal

from fastapi import APIRouter, Body, Depends, Path, Query, status
from sqlalchemy.orm import Session

from ..base_datos import obtener_bd
from ..schemas.common import PaginatedResponse, respuesta_error
from ..schemas.productos_schemas import (
    PRODUCTO_CREATE_EJEMPLO,
    PRODUCTO_PATCH_EJEMPLOS,
    PRODUCTO_RESPONSE_EJEMPLO,
    ProductoCreate,
    ProductoPatch,
    ProductoResponse,
)
from ..services.productos_servicio import CAMPOS_ORDEN, producto_service

from ..dependencias_autenticacion import usuario_actual

router = APIRouter(
    prefix="/productos",
    tags=["Productos"],
    dependencies=[Depends(usuario_actual)],
)

CAMPOS_ORDEN_DOC = ", ".join(f"`{campo}`" for campo in sorted(CAMPOS_ORDEN))
DESCRIPCION_ORDEN = (
    f"Campos válidos para `ordenar_por`: {CAMPOS_ORDEN_DOC}. "
    "Cualquier otro campo devuelve 400."
)

PRODUCTO_CREATE_OPENAPI_EJEMPLOS = {
    "producto_con_stock": {
        "summary": "Producto con stock y precio iniciales",
        "value": PRODUCTO_CREATE_EJEMPLO,
    }
}
PRODUCTO_PATCH_OPENAPI_EJEMPLOS = {
    "stock_precio": {
        "summary": "Actualizar stock y precio",
        "value": PRODUCTO_PATCH_EJEMPLOS[0],
    },
    "descripcion": {
        "summary": "Actualizar solo la descripción",
        "value": PRODUCTO_PATCH_EJEMPLOS[1],
    },
}
PRODUCTOS_PAGINADOS_EJEMPLO = {
    "items": [PRODUCTO_RESPONSE_EJEMPLO],
    "total": 1,
    "pagina": 1,
    "limite": 20,
    "total_paginas": 1,
}


@router.post(
    "/",
    response_model=ProductoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear un producto",
    description=(
        "Crea un producto asociado a una categoría existente. "
        "Si el `id_categoria` no existe se devuelve 404; si ya existe un producto con "
        "el mismo nombre, sin distinguir mayúsculas, se devuelve 409. "
        "El identificador y las fechas se generan en el servidor."
    ),
    response_description="Producto creado correctamente",
    responses={
        status.HTTP_201_CREATED: {
            "description": "Producto creado correctamente",
            "content": {
                "application/json": {
                    "examples": {"producto_creado": {"value": PRODUCTO_RESPONSE_EJEMPLO}}
                }
            },
        },
        status.HTTP_404_NOT_FOUND: respuesta_error(
            "La categoría indicada no existe",
            "RESOURCE_NOT_FOUND",
            "No existe una categoría con el ID solicitado",
        ),
        status.HTTP_409_CONFLICT: respuesta_error(
            "El nombre del producto ya está registrado",
            "CONFLICT",
            "Ya existe un producto con el nombre 'Mochila de Senderismo'",
        ),
        status.HTTP_422_UNPROCESSABLE_CONTENT: respuesta_error(
            "El cuerpo de la petición no cumple las validaciones del esquema",
            "VALIDATION_ERROR",
            "Los datos no cumplen las validaciones del esquema",
            ["body.stock: Input should be greater than or equal to 0"],
        ),
    },
)
def crear_producto(
    datos: Annotated[
        ProductoCreate,
        Body(openapi_examples=PRODUCTO_CREATE_OPENAPI_EJEMPLOS),
    ],
    bd: Session = Depends(obtener_bd),
) -> ProductoResponse:
    return producto_service.crear(bd, datos)


@router.get(
    "/",
    response_model=PaginatedResponse[ProductoResponse],
    summary="Listar productos",
    description=(
        "Devuelve una lista paginada de productos. "
        "`id_categoria` filtra por categoría exacta y `nombre` busca coincidencias "
        "parciales sin distinguir mayúsculas; ambos filtros se pueden combinar. "
        f"{DESCRIPCION_ORDEN} El orden se aplica antes de paginar."
    ),
    response_description="Lista paginada de productos",
    responses={
        status.HTTP_200_OK: {
            "description": "Lista paginada de productos",
            "content": {
                "application/json": {
                    "examples": {"productos_paginados": {"value": PRODUCTOS_PAGINADOS_EJEMPLO}}
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: respuesta_error(
            "El campo solicitado para ordenar no está permitido",
            "BUSINESS_RULE_VIOLATION",
            "El campo 'id_producto' no es válido para ordenar",
        ),
        status.HTTP_422_UNPROCESSABLE_CONTENT: respuesta_error(
            "Algún parámetro de consulta no cumple las validaciones",
            "VALIDATION_ERROR",
            "Los datos no cumplen las validaciones del esquema",
            ["query.limite: Input should be less than or equal to 100"],
        ),
    },
)
def obtener_productos(
    id_categoria: str | None = Query(
        None,
        description="Filtrar por identificador exacto de categoría.",
        examples=["2f8c1a4e-6b7d-4c3a-9e21-5d0f7a9b1c34"],
    ),
    nombre: str | None = Query(
        None,
        description="Coincidencia parcial por nombre, sin distinguir mayúsculas.",
        examples=["Mochila"],
    ),
    ordenar_por: str = Query(
        "nombre_producto",
        description=DESCRIPCION_ORDEN,
        examples=["nombre_producto"],
    ),
    direccion: Literal["asc", "desc"] = Query(
        "asc",
        description="Sentido del orden: `asc` ascendente o `desc` descendente.",
        examples=["asc"],
    ),
    pagina: int = Query(
        1,
        ge=1,
        description="Número de página, empezando en 1.",
        examples=[1],
    ),
    limite: int = Query(
        20,
        ge=1,
        le=100,
        description="Cantidad máxima de productos por página (1 a 100).",
        examples=[20],
    ),
    bd: Session = Depends(obtener_bd),
) -> PaginatedResponse[ProductoResponse]:
    return producto_service.obtener_productos(
        bd,
        id_categoria=id_categoria,
        nombre=nombre,
        ordenar_por=ordenar_por,
        direccion=direccion,
        pagina=pagina,
        limite=limite,
    )


@router.get(
    "/{id_producto}",
    response_model=ProductoResponse,
    summary="Obtener un producto por ID",
    description="Devuelve un producto existente a partir de su identificador.",
    response_description="Producto solicitado",
    responses={
        status.HTTP_200_OK: {
            "description": "Producto encontrado",
            "content": {
                "application/json": {
                    "examples": {"producto_encontrado": {"value": PRODUCTO_RESPONSE_EJEMPLO}}
                }
            },
        },
        status.HTTP_404_NOT_FOUND: respuesta_error(
            "No existe un producto con el ID solicitado",
            "RESOURCE_NOT_FOUND",
            "No existe un producto con el ID solicitado",
        ),
    },
)
def obtener_producto_por_id(
    id_producto: Annotated[str, Path(description="Identificador del producto.")],
    bd: Session = Depends(obtener_bd),
) -> ProductoResponse:
    return producto_service.obtener_por_id(bd, id_producto)


@router.patch(
    "/{id_producto}",
    response_model=ProductoResponse,
    summary="Actualizar parcialmente un producto",
    description=(
        "Actualiza solo los campos enviados de un producto existente. "
        "Los campos omitidos conservan su valor. Si se envía `id_categoria`, la "
        "categoría debe existir. Los valores numéricos no pueden ser negativos."
    ),
    response_description="Producto actualizado",
    responses={
        status.HTTP_200_OK: {
            "description": "Producto actualizado correctamente",
            "content": {
                "application/json": {
                    "examples": {"producto_actualizado": {"value": PRODUCTO_RESPONSE_EJEMPLO}}
                }
            },
        },
        status.HTTP_404_NOT_FOUND: respuesta_error(
            "No existe el producto o la categoría indicada en el cuerpo",
            "RESOURCE_NOT_FOUND",
            "No existe un producto o una categoría con el ID solicitado",
        ),
        status.HTTP_422_UNPROCESSABLE_CONTENT: respuesta_error(
            "El cuerpo de la petición no cumple las validaciones del esquema",
            "VALIDATION_ERROR",
            "Los datos no cumplen las validaciones del esquema",
            ["body.stock_minimo: Input should be greater than or equal to 0"],
        ),
    },
)
def actualizar_producto(
    id_producto: Annotated[str, Path(description="Identificador del producto a actualizar.")],
    datos: Annotated[
        ProductoPatch,
        Body(openapi_examples=PRODUCTO_PATCH_OPENAPI_EJEMPLOS),
    ],
    bd: Session = Depends(obtener_bd),
) -> ProductoResponse:
    return producto_service.actualizar(bd, id_producto, datos)


@router.delete(
    "/{id_producto}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar un producto",
    description=(
        "Elimina un producto existente. No se permite eliminarlo si está asociado a "
        "detalles de venta u otras relaciones en la base de datos."
    ),
    response_description="Producto eliminado (sin cuerpo)",
    responses={
        status.HTTP_204_NO_CONTENT: {"description": "Producto eliminado correctamente (sin contenido)"},
        status.HTTP_404_NOT_FOUND: respuesta_error(
            "No existe un producto con el ID solicitado",
            "RESOURCE_NOT_FOUND",
            "No existe un producto con el ID solicitado",
        ),
        status.HTTP_409_CONFLICT: respuesta_error(
            "El producto tiene relaciones que impiden eliminarlo",
            "CONFLICT",
            "No se puede eliminar el producto porque está asociado a detalles de venta",
        ),
    },
)
def eliminar_producto(
    id_producto: Annotated[str, Path(description="Identificador del producto a eliminar.")],
    bd: Session = Depends(obtener_bd),
) -> None:
    producto_service.eliminar(bd, id_producto)
