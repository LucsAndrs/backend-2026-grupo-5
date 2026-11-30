from app.seguridad_refresh import ServicioRefresh
from app.repositories.refresh_token_repositorio import RefreshTokenRepositorio

def test_rotacion_conserva_familia_y_revoca_anterior(bd, usuario_activo, config_prueba):
    servicio = ServicioRefresh(config_prueba)
    repo = RefreshTokenRepositorio()
    anterior = servicio.emitir(usuario_activo.id_usuario)
    repo.crear(bd, anterior.registro)
    nuevo = servicio.emitir(usuario_activo.id_usuario)
    rotado = repo.rotar(bd, anterior.registro.token_hash, nuevo.registro)
    assert rotado.id_familia == anterior.registro.id_familia
    assert repo.obtener_por_hash(bd, anterior.registro.token_hash).fecha_revocacion is not None
    assert repo.obtener_por_hash(bd, nuevo.registro.token_hash).fecha_revocacion is None
    assert repo.rotar(bd, anterior.registro.token_hash, servicio.emitir(usuario_activo.id_usuario).registro) is None
    bd.rollback()

def test_revocar_usuario_persiste(bd, usuario_activo, config_prueba):
    servicio = ServicioRefresh(config_prueba)
    repo = RefreshTokenRepositorio()
    registros = [repo.crear(bd, servicio.emitir(usuario_activo.id_usuario).registro) for _ in range(2)]
    repo.revocar_usuario(bd, usuario_activo.id_usuario)
    assert all(repo.obtener_por_hash(bd, r.token_hash).fecha_revocacion is not None for r in registros)
