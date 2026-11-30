import pytest
from datetime import datetime, timezone
from pydantic import ValidationError
from app.domain.usuario import Usuario
from app.schemas.auth_schemas import UsuarioActivoResponse, RegistroRequest

def test_usuario_normaliza_email_y_no_es_admin_por_defecto():
    usuario = Usuario(" ANA@EXAMPLE.COM ", "hash")
    assert usuario.email == "ana@example.com"
    assert not usuario.activo and not usuario.es_admin and usuario.token_version == 0

@pytest.mark.parametrize("datos", [{"email": "invalido", "password": "Contrasena123!"}, {"email": "ana@example.com", "password": "corta"}, {"email": "ana@example.com", "password": "Contrasena123!", "es_admin": True}])
def test_registro_rechaza_datos_invalidos(datos):
    with pytest.raises(ValidationError):
        RegistroRequest(**datos)

def test_fecha_bloqueo_se_serializa_sin_hash():
    fecha = datetime(2026, 1, 1, tzinfo=timezone.utc)
    usuario = Usuario("ana@example.com", "hash", bloqueado_hasta=fecha)
    salida = UsuarioActivoResponse.model_validate(usuario).model_dump(by_alias=True)
    assert salida["fecha_bloqueo"] == fecha and "password_hash" not in salida
