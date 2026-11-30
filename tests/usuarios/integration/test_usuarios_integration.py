import pytest
from app.domain.usuario import Usuario, EmailDuplicadoError
from app.repositories.usuario_repositorio import UsuarioRepositorio

def test_email_duplicado_no_crea_otro_usuario(bd, usuario_activo):
    repo = UsuarioRepositorio()
    with pytest.raises(EmailDuplicadoError):
        repo.crear(bd, Usuario(" OPERADOR@EXAMPLE.COM ", "otro-hash"))
    assert len(repo.listar(bd)) == 1

def test_activar_y_desactivar_persisten(bd):
    repo = UsuarioRepositorio()
    usuario = repo.crear(bd, Usuario("ana@example.com", "hash"))
    assert repo.activar(bd, usuario.id_usuario).activo is True
    assert repo.desactivar(bd, usuario.id_usuario).activo is False
    assert repo.obtener_por_id(bd, usuario.id_usuario).activo is False

def test_incrementar_version_persiste(bd, usuario_activo):
    repo = UsuarioRepositorio()
    repo.incrementar_token_version(bd, usuario_activo.id_usuario)
    assert repo.obtener_por_id(bd, usuario_activo.id_usuario).token_version == 1
