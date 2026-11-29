"""Creación idempotente del administrador inicial desde variables de entorno."""

from sqlalchemy.orm import Session

from .configuracion_autenticacion import ConfiguracionAuth
from .domain.usuario import Usuario, normalizar_email
from .excepciones import ConflictError
from .repositories.usuario_repositorio import UsuarioRepositorio
from .seguridad_passwords import ServicioPasswords


def bootstrap_admin(
    bd: Session,
    configuracion: ConfiguracionAuth,
    repositorio: UsuarioRepositorio | None = None,
    servicio_passwords: ServicioPasswords | None = None,
) -> Usuario | None:
    """Crea el admin solo si no existe ese email; nunca eleva cuentas normales.

    Si el email ya existe (aunque sea una cuenta normal) no modifica nada
    y devuelve ``None``. Solo se llama explícitamente desde el arranque.
    """
    if not configuracion.admin_email or not configuracion.admin_password:
        return None
    repo = repositorio or UsuarioRepositorio()
    passwords = servicio_passwords or ServicioPasswords()
    email = normalizar_email(configuracion.admin_email)
    existente = repo.obtener_por_email(bd, email)
    if existente is not None:
        return None
    admin = Usuario(
        email=email,
        password_hash=passwords.hash(configuracion.admin_password),
        activo=True,
        es_admin=True,
    )
    try:
        return repo.crear(bd, admin)
    except ConflictError:
        # Otra instancia pudo crear el mismo email en paralelo.
        return None
