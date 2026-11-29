from typing import Annotated, Literal

from fastapi import APIRouter, Body, Depends, Path, Query, status
from sqlalchemy.orm import Session

from ..base_datos import obtener_bd
from ..schemas.categorias_schemas import (
    CATEGORIA_CREATE_EJEMPLO,
    CATEGORIA_PATCH_EJEMPLOS,
    CATEGORIA_RESPONSE_EJEMPLO,
    CategoriaCreate,
    CategoriaPatch,
    CategoriaResponse,
)
from ..schemas.common import PaginatedResponse, respuesta_error
from ..services.categorias_servicio import CAMPOS_ORDEN, categoria_service

from ..dependencias_autenticacion import usuario_actual

router = APIRouter(
    prefix="/categorias",
    tags=["Categorias"],
    dependencies=[Depends(usuario_actual)],
)

CAMPOS_ORDEN_DOC = ", ".join(f"`{campo}`" for campo in sorted(CAMPOS_ORDEN))
DESCRIPCION_ORDEN = (
    f"Campos válidos para `ordenar_por`: {CAMPOS_ORDEN_DOC}. "
    "Cualquier otro campo devuelve 400."
)

CATEGORIA_CREATE_OPENAPI_EJEMPLOS = {
    "categoria_activa": {
        "summary": "Categoría activa con descripción",
        "value": CATEGORIA_CREATE_EJEMPLO,
    }
}
CATEGORIA_PATCH_OPENAPI_EJEMPLOS = {
    "descripcion": {
        "summary": "Actualizar solo la descripción",
        "value": CATEGORIA_PATCH_EJEMPLOS[0],
    },
    "estado": {
        "summary": "Desactivar la categoría",
        "value": CATEGORIA_PATCH_EJEMPLOS[1],
    },
}
CATEGORIAS_PAGINADAS_EJEMPLO = {
    "items": [CATEGORIA_RESPONSE_EJEMPLO],
    "total": 1,
    "pagina": 1,
    "limite": 20,
    "total_paginas": 1,
}


@router.post(
    "/",
    response_model=CategoriaResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear una categoría",
    description=(
        "Crea una categoría nueva. El nombre se compara sin distinguir mayúsculas: "
        "si ya existe una categoría con el mismo nombre se devuelve 409. "
        "El identificador y las fechas se generan en el servidor."
    ),
    response_description="Categoría creada correctamente",
    responses={
        status.HTTP_201_CREATED: {
            "description": "Categoría creada correctamente",
            "content": {
                "application/json": {
                    "examples": {"categoria_creada": {"value": CATEGORIA_RESPONSE_EJEMPLO}}
                }
            },
        },
        status.HTTP_409_CONFLICT: respuesta_error(
            "El nombre de la categoría ya está registrado",
            "CONFLICT",
            "Ya existe una categoría con el nombre 'Naturaleza'",
        ),
        status.HTTP_422_UNPROCESSABLE_CONTENT: respuesta_error(
            "El cuerpo de la petición no cumple las validaciones del esquema",
            "VALIDATION_ERROR",
            "Los datos no cumplen las validaciones del esquema",
            ["body.descripcion: String should have at most 255 characters"],
        ),
    },
)
def crear_categoria(
    categoria: Annotated[
        CategoriaCreate,
        Body(openapi_examples=CATEGORIA_CREATE_OPENAPI_EJEMPLOS),
    ],
    bd: Session = Depends(obtener_bd),
) -> CategoriaResponse:
    return categoria_service.crear(bd, categoria)


