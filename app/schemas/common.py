from typing import Any, Generic, TypeVar
from pydantic import BaseModel

T = TypeVar("T")


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: list[str] = []


class ErrorResponse(BaseModel):
    error: ErrorDetail


def respuesta_error(
    descripcion: str,
    code: str,
    message: str,
    details: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "model": ErrorResponse,
        "description": descripcion,
        "content": {
            "application/json": {
                "examples": {
                    code: {
                        "value": {
                            "error": {
                                "code": code,
                                "message": message,
                                "details": details or [],
                            }
                        }
                    }
                }
            }
        },
    }


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    pagina: int
    limite: int
    total_paginas: int
