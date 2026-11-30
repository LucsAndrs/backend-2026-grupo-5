import pytest
from app.excepciones import ConflictError, BusinessRuleError
from app.schemas.pago_schemas import CrearPago
from app.services.pago_servicio import procesar_pago, obtener_pago, listar_pagos
from app.repositories.pago_repositorio import pago_repositorio
from app.domain.pago import Pago, MetodoPago, EstadoPago
from datetime import date

def test_pago_persistido_y_unico(bd, venta):
    datos = CrearPago(id_venta=venta.id_venta, monto=venta.total, metodo_pago="credito")
    pago = procesar_pago(bd, datos)
    assert obtener_pago(bd, pago.id_pago).estado_pago == EstadoPago.EXITOSO
    with pytest.raises(ConflictError):
        procesar_pago(bd, datos)
    assert len(listar_pagos(bd)) == 1

def test_monto_incorrecto_no_persiste(bd, venta):
    with pytest.raises(BusinessRuleError):
        procesar_pago(bd, CrearPago(id_venta=venta.id_venta, monto=1, metodo_pago="debito"))
    assert listar_pagos(bd) == []

def test_indice_unico_impide_dos_pagos_exitosos(bd, venta):
    def nuevo():
        return Pago(venta.id_venta, date.today(), venta.total, MetodoPago.DEBITO, EstadoPago.EXITOSO)
    pago_repositorio.guardar(bd, nuevo())
    with pytest.raises(ConflictError):
        pago_repositorio.guardar(bd, nuevo())
    assert len(listar_pagos(bd)) == 1
