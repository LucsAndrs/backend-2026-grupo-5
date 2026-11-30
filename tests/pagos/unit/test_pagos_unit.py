from unittest.mock import Mock, patch
import pytest
from pydantic import ValidationError
from app.schemas.pago_schemas import CrearPago
from app.domain.pago import MetodoPago
from app.services.pago_servicio import procesar_pago
from app.excepciones import BusinessRuleError, ConflictError

@pytest.mark.parametrize("monto", [0, -1, 0.001, float("inf")])
def test_monto_invalido(monto):
    with pytest.raises(ValidationError):
        CrearPago(id_venta="v", monto=monto, metodo_pago="debito")

def test_normaliza_metodo_y_id():
    datos = CrearPago(id_venta=" v ", monto=10.25, metodo_pago=" DEBITO ")
    assert datos.id_venta == "v" and datos.metodo_pago == MetodoPago.DEBITO

@pytest.mark.parametrize("ya_pagada,error", [(False, BusinessRuleError), (True, ConflictError)])
def test_pago_rechazado_no_guarda(ya_pagada, error):
    with patch("app.services.pago_servicio.venta_repositorio.obtener_por_id", return_value=Mock(total=2000)), patch("app.services.pago_servicio.pago_repositorio.existe_pago_exitoso", return_value=ya_pagada), patch("app.services.pago_servicio.pago_repositorio.guardar") as guardar:
        with pytest.raises(error):
            procesar_pago(Mock(), CrearPago(id_venta="v", monto=1000, metodo_pago="debito"))
    guardar.assert_not_called()