@router.get(
    "/",
    response_model=PaginatedResponse[CategoriaResponse],
    summary="Listar categorías",
    description=(
        "Devuelve una lista paginada de categorías. "
        "`activa` filtra por estado y `nombre` busca coincidencias parciales sin "
        "distinguir mayúsculas; ambos filtros se pueden combinar. "
        f"{DESCRIPCION_ORDEN} El orden se aplica antes de paginar."
    ),
    response_description="Lista paginada de categorías",
    responses={
        status.HTTP_200_OK: {
            "description": "Lista paginada de categorías",
            "content": {
                "application/json": {
                    "examples": {"categorias_paginadas": {"value": CATEGORIAS_PAGINADAS_EJEMPLO}}
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: respuesta_error(
            "El campo solicitado para ordenar no está permitido",
            "BUSINESS_RULE_VIOLATION",
            "El campo 'id_categoria' no es válido para ordenar",
        ),
        status.HTTP_422_UNPROCESSABLE_CONTENT: respuesta_error(
            "Algún parámetro de consulta no cumple las validaciones",
            "VALIDATION_ERROR",
            "Los datos no cumplen las validaciones del esquema",
            ["query.pagina: Input should be greater than or equal to 1"],
        ),
    },
)
def obtener_categorias(
    activa: bool | None = Query(
        None,
        description="Filtrar por estado activo (`true`) o inactivo (`false`).",
        examples=[True],
    ),
    nombre: str | None = Query(
        None,
        description="Coincidencia parcial por nombre, sin distinguir mayúsculas.",
        examples=["Naturaleza"],
    ),
    ordenar_por: str = Query(
        "nombre_categoria",
        description=DESCRIPCION_ORDEN,
        examples=["nombre_categoria"],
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
        description="Cantidad máxima de categorías por página (1 a 100).",
        examples=[20],
    ),
    bd: Session = Depends(obtener_bd),
) -> PaginatedResponse[CategoriaResponse]:
    return categoria_service.obtener_categorias(
        bd,
        activa=activa,
        nombre=nombre,
        ordenar_por=ordenar_por,
        direccion=direccion,
        pagina=pagina,
        limite=limite,
    )


@router.get(
    "/{id_categoria}",
    response_model=CategoriaResponse,
    summary="Obtener una categoría por ID",
    description=(
        "Devuelve una categoría existente a partir de su identificador. "
        "La respuesta incluye `cantidad_productos`, calculado en el servidor."
    ),
    response_description="Categoría solicitada",
    responses={
        status.HTTP_200_OK: {
            "description": "Categoría encontrada",
            "content": {
                "application/json": {
                    "examples": {"categoria_encontrada": {"value": CATEGORIA_RESPONSE_EJEMPLO}}
                }
            },
        },
        status.HTTP_404_NOT_FOUND: respuesta_error(
            "No existe una categoría con el ID solicitado",
            "RESOURCE_NOT_FOUND",
            "No existe una categoría con el ID solicitado",
        ),
    },
)
def obtener_categoria_por_id(
    id_categoria: Annotated[str, Path(description="Identificador de la categoría.")],
    bd: Session = Depends(obtener_bd),
) -> CategoriaResponse:
    return categoria_service.obtener_por_id(bd, id_categoria)


@router.patch(
    "/{id_categoria}",
    response_model=CategoriaResponse,
    summary="Actualizar parcialmente una categoría",
    description=(
        "Actualiza solo los campos enviados de una categoría existente. "
        "Los campos omitidos conservan su valor. "
        "`nombre_categoria` y `descripcion` no pueden quedar vacíos ni contener solo espacios."
    ),
    response_description="Categoría actualizada",
    responses={
        status.HTTP_200_OK: {
            "description": "Categoría actualizada correctamente",
            "content": {
                "application/json": {
                    "examples": {"categoria_actualizada": {"value": CATEGORIA_RESPONSE_EJEMPLO}}
                }
            },
        },
        status.HTTP_404_NOT_FOUND: respuesta_error(
            "No existe una categoría con el ID solicitado",
            "RESOURCE_NOT_FOUND",
            "No existe una categoría con el ID solicitado",
        ),
        status.HTTP_422_UNPROCESSABLE_CONTENT: respuesta_error(
            "El cuerpo de la petición no cumple las validaciones del esquema",
            "VALIDATION_ERROR",
            "Los datos no cumplen las validaciones del esquema",
            ["body.nombre_categoria: String should have at most 50 characters"],
        ),
    },
)
def actualizar_categoria(
    id_categoria: Annotated[str, Path(description="Identificador de la categoría a actualizar.")],
    datos: Annotated[
        CategoriaPatch,
        Body(openapi_examples=CATEGORIA_PATCH_OPENAPI_EJEMPLOS),
    ],
    bd: Session = Depends(obtener_bd),
) -> CategoriaResponse:
    return categoria_service.actualizar(bd, id_categoria, datos)


@router.delete(
    "/{id_categoria}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar una categoría",
    description=(
        "Elimina una categoría existente. No se permite eliminarla si tiene productos "
        "asociados u otras relaciones en la base de datos."
    ),
    response_description="Categoría eliminada (sin cuerpo)",
    responses={
        status.HTTP_204_NO_CONTENT: {"description": "Categoría eliminada correctamente (sin contenido)"},
        status.HTTP_404_NOT_FOUND: respuesta_error(
            "No existe una categoría con el ID solicitado",
            "RESOURCE_NOT_FOUND",
            "No existe una categoría con el ID solicitado",
        ),
        status.HTTP_409_CONFLICT: respuesta_error(
            "La categoría tiene relaciones que impiden eliminarla",
            "CONFLICT",
            "No se puede eliminar la categoría porque tiene productos asociados",
        ),
    },
)
def eliminar_categoria(
    id_categoria: Annotated[str, Path(description="Identificador de la categoría a eliminar.")],
    bd: Session = Depends(obtener_bd),
) -> None:
    categoria_service.eliminar(bd, id_categoria)
