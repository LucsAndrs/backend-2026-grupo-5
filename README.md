# Minimarket API — Backend 2026 Grupo 5

API REST de un minimarket (categorías, productos, ventas, detalles y pagos) con **FastAPI**, **SQLAlchemy**, **Alembic** y **PostgreSQL**, organizada por capas e protegida con **JWT (access tokens) + refresh tokens opacos en cookie**.

- Swagger: `http://localhost:8001/docs` · OpenAPI: `http://localhost:8001/openapi.json`
- Adminer: `http://localhost:8080` · PostgreSQL: `localhost:5432`
- Python `>=3.14`, gestor [uv](https://docs.astral.sh/uv/)

## Integrantes y responsabilidades

| Integrante | GitHub | Responsabilidad principal |
| --- | --- | --- |
| Benjamín Alarcón | [@Benjamin-Alarcon](https://github.com/Benjamin-Alarcon) | Estructura inicial; capas y CRUD de categorías/productos; filtros, orden, paginación y relación categoría-producto. |
| Elías Ayuqueo | [@ecayuqueo](https://github.com/ecayuqueo) | Dominio y módulo de ventas; stock, atomicidad, excepciones, Docker, PostgreSQL y Adminer. |
| Lucas Villegas | [@LucsAndrs](https://github.com/LucsAndrs) | Organización de capas; detalle de venta; migraciones Alembic; seeders e integración en `main`. |
| Nicolás Calderón | [@nikitsz](https://github.com/nikitsz) | Dominio de pago, DTOs y módulo de pagos; validaciones y estandarización de nombres. |

## Instalación y ejecución

### Docker (recomendado)

Requisitos: Docker + Compose v2.

```bash
cp .env.example .env
docker compose up --build
```

La API aplica `alembic upgrade head` al arrancar (`compose.yml:25`).

```bash
docker compose ps
docker compose logs -f api
docker compose down      # detener
docker compose down -v   # además borra el volumen de PostgreSQL
```

### Local con uv

Requisitos: Python 3.14 y uv.

```bash
uv sync
export DATABASE_URL="sqlite:///./minimarket.db"   # o PostgreSQL, ver abajo
export JWT_SECRET="$(openssl rand -hex 32)"       # obligatorio, mínimo 32 caracteres
export COOKIE_SECURE=false                        # solo en local sin HTTPS
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

Para crear el administrador inicial configura además `ADMIN_EMAIL` y `ADMIN_PASSWORD` (mínimo 12 caracteres) antes de iniciar. Si no se configuran, no se crea ningún admin automáticamente.

> El proyecto no carga `.env` automáticamente fuera de Docker Compose; exporta las variables en tu shell.

| Servicio | URL |
| --- | --- |
| API (Docker) | `http://localhost:8001` |
| API (local) | `http://localhost:8000` |
| Swagger / ReDoc | `/docs` / `/redoc` |
| Adminer | `http://localhost:8080` |

## Variables de entorno

`.env.example`:

```dotenv
POSTGRES_USER=usuariouno
POSTGRES_PASSWORD=secreto4321
POSTGRES_DB=backend_database
DATABASE_URL=postgresql+psycopg://usuariouno:secreto4321@localhost:5432/backend_database
JWT_SECRET=                       # openssl rand -hex 32
ACCESS_TOKEN_MINUTOS=15
REFRESH_TOKEN_DIAS=7
COOKIE_SECURE=true                # false solo en desarrollo sin TLS
CORS_ORIGINS=http://localhost:5173
ADMIN_EMAIL=
ADMIN_PASSWORD=
```

| Variable | Descripción |
| --- | --- |
| `POSTGRES_USER` | Usuario de PostgreSQL. |
| `POSTGRES_PASSWORD` | Contraseña del usuario. |
| `POSTGRES_DB` | Nombre de la base de datos. |
| `DATABASE_URL` | Conexión SQLAlchemy. Compose la construye como `postgresql+psycopg://USER:PASS@db:5432/DB`. |
| `JWT_SECRET` | Secreto HS256. **Sin valor por defecto**: la app no arranca si falta o tiene menos de 32 caracteres. |
| `ACCESS_TOKEN_MINUTOS` | Vigencia del access token (default `15`). |
| `REFRESH_TOKEN_DIAS` | Vigencia del refresh token (default `7`). |
| `COOKIE_SECURE` | Si `true`, la cookie refresh solo viaja por HTTPS. Usar `false` únicamente en local. |
| `CORS_ORIGINS` | Orígenes permitidos separados por coma. No se admite `*` con credenciales. |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | Admin inicial idempotente. Se crea solo si el email no existe; nunca eleva una cuenta normal. |

Notas: sin `DATABASE_URL`, `app.base_datos` usa `sqlite:///./minimarket.db`; Alembic sí requiere `DATABASE_URL`. `.env` y `.env.*` están en `.gitignore`, excepto `.env.example`. Nunca publiques `JWT_SECRET`, `ADMIN_PASSWORD` ni contraseñas en el repositorio.

### Autenticación y autorización

- Las cuentas creadas con `/auth/registro` quedan **inactivas**; un admin debe activarlas con `POST /usuarios/{id_usuario}/activar`.
- Los endpoints de negocio (`/categorias`, `/productos`, `/ventas`, `/pagos`) requieren `Authorization: Bearer <access_token>` y una cuenta activa.
- La administración de cuentas (`/usuarios`) requiere `es_admin=true`. Un admin no puede desactivarse a sí mismo.
- Contraseñas: Argon2id vía `pwdlib`; DTOs con `SecretStr`, mínimo 12 caracteres y `extra="forbid"`. Nunca se devuelven ni se registran en logs.
- Lockout: 5 fallos consecutivos bloquean 15 minutos (UTC). Un login exitoso reinicia el contador. Para emails inexistentes se verifica contra un hash Argon2id ficticio, de modo que el error no revela si el email existe.
- Access token JWT HS256 con claims `sub`, `type=access`, `ver`, `iat`, `exp`, `jti`. El dependency verifica `activo` y que `ver` coincida con `token_version`; al desactivar o hacer logout global se incrementa `ver` y los tokens antiguos dejan de servir (401).
- Refresh token opaco (`secrets.token_urlsafe(32)`); solo se guarda SHA-256. Cookie `HttpOnly; SameSite=Strict; Path=/auth; Max-Age` y `Secure` según `COOKIE_SECURE`. La rotación es atómica; reutilizar un token revocado revoca toda su familia.
- Errores con envelope uniforme `{"error": {"code", "message", "details"}}`. Las respuestas 401 incluyen `WWW-Authenticate: Bearer`.
- Swagger muestra el esquema `BearerAuth`; el botón **Authorize** permite enviar el access token sin cambiar el sobre de errores.
- Las operaciones que consumen la cookie refresh (`/auth/refresh`, `/auth/logout` y `/auth/logout-todos`) validan el encabezado `Origin` contra `CORS_ORIGINS` cuando el cliente lo envía.

| Endpoint | Método | Descripción |
| --- | --- | --- |
| `/auth/registro` | POST | Crea cuenta inactiva con `{email, password}`. |
| `/auth/login` | POST | Devuelve `access_token`, `token_type` y `expires_in`; establece la cookie refresh. |
| `/auth/me` | GET | Datos del usuario autenticado. |
| `/auth/refresh` | POST | Rota la cookie refresh y devuelve un nuevo access token. |
| `/auth/logout` | POST | Revoca la familia de la sesión actual y borra la cookie. |
| `/auth/logout-todos` | POST | Revoca todos los refresh y aumenta `token_version`. |
| `/usuarios` | GET | Lista usuarios (solo admin). |
| `/usuarios/{id}/activar` | POST | Activa una cuenta (solo admin). |
| `/usuarios/{id}/desactivar` | POST | Desactiva una cuenta y cierra sus sesiones (solo admin). |

Ejemplo:

```bash
curl -X POST http://localhost:8001/auth/registro \
  -H 'Content-Type: application/json' \
  -d '{"email":"usuario@ejemplo.cl","password":"ContrasenaSegura123!"}'

curl -c cookies.txt -X POST http://localhost:8001/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"usuario@ejemplo.cl","password":"ContrasenaSegura123!"}'

curl -b cookies.txt -c cookies.txt -X POST http://localhost:8001/auth/refresh

curl -H "Authorization: Bearer $ACCESS_TOKEN" http://localhost:8001/auth/me
```

Códigos: `401` credenciales/token inválidos, `403` cuenta inactiva/no admin/lockout, `404` usuario inexistente, `409` email duplicado, `422` DTO inválido. En producción usa HTTPS: con `COOKIE_SECURE=true` la cookie refresh no se envía por HTTP.

## Diagrama de clases del dominio

```mermaid
classDiagram
    class Categoria {
        +str id_categoria
        +str nombre_categoria
        +str descripcion
        +bool activa
        +datetime fecha_creacion
        +datetime fecha_actualizacion
    }

    class Producto {
        +str id_producto
        +str nombre_producto
        +str descripcion
        +int stock
        +int stock_minimo
        +str id_categoria
        +int precio
        +datetime fecha_creacion
        +datetime fecha_actualizacion
    }

    class Venta {
        +str id_venta
        +str cliente
        +date fecha_venta
        +str numero_boleta
        +float total
        +list~DetalleVenta~ detalles
    }

    class DetalleVenta {
        +str id_detalle
        +str id_producto
        +str id_venta
        +int cantidad_producto
        +int subtotal
        +int precio_unitario
        +float iva
        +float descuento
    }

    class Pago {
        +str id_pago
        +str id_venta
        +date fecha_pago
        +float monto
        +str metodo_pago
        +EstadoPago estado_pago
    }

    class EstadoPago {
        <<Enumeration>>
        PENDIENTE
        EXITOSO
        RECHAZADO
    }

    class VentaServicio {
        <<Service>>
        +crear_venta(bd, datos)
        +agregar_detalle(venta, detalle)
        +calcular_total(venta)
    }

    class DetalleVentaServicio {
        <<Service>>
        +obtener_detalles_por_venta(bd, id_venta)
        +obtener_detalle_especifico(bd, id_venta, id_detalle)
    }

    Categoria "1" -- "0..*" Producto : clasifica
    Venta "1" *-- "0..*" DetalleVenta : contiene
    Producto "1" -- "0..*" DetalleVenta : aparece en
    Venta "1" -- "0..*" Pago : registra
    Pago ..> EstadoPago : usa
    VentaServicio ..> Venta
    VentaServicio ..> DetalleVenta
    DetalleVentaServicio ..> DetalleVenta
```

`POST /ventas` exige al menos un detalle, aunque la clase `Venta` puede
inicializarse con una lista vacía. El servicio de pagos rechaza un nuevo
pago si la venta ya tiene uno exitoso.

## Base de datos

- **PostgreSQL (Docker):** imagen `postgres:16`, volumen `postgres_data` y healthcheck. Desde el host: `postgresql+psycopg://usuariouno:secreto4321@localhost:5432/backend_database`.
- **SQLite (local):** `export DATABASE_URL="sqlite:///./minimarket.db"`.
- **Adminer:** sistema `PostgreSQL`, servidor `db` (red Compose) o `localhost` (host), usuario/contraseña/BD según `.env`.

El esquema incluye estas tablas.

| Tabla | Contenido |
| --- | --- |
| `categorias` | Categorías y estado activo. |
| `productos` | Productos, stock, precio y FK a categoría. |
| `ventas` | Cabecera con cliente, fecha, número de boleta único y total. |
| `detalles_ventas` | Líneas de venta con FK a venta y producto. |
| `pagos` | Pagos asociados a una venta. |
| `usuarios` | Email único, hash Argon2id, `activo`, `es_admin`, `token_version`, intentos y bloqueo. |
| `refresh_tokens` | Hash SHA-256 del token, familia, expiración y revocación; FK a `usuarios`. |

### Diagrama entidad-relación

```mermaid
erDiagram
    categorias ||..o{ productos : clasifica
    ventas ||..o{ detalles_ventas : contiene
    productos ||..o{ detalles_ventas : aparece_en
    ventas ||..o{ pagos : registra

    categorias {
        varchar id_categoria PK
        varchar(50) nombre_categoria
        varchar(255) descripcion
        boolean activa
        timestamp fecha_creacion
        timestamp fecha_actualizacion
    }

    productos {
        varchar id_producto PK
        varchar(50) nombre_producto
        varchar(255) descripcion
        integer stock
        integer stock_minimo
        varchar id_categoria FK
        integer precio
        timestamp fecha_creacion
        timestamp fecha_actualizacion
    }

    ventas {
        varchar id_venta PK
        varchar(90) cliente
        date fecha_venta
        varchar(32) numero_boleta UK "NOT NULL"
        float total "Admite NULL"
    }

    detalles_ventas {
        varchar id_detalle PK
        varchar id_producto FK
        varchar id_venta FK
        integer cantidad_producto
        float subtotal
        float precio_unitario
        float iva
        float descuento
    }

    pagos {
        varchar id_pago PK
        varchar id_venta FK
        date fecha_pago
        float monto
        varchar(30) metodo_pago
        varchar(20) estado_pago
    }
```

`PK` indica clave primaria, `FK` indica clave foránea y `UK` indica una
restricción de unicidad. Todas las columnas son obligatorias salvo `ventas.total`.
Las claves foráneas quedan fuera de la clave primaria de su tabla.

La base admite varios pagos por venta. Un índice único parcial sobre
`pagos.id_venta` permite como máximo un pago con `estado_pago = 'exitoso'` por venta.

## Migraciones y seeders

```bash
# Migraciones (local)
uv run alembic upgrade head
uv run alembic current
uv run alembic history
uv run alembic revision --autogenerate -m "descripcion"
uv run alembic downgrade -1

# Migraciones (Docker)
docker compose exec api alembic upgrade head

# Seeders (idempotentes, en orden de dependencias)
uv run python -m app.repositories.seeder.seed_todos
docker compose exec api python -m app.repositories.seeder.seed_todos
```

`seed_todos` inserta 5 categorías, 2 productos, 2 ventas, 4 detalles y 2 pagos demo. Orden: categorías → productos → ventas → detalles → pagos. Requiere que las tablas existan: ejecuta `alembic upgrade head` antes de sembrar (el contenedor de la API ya lo hace al iniciar).

## Estructura y capas

```text
app/
├── main.py               # FastAPI, routers y handlers de error
├── base_datos.py         # engine, sesión, Base y obtener_bd
├── excepciones.py        # ApiError y errores de negocio
├── domain/               # entidades puras (dataclasses/enums)
├── schemas/              # DTOs Pydantic de entrada/salida
├── models/               # modelos SQLAlchemy (ORM)
├── repositories/         # consultas y mapeo ORM ↔ dominio
│   └── seeder/           # datos demo
├── services/             # reglas de negocio
└── routers/              # endpoints HTTP
migrations/               # entorno y versiones Alembic
compose.yml  Dockerfile  alembic.ini  pyproject.toml
```

| Capa | Función | No debe hacer |
| --- | --- | --- |
| `routers/` | Endpoints, parámetros, códigos HTTP y `response_model`; inyecta la sesión. | Lógica de negocio ni SQL. |
| `schemas/` | Validar y tipar entrada/salida con Pydantic. | Acceder a la BD. |
| `services/` | Reglas de negocio: stock, totales, pagos, validaciones. | Conocer SQLAlchemy. |
| `repositories/` | Consultas, persistencia y conversión ORM ↔ dominio. | Reglas de negocio complejas. |
| `models/` | Mapeo de tablas y relaciones. | Exponerse directamente en la API. |
| `domain/` | Entidades puras con IDs y valores por defecto. | Depender de FastAPI/Pydantic/SQLAlchemy. |

```text
routers → services → repositories → models → BD
              ↘ schemas        repositories → domain ← services
```

## Recorrido de una solicitud

```mermaid
flowchart LR
    A[Cliente HTTP] --> B[Uvicorn] --> C[FastAPI main.py]
    C --> D[Router] --> E[obtener_bd]
    D --> F[Service] --> G[Repository] --> H[Modelo ORM] --> I[(PostgreSQL/SQLite)]
    G -. convierte .-> J[Entidad de dominio] --> F
    F -. construye .-> K[Schema Pydantic] --> D --> C
    C --> L{¿Excepción?}
    L -- Sí --> M[Handler de error] --> A
    L -- No --> N[response_model JSON] --> A
```

En `POST /ventas`, FastAPI valida la entrada con `VentaCreada`. El servicio verifica cantidades y stock, calcula los totales y genera un `numero_boleta` único. La venta, sus detalles y el descuento de stock se guardan en una sola transacción. La API responde `201` con `VentaRespuesta`, que incluye `numero_boleta`.

## Contrato REST

Base: `http://localhost:8001` (Docker) o `:8000` (local).

Errores uniformes:

```json
{ "error": { "code": "BUSINESS_RULE_VIOLATION", "message": "...", "details": [] } }
```

| Código | HTTP |
| --- | --- |
| `RESOURCE_NOT_FOUND` | 404 |
| `CONFLICT` | 409 |
| `BUSINESS_RULE_VIOLATION` | 400 |
| `VALIDATION_ERROR` | 422 |
| `HTTP_ERROR` | 404/405/etc. |

| Método | Ruta | Body / respuesta | Códigos |
| --- | --- | --- | --- |
| `POST` | `/categorias/` | `CategoriaCreate` → `CategoriaResponse` | 201, 409, 422 |
| `GET` | `/categorias/` | → `PaginatedResponse[CategoriaResponse]` | 200, 400, 422 |
| `GET` | `/categorias/{id_categoria}` | → `CategoriaResponse` | 200, 404 |
| `PATCH` | `/categorias/{id_categoria}` | `CategoriaPatch` → `CategoriaResponse` | 200, 404, 422 |
| `DELETE` | `/categorias/{id_categoria}` | → sin contenido | 204, 404, 409 |
| `POST` | `/productos/` | `ProductoCreate` → `ProductoResponse` | 201, 404, 409, 422 |
| `GET` | `/productos/` | → `PaginatedResponse[ProductoResponse]` | 200, 400, 422 |
| `GET` | `/productos/{id_producto}` | → `ProductoResponse` | 200, 404 |
| `PATCH` | `/productos/{id_producto}` | `ProductoPatch` → `ProductoResponse` | 200, 404, 422 |
| `DELETE` | `/productos/{id_producto}` | → sin contenido | 204, 404, 409 |
| `POST` | `/ventas` | `VentaCreada` → `VentaRespuesta` | 201, 400, 404, 422 |
| `GET` | `/ventas` | → `PaginatedResponse[VentaRespuesta]` | 200, 400, 422 |
| `GET` | `/ventas/{id_venta}` | → `VentaRespuesta` | 200, 404 |
| `GET` | `/ventas/{id_venta}/boleta` | → `BoletaResponse` | 200, 404 |
| `DELETE` | `/ventas/{id_venta}` | → sin contenido | 204, 404, 409 |
| `GET` | `/ventas/{id_venta}/detalles` | → `list[DetalleVentaConsulta]` | 200 |
| `GET` | `/ventas/{id_venta}/detalles/{id_detalle}` | → `DetalleVentaConsulta` | 200, 404 |
| `POST` | `/pagos` | `CrearPago` → `PagoRespuesta` | 201, 400, 404, 409, 422 |
| `GET` | `/pagos` | → `list[PagoRespuesta]` | 200 |
| `GET` | `/pagos/{id_pago}` | → `PagoRespuesta` | 200, 404, 422 |

Bodies principales:

```json
// POST /categorias/
{"nombre_categoria":"Abarrotes","descripcion":"Despensa","activa":true}

// POST /productos/
{"nombre_producto":"Arroz","descripcion":"Bolsa 1 kg","stock":10,"stock_minimo":2,"id_categoria":"UUID","precio":1200}

// POST /ventas
{"cliente":"Cliente Demo","detalles":[{"id_producto":"UUID","cantidad_producto":2}]}

// POST /pagos
{"id_venta":"UUID","monto":2400,"metodo_pago":"debito"}
```

Listados: `pagina` (≥1, default 1), `limite` (1–100, default 20), `direccion` (`asc`/`desc`). Categorías: `activa`, `nombre`, `ordenar_por` (default `nombre_categoria`). Productos: `id_categoria`, `nombre`, `ordenar_por` (default `nombre_producto`). Ventas: `cliente`, `ordenar_por` (`cliente`/`total`/`fecha_venta`).

Los endpoints `DELETE` devuelven `409 CONFLICT` si la categoría tiene productos asociados o si el producto figura en detalles de venta.

Reglas: cantidad > 0, stock suficiente y acumulado, stock se descuenta al vender y se repone al eliminar, venta pagada no se elimina (409); el pago requiere una venta existente (404) y un monto igual al total (400, `BUSINESS_RULE_VIOLATION`). Solo se permite un pago exitoso por venta: un segundo intento devuelve 409 (`CONFLICT`), y un índice único parcial en `pagos(id_venta)` donde `estado_pago = 'exitoso'` lo garantiza también ante solicitudes simultáneas en SQLite y PostgreSQL.

## OpenAPI

- Swagger UI: `/docs` · ReDoc: `/redoc` · JSON: `/openapi.json`

```bash
uv run python - <<'PY'
import json
from app.main import app
json.dump(app.openapi(), open("openapi.json", "w"), indent=2, ensure_ascii=False)
PY
```

## Ejecución de pruebas

Hay una colección `.http` con 9 casos de negocio más el login de autenticación: CRUD, validación inválida, recurso inexistente, regla de negocio, filtro/orden/paginación, persistencia, reglas de pago y validaciones adicionales de pago. El script además ejecuta una verificación de pagos simultáneos. Todas las peticiones de negocio envían `Authorization: Bearer {{tokenAcceso}}`, obtenido con las variables `ADMIN_EMAIL`/`ADMIN_PASSWORD`.

- Colección: `tests/pruebas.http`
- Verificación de concurrencia: `tests/verificar_concurrencia_pagos.py`
- Evidencia y explicación del aislamiento: `tests/EVIDENCIA.md`
- Ejecución automatizada sobre SQLite temporal: `tests/ejecutar_pruebas.sh`
- Suite `pytest`: `tests/test_autenticacion.py` (rotación, expiración, reutilización, logout, secuencial de perdedores, reglas admin, bootstrap/CORS) y `tests/test_persistencia_autenticacion.py`.
- Concurrencia real: `tests/test_concurrencia_refresh.py` usa hilos, sesiones independientes, barreras en el punto crítico y un esquema PostgreSQL único por ejecución; se omite si no hay `TEST_POSTGRES_URL`. SQLite no demuestra el bloqueo de filas de PostgreSQL, por eso la prueba secuencial de `test_autenticacion.py` no se presenta como prueba concurrente.

```bash
# Suite pytest (SQLite en memoria, sin tocar la BD de desarrollo)
uv run pytest -q

# Concurrencia real de refresh tokens (PostgreSQL desechable)
TEST_POSTGRES_URL=postgresql+psycopg://user:pass@localhost:5432/bd_desechable \
  uv run pytest tests/test_concurrencia_refresh.py -q

# Base temporal aislada (requiere uv, curl y Node/npx)
bash tests/ejecutar_pruebas.sh

# O contra una API ya levantada
npx --yes httpyac send tests/pruebas.http --all --no-color \
  --var baseUrl=http://localhost:8001 \
  --var adminEmail="$ADMIN_EMAIL" --var adminPassword="$ADMIN_PASSWORD"
```

## Notas

- Autenticación JWT + refresh rotatorio y CORS por lista blanca (ver secciones anteriores).
- No se implementó verificación de email, recuperación de contraseña, MFA ni rate limiting por IP: se recomienda añadirlos antes de exponer la API a Internet.
- `POST /categorias/` y `POST /productos/` devuelven la entidad de dominio, no el schema `*Response`.
=======
Las pruebas de integración de categorías y productos usan `pytest`, `TestClient` y SQLite en memoria. Se ejecutan con el siguiente comando.

```powershell
uv run --with pytest --with httpx python -m pytest tests/test_modulo_categorias_productos.py
```

## Notas

- Sin autenticación ni CORS.
- Categorías/productos usan barra final; ventas/pagos no.
- En Docker la API se publica en `8001` (el contenedor escucha en `8000`).
