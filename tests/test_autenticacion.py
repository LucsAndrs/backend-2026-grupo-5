"""Pruebas HTTP de autenticación, autorización y rotación de tokens."""

import os
from datetime import datetime, timedelta, timezone

os.environ.setdefault("JWT_SECRET", "secreto-de-prueba-con-al-menos-32-caracteres")
os.environ.setdefault("COOKIE_SECURE", "false")
os.environ.setdefault("CORS_ORIGINS", "http://frontend.test")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.base_datos import Base, obtener_bd  # noqa: E402
from app.configuracion_autenticacion import ConfiguracionAuth  # noqa: E402
from app.dependencias_autenticacion import (  # noqa: E402
    configuracion_auth,
    servicio_auth,
    usuario_actual,
)
from app.domain.refresh_token import hash_refresh_token  # noqa: E402
from app.domain.usuario import EmailDuplicadoError, Usuario  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402,F401
    categoria_modelos,
    detalle_venta_modelos,
    pago_modelos,
    producto_modelos,
    refresh_token_modelos,
    usuario_modelos,
    venta_modelos,
)
from app.models.refresh_token_modelos import RefreshTokenBD  # noqa: E402
from app.models.usuario_modelos import UsuarioBD  # noqa: E402
from app.repositories.refresh_token_repositorio import (  # noqa: E402
    RefreshTokenRepositorio,
)
from app.repositories.usuario_repositorio import UsuarioRepositorio  # noqa: E402
from app.seguridad_jwt import ServicioJWT  # noqa: E402

CONFIGURACION = ConfiguracionAuth(
    jwt_secret=os.environ["JWT_SECRET"],
    access_token_minutos=15,
    refresh_token_dias=7,
    cookie_secure=False,
    cors_origens=(os.environ["CORS_ORIGINS"],),
)
RELOJ = lambda: datetime.now(timezone.utc)  # noqa: E731

EMAIL = "usuario@ejemplo.cl"
PASSWORD = "ContrasenaSegura123!"


@pytest.fixture()
def cliente():
    motor = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SesionPrueba = sessionmaker(autocommit=False, autoflush=False, bind=motor)
    Base.metadata.create_all(bind=motor)

    def override_bd():
        bd = SesionPrueba()
        try:
            yield bd
        finally:
            bd.close()

    servicio = type(servicio_auth)(
        CONFIGURACION,
        UsuarioRepositorio(),
        RefreshTokenRepositorio(),
        ahora=RELOJ,
    )
    app.dependency_overrides[obtener_bd] = override_bd
    from app.dependencias_autenticacion import obtener_servicio_auth

    app.dependency_overrides[obtener_servicio_auth] = lambda: servicio
    with TestClient(app) as c:
        with SesionPrueba() as bd_prueba:
            yield c, bd_prueba, servicio
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=motor)
    motor.dispose()


def activar(bd, id_usuario):
    u = bd.query(UsuarioBD).filter(UsuarioBD.id_usuario == id_usuario).one()
    u.activo = True
    bd.commit()


def registrar_y_activar(cliente):
    c, bd, _ = cliente
    respuesta = c.post(
        "/auth/registro", json={"email": EMAIL, "password": PASSWORD}
    )
    assert respuesta.status_code == 201
    activar(bd, respuesta.json()["id_usuario"])
    return respuesta.json()["id_usuario"]


