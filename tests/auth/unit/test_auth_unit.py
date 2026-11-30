from datetime import datetime, timedelta, timezone
import pytest
from app.configuracion_autenticacion import ConfiguracionAuth, ConfiguracionAuthInvalidaError
from app.seguridad_jwt import ServicioJWT, TokenInvalidoError
from app.seguridad_refresh import ServicioRefresh
from app.domain.refresh_token import hash_refresh_token

def test_secreto_corto_no_permitido():
    with pytest.raises(ConfiguracionAuthInvalidaError):
        ConfiguracionAuth(jwt_secret="corto")

def test_jwt_conserva_claims_y_expiracion(config_prueba):
    jwt = ServicioJWT(config_prueba)
    ahora = datetime.now(timezone.utc).replace(microsecond=0)
    claims = jwt.decodificar_access_token(jwt.crear_access_token("usuario", 3, ahora))
    assert claims.id_usuario == "usuario" and claims.token_version == 3
    assert claims.expiracion == ahora + config_prueba.access_ttl

def test_jwt_expirado_y_firma_incorrecta(config_prueba):
    jwt = ServicioJWT(config_prueba)
    with pytest.raises(TokenInvalidoError):
        jwt.decodificar_access_token(jwt.crear_access_token("u", 0, datetime.now(timezone.utc) - timedelta(days=1)))
    otro = ServicioJWT(ConfiguracionAuth(jwt_secret="otro-secreto-de-pruebas-de-32-caracteres"))
    with pytest.raises(TokenInvalidoError):
        jwt.decodificar_access_token(otro.crear_access_token("u", 0))

def test_refresh_emite_hash_y_familia(config_prueba):
    servicio = ServicioRefresh(config_prueba)
    a = servicio.emitir("u", "familia")
    b = servicio.emitir("u", "familia")
    assert a.token != b.token
    assert a.registro.token_hash == hash_refresh_token(a.token)
    assert a.registro.token_hash != a.token and a.registro.id_familia == "familia"
