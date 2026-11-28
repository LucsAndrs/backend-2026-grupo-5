from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


PRODUCTO_CREATE_EJEMPLO = {
    "nombre_producto": "Mochila de Senderismo",
    "descripcion": "Mochila de 30 litros para rutas de un día",
    "stock": 25,
    "stock_minimo": 5,
    "id_categoria": "2f8c1a4e-6b7d-4c3a-9e21-5d0f7a9b1c34",
    "precio": 39990,
}

PRODUCTO_PATCH_EJEMPLOS = [
    {"stock": 18, "precio": 41990},
    {"descripcion": "Mochila de 30 litros con cubierta impermeable"},
]

PRODUCTO_RESPONSE_EJEMPLO = {
    "id_producto": "9b4d2f10-8a3c-4e57-b6d9-1c0f5a7e2b83",
    "nombre_producto": "Mochila de Senderismo",
    "descripcion": "Mochila de 30 litros para rutas de un día",
    "stock": 25,
    "stock_minimo": 5,
    "id_categoria": "2f8c1a4e-6b7d-4c3a-9e21-5d0f7a9b1c34",
    "precio": 39990,
    "fecha_creacion": "2026-01-20T10:15:00",
    "fecha_actualizacion": "2026-02-12T16:40:00",
}


class ProductoCreate(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": PRODUCTO_CREATE_EJEMPLO})

    nombre_producto: str = Field(min_length=1, max_length=50)
    descripcion: str = Field(min_length=1, max_length=255)
    stock: int = Field(ge=0)
    stock_minimo: int = Field(ge=0)
    id_categoria: str = Field(min_length=1)
    precio: int = Field(ge=0)

    @field_validator("nombre_producto", "descripcion", "id_categoria")
    @classmethod
    def validar_texto_no_vacio(cls, valor: str) -> str:
        valor_validado = valor.strip()
        if not valor_validado:
            raise ValueError("El valor no puede estar vacío ni contener solo espacios")
        return valor_validado


class ProductoPatch(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": PRODUCTO_PATCH_EJEMPLOS})

    nombre_producto: Optional[str] = Field(default=None, min_length=1, max_length=50)
    descripcion: Optional[str] = Field(default=None, min_length=1, max_length=255)
    stock: Optional[int] = Field(default=None, ge=0)
    stock_minimo: Optional[int] = Field(default=None, ge=0)
    id_categoria: Optional[str] = Field(default=None, min_length=1)
    precio: Optional[int] = Field(default=None, ge=0)

    @field_validator("nombre_producto", "descripcion", "id_categoria")
    @classmethod
    def validar_texto_no_vacio(cls, valor: Optional[str]) -> Optional[str]:
        if valor is None:
            return valor
        valor_validado = valor.strip()
        if not valor_validado:
            raise ValueError("El valor no puede estar vacío ni contener solo espacios")
        return valor_validado


class ProductoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, json_schema_extra={"example": PRODUCTO_RESPONSE_EJEMPLO})

    id_producto: str
    nombre_producto: str
    descripcion: str
    stock: int
    stock_minimo: int
    id_categoria: str
    precio: int
    fecha_creacion: datetime
    fecha_actualizacion: datetime
