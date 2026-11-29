from datetime import date
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.detalle_venta_esquema import DetalleVentaCrear, DetalleVentaRespuesta
from app.schemas.pago_schemas import PagoRespuesta

VENTA_RESPONSE_EJEMPLO = {
    "id_venta": "e19c7a3b-5d42-4f8a-9c1e-7b2f6a4d8c30",
    "fecha_venta": "2026-11-28",
    "numero_boleta": "BOL-20261128-4F3A9C21",
    "cliente": "Ana Pérez",
    "total": 4200.0,
    "detalles": [
        {
            "id_detalle": "8f2c1d4e-7a63-4b59-8e2f-1c6d9b5a3e70",
            "id_producto": "c6f1a2d4-9b37-4e58-8a2c-3d7e5f1b9a60",
            "cantidad_producto": 2,
            "precio_unitario": 1200,
            "subtotal": 2400,
            "iva": 0.0,
            "descuento": 0.0,
        },
        {
            "id_detalle": "b6a4e8f1-2c35-4d97-a1f8-9e0b7c6d5a24",
            "id_producto": "d7e2b5c9-1a4f-4c8e-9b2d-6f0a3c1e5b74",
            "cantidad_producto": 1,
            "precio_unitario": 1800,
            "subtotal": 1800,
            "iva": 0.0,
            "descuento": 0.0,
        },
    ],
    "pago": {
        "id_pago": "9b2c7f41-6e5d-4a3b-9f80-1c2d3e4f5a6b",
        "id_venta": "e19c7a3b-5d42-4f8a-9c1e-7b2f6a4d8c30",
        "fecha_pago": "2026-11-28",
        "monto": 4200.0,
        "metodo_pago": "debito",
        "estado_pago": "exitoso",
    },
}

VENTA_CREADA_RESPONSE_EJEMPLO = {**VENTA_RESPONSE_EJEMPLO, "pago": None}

BOLETA_RESPONSE_EJEMPLO = {
    "id_venta": "e19c7a3b-5d42-4f8a-9c1e-7b2f6a4d8c30",
    "numero_boleta": "BOL-20261128-4F3A9C21",
    "fecha_venta": "2026-11-28",
    "cliente": "Ana Pérez",
    "items": [
        {
            "producto_id": "c6f1a2d4-9b37-4e58-8a2c-3d7e5f1b9a60",
            "cantidad": 2,
            "precio_unitario": 1200.0,
            "subtotal": 2400.0,
        },
        {
            "producto_id": "d7e2b5c9-1a4f-4c8e-9b2d-6f0a3c1e5b74",
            "cantidad": 1,
            "precio_unitario": 1800.0,
            "subtotal": 1800.0,
        },
    ],
    "total": 4200.0,
}


class VentaCreada(BaseModel):
    cliente: str = Field(..., min_length=3, max_length=90)
    detalles: list[DetalleVentaCrear] = Field(..., min_length=1)

    @field_validator("cliente", mode="before")
    @classmethod
    def validar_cliente_no_vacio(cls, valor):
        if isinstance(valor, str):
            return valor.strip()
        return valor


class VentaRespuesta(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": VENTA_RESPONSE_EJEMPLO})

    id_venta: str
    fecha_venta: date
    numero_boleta: str
    cliente: str
    total: float
    detalles: list[DetalleVentaRespuesta]
    pago: Optional[PagoRespuesta] = None

class BoletaItem(BaseModel):
    producto_id: str
    cantidad: int
    precio_unitario: float
    subtotal: float

class BoletaResponse(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": BOLETA_RESPONSE_EJEMPLO})

    id_venta: str
    numero_boleta: str
    fecha_venta: date
    cliente: str
    items: list[BoletaItem]
    total: float