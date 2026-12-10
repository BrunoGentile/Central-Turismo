# Marketplace de paquetes turísticos — Argentina

Backend multi-tenant en **Python + FastAPI + PostgreSQL + SQLAlchemy + Alembic + Docker Compose** para publicar, buscar y comparar paquetes de agencias de turismo. El frontend existente (vanilla JS) consume la misma API y conserva su mock local para desarrollo.

El dataset de demostración no es inventado: son **12 ofertas publicadas por cuatro agencias reales**, con precio, fechas, hotel, régimen, duración, disponibilidad y URL de origen tomados de sus sitios públicos.

---

## 1. Fuentes reales y alcance

| Agencia | Sitio | Ofertas en el dataset |
| --- | --- | --- |
| Noche y Día Turismo | https://nocheydiaturismo.com/ | 3 |
| Pedraza Viajes y Turismo | https://pedraza.com.ar/ | 3 |
| Meridiano Turismo | https://www.meridianoturismo.com.ar/ | 3 |
| Oeste Viajes | https://www.oesteviajes.com/ | 3 |

Destinos: **Bariloche, Mendoza y Villa Carlos Paz**, con 4 agencias por destino para que la comparación tenga sentido.

### Matriz de ofertas

| Destino | Agencia | Duración | Hotel / transporte / régimen | Precio | Salida | Fuente |
| --- | --- | --- | --- | ---: | --- | --- |
| Bariloche | Noche y Día | 6 d / 5 n | Aguas del Sur / aéreo / desayuno | $681.200 | 2027-01-22 | [ver](https://nocheydiaturismo.com/paquete/3847) |
| Bariloche | Pedraza | 5 d / 4 n | Aspen Ski / aéreo / media pensión | $727.022 | 2027-01-14 | [ver](https://pedraza.com.ar/productos?destino=BRC) |
| Bariloche | Meridiano | 7 d / 4 n | Meridien Suite / bus semicama / media pensión | $399.999 | 2027-01-02 | [ver](https://www.meridianoturismo.com.ar/destino/205-enero-verano-2027/1629-bariloche-enero-2027/7859-02-01-2027.html) |
| Bariloche | Oeste | 7 d / 4 n | Meridien Suite / bus semicama / media pensión | $399.999 | 2027-01-02 | [ver](https://www.oesteviajes.com/paquetes-en-bus/bariloche) |
| Mendoza | Noche y Día | 6 d / 4 n | Cordón del Plata / semi-cama / desayuno | $565.980 | 2027-01-24 | [ver](https://nocheydiaturismo.com/paquete/3829) |
| Mendoza | Pedraza | 6 d / 3 n | Gran Vendimia / bus / media pensión | $236.981¹ | 2026-12-13 | [ver](https://pedraza.com.ar/productos?destino=MDZ) |
| Mendoza | Meridiano | 6 d / 3 n | Gran Vendimia / bus semicama / media pensión | $350.000 | 2027-02-01 | [ver](https://www.meridianoturismo.com.ar/destino/206-febrero-verano-2027/1691-mendoza-febrero-2027/8367-01-02-2027.html) |
| Mendoza | Oeste | 6 d / 3 n | Gran Vendimia / bus semicama / media pensión | $350.000 | 2027-01-02 | [ver](https://www.oesteviajes.com/paquetes-en-bus/mendoza) |
| Villa Carlos Paz | Noche y Día | 6 d / 4 n | El Mirador / semi-cama / desayuno | $431.740 | 2027-01-02 | [ver](https://nocheydiaturismo.com/paquete/3777) |
| Villa Carlos Paz | Pedraza | 6 d / 4 n | Howard Johnson / bus / media pensión | $407.681 | 2027-01-04 | [ver](https://pedraza.com.ar/productos?destino=VCP) |
| Villa Carlos Paz | Meridiano | 5 d / 3 n | Atenas / bus semicama / media pensión | $240.000 | 2027-02-03 | [ver](https://www.meridianoturismo.com.ar/destino/206-febrero-verano-2027/1684-carlos-paz-febrero-2027-atenas/8304-03-02-2027.html) |
| Villa Carlos Paz | Oeste | 5 d / 3 n | Atenas / bus semicama / media pensión | $240.000 | 2027-01-01 | [ver](https://www.oesteviajes.com/paquetes-en-bus/carlospaz) |

¹ Pedraza publica $236.981 como precio web con descuento; la tarifa lista es $296.226. Ambos datos se conservan en `taxes_fees_note`.

### Regla de datos

- No se inventan precios, fechas, hoteles, disponibilidad, inclusiones ni condiciones.
- `return_date` se deriva de `departure_date + duration_days - 1` porque las agencias no siempre publican la fecha de regreso.
- `vigencia_desde`, `vigencia_hasta` y `comision_porcentaje` son **metadatos del marketplace**, no datos publicados por la agencia. La vigencia usa la fecha de extracción y la fecha de salida; la comisión es una configuración del marketplace (10 %).
- Los datos legales no publicados se identifican con placeholders explícitos `NO-PUBLICADO-*` (por ejemplo, CUIT de Noche y Día). Nunca se inventa un CUIT.
- Cada fila conserva `source_url` con la URL directa de la oferta o del listado que se usó.

---

## 2. Arquitectura

```text
trivago de turismo/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── deps.py             # JWT, roles y aislamiento por tenant
│   │   │   ├── helpers.py          # publicación, vigencia, snapshots
│   │   │   └── routers/            # auth, empresas, paquetes, búsqueda, ventas...
│   │   ├── core/                   # configuración, seguridad, errores
│   │   ├── db/                     # engine, sesión y Base
│   │   ├── jobs/                   # vencimiento diario
│   │   ├── models.py               # 15 tablas, enums y check de publicación
│   │   ├── schemas.py              # Pydantic v2
│   │   ├── seed.py                 # seed idempotente desde CSV
│   │   └── main.py                 # FastAPI + CORS + handlers
│   ├── migrations/                 # Alembic 0001
│   ├── seeds/
│   │   ├── empresas.csv            # 4 agencias
│   │   ├── paquetes.csv            # 12 ofertas reales
│   │   └── export_mock.py          # CSV -> frontend/mocks/paquetes.json
│   ├── tests/                      # unitarios + integración PostgreSQL
│   ├── Dockerfile
│   ├── docker-compose.yml
│   ├── requirements.txt
│   └── .env.example
├── contracts/
│   └── openapi.yaml                # contrato canónico
└── frontend/                       # MVP vanilla JS + mock HTTP local
```

### Modelo de aislamiento

- El **tenant, la empresa y el vendedor se derivan del JWT**; nunca del body ni de un query param.
- Las tablas de negocio tienen `tenant_id`.
- Un recurso de otra empresa responde **404** para no filtrar su existencia.
- Un rol sin permiso responde **403**.
- El frontend envía `Authorization: Bearer <token>`; el login devuelve `token` (compatibilidad con el mock).
- Las contraseñas se almacenan con PBKDF2-HMAC-SHA256 y no se registran secretos ni PII en logs.

---

## 3. Puesta en marcha con Docker

Requiere Docker Desktop con Compose.

```powershell
cd backend
Copy-Item .env.example .env
# Editar .env: POSTGRES_PASSWORD, JWT_SECRET_KEY, SEED_ADMIN_PASSWORD y SEED_SELLER_PASSWORD
docker compose up -d db
docker compose run --rm migrate
docker compose --profile tools run --rm seed
docker compose up -d api vencimientos
```

Verificar:

```text
http://localhost:8000/api/health
http://localhost:8000/docs
```

> `seed` no tiene contraseñas por defecto. Si `SEED_ADMIN_PASSWORD` está vacía, falla con un error explícito.
> El servicio `vencimientos` corre el job cada 24 horas dentro de Compose.

### Variables principales

| Variable | Obligatoria | Uso |
| --- | --- | --- |
| `DATABASE_URL` | Sí | PostgreSQL, esquema `postgresql+psycopg://...` |
| `JWT_SECRET_KEY` | Sí | Firma de access/refresh tokens |
| `POSTGRES_PASSWORD` | Sí (Compose) | Password de la base local |
| `SEED_ADMIN_PASSWORD` | Sí para seed | Password de super admin y admins de agencia |
| `SEED_SELLER_PASSWORD` | No | Si falta, usa la de admin |
| `CORS_ORIGINS` | No | Por defecto `http://localhost:4173,http://127.0.0.1:4173` |
| `COOKIE_SECURE` | No | `true` en producción con HTTPS |

---

## 4. Puesta en marcha local (sin Docker)

Requiere Python 3.11+ y un PostgreSQL accesible.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

$env:DATABASE_URL="postgresql+psycopg://usuario:password@localhost:5432/dyv"
$env:JWT_SECRET_KEY="un-secreto-largo-y-aleatorio"
$env:SEED_ADMIN_PASSWORD="una-clave-local-segura"
$env:SEED_SELLER_PASSWORD="otra-clave-local-segura"

alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

Usuarios demo creados por el seed (las contraseñas salen del entorno):

| Usuario | Rol | Empresa |
| --- | --- | --- |
| `super@marketplace.local` | `super_admin` | Plataforma |
| `admin.noche@demo.local` | `empresa` / admin | Noche y Día |
| `admin.pedraza@demo.local` | `empresa` / admin | Pedraza |
| `admin.meridiano@demo.local` | `empresa` / admin | Meridiano |
| `admin.oeste@demo.local` | `empresa` / admin | Oeste |
| `vendedor@demo.local` | `vendedor` | Vendedor demo |

El seed es idempotente: busca tenants por `slug`, usuarios por email y paquetes por `empresa_id + source_url`.

---

## 5. Endpoints clave

Base: `http://localhost:8000/api`. Contrato completo: [`contracts/openapi.yaml`](contracts/openapi.yaml).

| Método | Ruta | Quién | Qué hace |
| --- | --- | --- | --- |
| POST | `/auth/login` | Público | Login; devuelve `token` y usuario |
| GET | `/paquetes` | Público | Búsqueda por destino, fechas, precio, tipo, transporte |
| GET | `/paquetes/{id}` | Público | Detalle de oferta publicada |
| GET | `/comparacion?ids=...` | Público | Hasta 3 ofertas publicadas; informa omitidas |
| GET | `/empresas` | Público | Agencias aprobadas |
| GET/POST | `/empresa/paquetes` | Empresa | Panel y alta de paquetes |
| POST | `/empresa/paquetes/{id}/publicar` | Empresa | Publica solo si están todos los obligatorios |
| POST | `/empresa/paquetes/importar-csv` | Empresa | Importación CSV |
| POST | `/empresa/paquetes/{id}/validar-venta` | Empresa | Atajo legacy de validación |
| POST | `/ventas` | Vendedor | Registra venta pendiente |
| POST | `/empresas/me/ventas/{id}/validar` | Empresa | Valida y genera comisión |
| GET | `/vendedores/me/comisiones` | Vendedor | Comisiones propias |
| GET | `/empresas/me/ventas` | Empresa | Ventas recibidas |
| GET | `/clientes` | Vendedor | Cartera del vendedor |
| POST | `/cotizaciones` | Vendedor | Guarda cotización (máximo 3 paquetes) |
| GET | `/cotizaciones/{id}/publica` | Público | Vista sin datos personales |

Ejemplo rápido:

```powershell
$login = Invoke-RestMethod -Method Post `
  -Uri http://localhost:8000/api/auth/login `
  -ContentType "application/json" `
  -Body '{"email":"admin.noche@demo.local","contrasena":"TU_CLAVE"}'

Invoke-RestMethod "http://localhost:8000/api/paquetes?destino=bariloche"
Invoke-RestMethod "http://localhost:8000/api/comparacion?ids=ID1,ID2,ID3"
```

La búsqueda por `destino` es insensible a mayúsculas y acentos, y busca en destino, nombre, región y descripción. Por eso `bariloche`, `BARILOCHE` y `carlos paz` funcionan.

---

## 6. Reglas de publicación, vigencia y comisiones

- Un paquete solo se publica si tiene: destino, fechas, duración, precio, moneda, servicios incluidos/no incluidos, condiciones de cancelación, vigencia, habilitación y empresa aprobada.
- La base tiene un `CHECK` que impide publicar filas incompletas; la API devuelve `422` con `campos_faltantes`.
- Un paquete publicado deja de ser visible si:
  - `vigencia_hasta < hoy`, o
  - `departure_date < hoy`.
- El job `python -m app.jobs.vencer_paquetes` marca esos paquetes como `vencido`. En Compose corre en bucle cada 86400 s.
- Una venta nace `pendiente_validacion`. **La comisión solo se genera al validar la venta**, con el porcentaje del paquete y el mes actual.
- Los cobros son stubs: no se integra una pasarela real.

---

## 7. Tests

Unitarios y de integridad del dataset (no requieren PostgreSQL):

```powershell
cd backend
python -m pytest -q
```

Integración contra PostgreSQL (la base se destruye y se migra desde cero):

```powershell
$env:TEST_DATABASE_URL="postgresql+psycopg://usuario:password@localhost:5432/dyv_test"
python -m pytest -q -m integration
```

La suite de integración cubre aislamiento por empresa, publicación bloqueada, búsqueda pública, comparación, comisiones solo tras validar, 403 por rol y job de vencimiento. Si no existe `TEST_DATABASE_URL`, los tests de integración se **saltan** en lugar de fallar.

---

## 8. Frontend y mock

```powershell
cd frontend
npm start
# http://localhost:4173/index.html
```

El mock lee `frontend/mocks/paquetes.json`, que se genera desde el CSV canónico:

```powershell
python backend/seeds/export_mock.py
```

Después de regenerar el JSON hay que reiniciar `npm start` para que el servidor mock tome los cambios. El frontend puede apuntar a la API real con `?api=http://localhost:8000/api`.

Detalle del frontend: [`frontend/README.md`](frontend/README.md).

---

## 9. Limitaciones conocidas

- En este workspace **no hay Docker ni `psql`**, por lo que la migración y el E2E contra PostgreSQL real no se pudieron ejecutar localmente. La migración sí se validó en modo offline y el modelo está sincronizado con el SQL.
- El mock del frontend es una foto estática del dataset; el backend es la fuente de verdad para vencimientos y publicación.
- Los datos de Pedraza, Meridiano y Oeste se tomaron de las páginas públicas indicadas; si una agencia cambia precio o disponibilidad, hay que reextraer y volver a ejecutar el seed.
- El `source_url` de Pedraza apunta al listado por código de destino, porque su API interna se alimenta de esa búsqueda; el producto y precio se identifican en el CSV.

Estado técnico y próximos pasos: [`HANDOFF.md`](HANDOFF.md).