def login(cliente, email=EMAIL, password=PASSWORD):
    c, _, _ = cliente
    return c.post("/auth/login", json={"email": email, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


# 1. Registro crea usuario pendiente
def test_registro_crea_usuario_inactivo(cliente):
    c, bd, _ = cliente
    respuesta = c.post(
        "/auth/registro", json={"email": EMAIL, "password": PASSWORD}
    )
    assert respuesta.status_code == 201
    assert respuesta.json()["activo"] is False
    assert "password" not in respuesta.json()
    assert bd.query(UsuarioBD).filter(UsuarioBD.email == EMAIL).one().activo is False


# 2. Validación de DTO
@pytest.mark.parametrize(
    "payload",
    [
        {"email": "no-es-email", "password": PASSWORD},
        {"email": EMAIL, "password": "corta"},
        {"email": EMAIL, "password": PASSWORD, "extra": 1},
    ],
)
def test_registro_rechaza_datos_invalidos(cliente, payload):
    c, _, _ = cliente
    respuesta = c.post("/auth/registro", json=payload)
    assert respuesta.status_code == 422
    assert respuesta.json()["error"]["code"] == "VALIDATION_ERROR"


# 3. Contraseña almacenada como Argon2id, nunca en claro
def test_password_se_almacena_como_hash_argon2id(cliente):
    c, bd, _ = cliente
    c.post("/auth/registro", json={"email": EMAIL, "password": PASSWORD})
    hash_guardado = (
        bd.query(UsuarioBD).filter(UsuarioBD.email == EMAIL).one().password_hash
    )
    assert PASSWORD not in hash_guardado
    assert hash_guardado.startswith("$argon2id$")


# 4. Login devuelve access token y cookie segura
def test_login_devuelve_token_y_cookie(cliente):
    registrar_y_activar(cliente)
    respuesta = login(cliente)
    assert respuesta.status_code == 200
    assert respuesta.json()["token_type"] == "Bearer"
    cookie = respuesta.cookies.get("refresh_token")
    assert cookie
    cabecera = respuesta.headers["set-cookie"]
    assert "HttpOnly" in cabecera
    assert "samesite=strict" in cabecera.lower()
    assert "Path=/auth" in cabecera
    assert "Max-Age=604800" in cabecera


# 5. Error genérico de credenciales
def test_login_no_revela_si_el_email_existe(cliente):
    registrar_y_activar(cliente)
    falta_email = login(cliente, email="otro@ejemplo.cl")
    mala_clave = login(cliente, password="OtraContrasena123!")
    assert falta_email.status_code == mala_clave.status_code == 401
    assert falta_email.json() == mala_clave.json()


# 6. Lockout tras 5 fallos y reset tras éxito
def test_lockout_y_reset(cliente):
    registrar_y_activar(cliente)
    for _ in range(5):
        assert login(cliente, password="Incorrecta123!").status_code == 401
    bloqueado = login(cliente)
    assert bloqueado.status_code == 403
    c, bd, _ = cliente
    usuario = bd.query(UsuarioBD).filter(UsuarioBD.email == EMAIL).one()
    assert usuario.bloqueado_hasta is not None
    hasta = usuario.bloqueado_hasta
    if hasta.tzinfo is None:
        hasta = hasta.replace(tzinfo=timezone.utc)
    assert hasta > datetime.now(timezone.utc)
    usuario.bloqueado_hasta = None
    usuario.intentos_fallidos = 0
    bd.commit()
    assert login(cliente).status_code == 200
    assert (
        bd.query(UsuarioBD).filter(UsuarioBD.email == EMAIL).one().intentos_fallidos
        == 0
    )


# 7. Usuario pendiente no puede usar API
def test_usuario_pendiente_recibe_403(cliente):
    c, _, _ = cliente
    c.post("/auth/registro", json={"email": EMAIL, "password": PASSWORD})
    respuesta = login(cliente)
    assert respuesta.status_code == 403
    assert respuesta.json()["error"]["code"] == "FORBIDDEN"


# 8. Ataques a JWT: alg none, secret erróneo y tipo inválido
def test_ataques_a_jwt_son_rechazados(cliente):
    import jwt

    registrar_y_activar(cliente)
    token = login(cliente).json()["access_token"]
    c, _, _ = cliente
    assert c.get("/auth/me", headers=bearer(token)).status_code == 200
    assert c.get("/auth/me").status_code == 401
    assert (
        c.get("/auth/me", headers=bearer("token.invalido")).status_code == 401
    )
    firma_mala = jwt.encode(
        {"sub": "x", "type": "access", "ver": 0},
        "otro-secreto-con-al-menos-32-caracteres!!",
        algorithm="HS256",
    )
    assert c.get("/auth/me", headers=bearer(firma_mala)).status_code == 401
    sin_firma = jwt.encode(
        {"sub": "x", "type": "access", "ver": 0},
        key="",
        algorithm="none",
    )
    respuesta = c.get("/auth/me", headers=bearer(sin_firma))
    assert respuesta.status_code == 401
    assert respuesta.headers["www-authenticate"].startswith("Bearer")


# 9. Rotación de refresh token
def test_refresh_rota_token(cliente):
    registrar_y_activar(cliente)
    primera = login(cliente)
    viejo = primera.cookies.get("refresh_token")
    segunda = cliente[0].post("/auth/refresh")
    assert segunda.status_code == 200
    nuevo = segunda.cookies.get("refresh_token")
    assert nuevo and nuevo != viejo
    c, bd, _ = cliente
    assert (
        bd.query(RefreshTokenBD)
        .filter(RefreshTokenBD.token_hash.is_not(None))
        .count()
        == 2
    )


# 9b. Un refresh expirado se rechaza sin crear un token nuevo
def test_refresh_expirado_es_rechazado(cliente):
    registrar_y_activar(cliente)
    c, bd, _ = cliente
    token = login(cliente).cookies.get("refresh_token")
    fila = (
        bd.query(RefreshTokenBD)
        .filter(RefreshTokenBD.token_hash == hash_refresh_token(token))
        .one()
    )
    fila.fecha_expiracion = datetime.now(timezone.utc) - timedelta(hours=1)
    bd.commit()

    respuesta = c.post("/auth/refresh", headers={"Cookie": f"refresh_token={token}"})
    assert respuesta.status_code == 401
    assert (
        bd.query(RefreshTokenBD).count() == 1
    ), "un refresh expirado no debe generar otro token"


# 10. Reutilizar refresh revoca la familia
def test_reutilizacion_revoca_familia(cliente):
    registrar_y_activar(cliente)
    c, bd, _ = cliente
    viejo = login(cliente).cookies.get("refresh_token")
    nuevo = c.post("/auth/refresh").cookies.get("refresh_token")
    reutilizado = c.post("/auth/refresh", headers={"Cookie": f"refresh_token={viejo}"})
    assert reutilizado.status_code == 401
    assert c.post(
        "/auth/refresh", headers={"Cookie": f"refresh_token={nuevo}"}
    ).status_code == 401
    assert (
        bd.query(RefreshTokenBD)
        .filter(RefreshTokenBD.fecha_revocacion.is_(None))
        .count()
        == 0
    )


# 11. Carrera secuencial: solo una rotación exitosa (NO es prueba de concurrencia)
# La concurrencia real con bloqueo de fila se valida en
# tests/test_concurrencia_refresh.py con PostgreSQL temporal.
def test_refresh_secuencial_solo_uno_gana(cliente):
    registrar_y_activar(cliente)
    c, bd, _ = cliente
    token = login(cliente).cookies.get("refresh_token")
    resultados = [
        c.post("/auth/refresh", headers={"Cookie": f"refresh_token={token}"})
        for _ in range(3)
    ]
    assert sum(r.status_code == 200 for r in resultados) == 1
    assert sum(r.status_code == 401 for r in resultados) == 2


# 12. Logout y logout-todos invalidan sesiones y access tokens
def test_logout_y_logout_todos(cliente):
    id_usuario = registrar_y_activar(cliente)
    c, bd, _ = cliente
    primera = login(cliente)
    token1 = primera.json()["access_token"]
    segunda = login(cliente)
    token2 = segunda.json()["access_token"]
    cookie_segunda = f"refresh_token={segunda.cookies.get('refresh_token')}"
    assert c.post(
        "/auth/logout", headers={"Cookie": cookie_segunda}
    ).status_code == 200
    assert c.get("/auth/me", headers=bearer(token2)).status_code == 200
    assert c.post(
        "/auth/logout-todos", headers=bearer(token1)
    ).status_code == 200
    assert c.get("/auth/me", headers=bearer(token1)).status_code == 401
    assert c.get("/auth/me", headers=bearer(token2)).status_code == 401
    assert (
        bd.query(UsuarioBD).filter(UsuarioBD.id_usuario == id_usuario).one().token_version
        == 1
    )


# 13. Reglas de administración
def test_reglas_admin(cliente):
    registrar_y_activar(cliente)
    c, bd, _ = cliente
    normal = bd.query(UsuarioBD).filter(UsuarioBD.email == EMAIL).one()
    token = login(cliente).json()["access_token"]
    assert c.get("/usuarios", headers=bearer(token)).status_code == 403
    assert (
        c.post(
            f"/usuarios/{normal.id_usuario}/desactivar", headers=bearer(token)
        ).status_code
        == 403
    )

    admin = Usuario(
        email="admin@ejemplo.cl",
        password_hash="hash",
        activo=True,
        es_admin=True,
    )
    bd.add(
        UsuarioBD(
            id_usuario=admin.id_usuario,
            email=admin.email,
            password_hash=admin.password_hash,
            activo=True,
            es_admin=True,
            token_version=0,
            intentos_fallidos=0,
        )
    )
    bd.commit()
    admin_token = ServicioJWT(CONFIGURACION).crear_access_token(
        admin.id_usuario, 0
    )
    assert c.get("/usuarios", headers=bearer(admin_token)).status_code == 200
    assert (
        c.post(
            f"/usuarios/{admin.id_usuario}/desactivar", headers=bearer(admin_token)
        ).status_code
        == 403
    )
    assert (
        c.post(
            f"/usuarios/{normal.id_usuario}/desactivar", headers=bearer(admin_token)
        ).status_code
        == 200
    )
    assert c.get("/auth/me", headers=bearer(token)).status_code == 403
    assert (
        c.post(
            f"/usuarios/{normal.id_usuario}/activar", headers=bearer(admin_token)
        ).status_code
        == 200
    )
    assert (
        c.post(
            "/usuarios/no-existe/activar", headers=bearer(admin_token)
        ).status_code
        == 404
    )


# 14. Bootstrap admin seguro y CORS
def test_bootstrap_admin_y_cors(cliente):
    from app.bootstrap_admin import bootstrap_admin

    c, bd, _ = cliente
    config_con_admin = ConfiguracionAuth(
        jwt_secret=CONFIGURACION.jwt_secret,
        admin_email="Admin@Ejemplo.cl",
        admin_password="ContrasenaAdmin123!",
        cookie_secure=False,
    )
    creado = bootstrap_admin(bd, config_con_admin)
    assert creado.es_admin and creado.activo
    assert bootstrap_admin(bd, config_con_admin) is None
    assert bd.query(UsuarioBD).filter(UsuarioBD.es_admin.is_(True)).count() == 1

    c.post("/auth/registro", json={"email": "normal@ejemplo.cl", "password": PASSWORD})
    config_normal = ConfiguracionAuth(
        jwt_secret=CONFIGURACION.jwt_secret,
        admin_email="normal@ejemplo.cl",
        admin_password="OtraContrasena123!",
        cookie_secure=False,
    )
    assert bootstrap_admin(bd, config_normal) is None
    assert (
        bd.query(UsuarioBD)
        .filter(UsuarioBD.email == "normal@ejemplo.cl", UsuarioBD.es_admin.is_(False))
        .count()
        == 1
    )

    origen = "http://frontend.test"
    respuesta = c.options(
        "/auth/login",
        headers={
            "Origin": origen,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert respuesta.status_code == 200
    assert respuesta.headers["access-control-allow-origin"] == origen
    assert respuesta.headers["access-control-allow-credentials"] == "true"
    assert "PATCH" in respuesta.headers["access-control-allow-methods"]
    assert "DELETE" in respuesta.headers["access-control-allow-methods"]
    rechazado = c.options(
        "/auth/login",
        headers={
            "Origin": "http://malicioso.test",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert "access-control-allow-origin" not in rechazado.headers


def test_openapi_expone_bearer_y_autoriza(cliente):
    c, _, _ = cliente
    esquema = c.get("/openapi.json").json()
    assert (
        esquema["components"]["securitySchemes"]["BearerAuth"]["scheme"] == "bearer"
    )
    assert esquema["paths"]["/auth/me"]["get"]["security"] == [
        {"BearerAuth": []}
    ]
    assert "security" not in esquema["paths"]["/auth/login"]["post"]


def test_refresh_valida_origen(cliente):
    registrar_y_activar(cliente)
    c, _, _ = cliente
    token = login(cliente).cookies.get("refresh_token")
    rechazado = c.post(
        "/auth/refresh",
        headers={
            "Origin": "http://malicioso.test",
            "Cookie": f"refresh_token={token}",
        },
    )
    assert rechazado.status_code == 403
    assert rechazado.json()["error"]["code"] == "FORBIDDEN"
    permitido = c.post(
        "/auth/refresh",
        headers={
            "Origin": "http://frontend.test",
            "Cookie": f"refresh_token={token}",
        },
    )
    assert permitido.status_code == 200


def test_logout_valida_origen(cliente):
    registrar_y_activar(cliente)
    c, _, _ = cliente
    token = login(cliente).cookies.get("refresh_token")
    rechazado = c.post(
        "/auth/logout",
        headers={
            "Origin": "http://malicioso.test",
            "Cookie": f"refresh_token={token}",
        },
    )
    assert rechazado.status_code == 403
    permitido = c.post(
        "/auth/logout",
        headers={
            "Origin": "http://frontend.test",
            "Cookie": f"refresh_token={token}",
        },
    )
    assert permitido.status_code == 200


def test_logout_todos_no_parcial_si_falla_version(cliente, monkeypatch):
    id_usuario = registrar_y_activar(cliente)
    _, bd, servicio = cliente
    login(cliente)

    def fallar(*args, **kwargs):
        raise RuntimeError("fallo simulado")

    monkeypatch.setattr(servicio._usuarios, "incrementar_token_version", fallar)
    with pytest.raises(RuntimeError):
        servicio.logout_todos(bd, id_usuario)

    assert (
        bd.query(RefreshTokenBD)
        .filter(
            RefreshTokenBD.id_usuario == id_usuario,
            RefreshTokenBD.fecha_revocacion.is_(None),
        )
        .count()
        == 1
    )
    assert (
        bd.query(UsuarioBD).filter(UsuarioBD.id_usuario == id_usuario).one().token_version
        == 0
    )


def test_desactivar_usuario_no_parcial_si_falla_revocacion(cliente, monkeypatch):
    id_usuario = registrar_y_activar(cliente)
    _, bd, servicio = cliente
    login(cliente)

    def fallar(*args, **kwargs):
        raise RuntimeError("fallo simulado")

    monkeypatch.setattr(servicio._refresh_repo, "revocar_usuario", fallar)
    with pytest.raises(RuntimeError):
        servicio.desactivar_usuario(bd, id_usuario, "otro-admin")

    usuario = bd.query(UsuarioBD).filter(UsuarioBD.id_usuario == id_usuario).one()
    assert usuario.activo is True
    assert usuario.token_version == 0
    assert (
        bd.query(RefreshTokenBD)
        .filter(
            RefreshTokenBD.id_usuario == id_usuario,
            RefreshTokenBD.fecha_revocacion.is_(None),
        )
        .count()
        == 1
    )


def test_listar_usuarios_expone_fecha_bloqueo(cliente):
    registrar_y_activar(cliente)
    c, bd, _ = cliente
    for _ in range(5):
        assert login(cliente, password="Incorrecta123!").status_code == 401

    admin = Usuario(
        email="admin-listado@ejemplo.cl",
        password_hash="hash",
        activo=True,
        es_admin=True,
    )
    bd.add(
        UsuarioBD(
            id_usuario=admin.id_usuario,
            email=admin.email,
            password_hash=admin.password_hash,
            activo=True,
            es_admin=True,
            token_version=0,
            intentos_fallidos=0,
        )
    )
    bd.commit()
    token_admin = ServicioJWT(CONFIGURACION).crear_access_token(
        admin.id_usuario, 0
    )

    respuesta = c.get("/usuarios", headers=bearer(token_admin))
    assert respuesta.status_code == 200
    encontrado = next(u for u in respuesta.json() if u["email"] == EMAIL)
    assert encontrado["fecha_bloqueo"] is not None


def test_bootstrap_admin_acepta_carrera_de_email(cliente):
    from app.bootstrap_admin import bootstrap_admin

    _, bd, _ = cliente
    config = ConfiguracionAuth(
        jwt_secret=CONFIGURACION.jwt_secret,
        admin_email="AdminCarrera@Ejemplo.cl",
        admin_password="ContrasenaAdmin123!",
        cookie_secure=False,
    )

    class RepoColision(UsuarioRepositorio):
        def obtener_por_email(self, bd, email):
            return None

        def crear(self, bd, usuario, *, commit=True):
            raise EmailDuplicadoError("email duplicado en carrera")

    assert bootstrap_admin(bd, config, repositorio=RepoColision()) is None
