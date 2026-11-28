from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


CATEGORIA_CREATE_EJEMPLO = {
    "nombre_categoria": "Naturaleza",
    "descripcion": "Atractivos naturales y rutas de senderismo de la región",
    "activa": True,
}

CATEGORIA_PATCH_EJEMPLOS = [
    {"descripcion": "Atractivos naturales, lagos y rutas de senderismo"},
    {"activa": False},
]

CATEGORIA_RESPONSE_EJEMPLO = {
    "id_categoria": "2f8c1a4e-6b7d-4c3a-9e21-5d0f7a9b1c34",
    "nombre_categoria": "Naturaleza",
    "descripcion": "Atractivos naturales y rutas de senderismo de la región",
    "activa": True,
    "fecha_creacion": "2026-01-15T09:30:00",
    "fecha_actualizacion": "2026-02-10T11:45:00",
    "cantidad_productos": 12,
}


class CategoriaCreate(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": CATEGORIA_CREATE_EJEMPLO})

    nombre_categoria: str = Field(min_length=1, max_length=50)
    descripcion: str = Field(min_length=1, max_length=255)
    activa: bool

    @field_validator("nombre_categoria", "descripcion")
    @classmethod
    def validar_texto_no_vacio(cls, valor: str) -> str:
        valor_validado = valor.strip()
        if not valor_validado:
            raise ValueError("El valor no puede estar vacío ni contener solo espacios")
        return valor_validado


class CategoriaPatch(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": CATEGORIA_PATCH_EJEMPLOS})

    nombre_categoria: Optional[str] = Field(default=None, min_length=1, max_length=50)
    descripcion: Optional[str] = Field(default=None, min_length=1, max_length=255)
    activa: Optional[bool] = None

    @field_validator("nombre_categoria", "descripcion")
    @classmethod
    def validar_texto_no_vacio(cls, valor: Optional[str]) -> Optional[str]:
        if valor is None:
            return valor
        valor_validado = valor.strip()
        if not valor_validado:
            raise ValueError("El valor no puede estar vacío ni contener solo espacios")
        return valor_validado


class CategoriaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, json_schema_extra={"example": CATEGORIA_RESPONSE_EJEMPLO})

    id_categoria: str
    nombre_categoria: str
    descripcion: str
    activa: bool
    fecha_creacion: datetime
    fecha_actualizacion: datetime
    cantidad_productos: int
