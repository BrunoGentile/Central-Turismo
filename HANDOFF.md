# HANDOFF — Backend marketplace de turismo

Estado: **2026-12-10**. Backend FastAPI multi-tenant entregado con contrato, migración, API, seed real desde CSV, tests y documentación. El frontend existente quedó apuntando al mismo contrato y su mock fue reemplazado por las 12 ofertas reales.

> **Importante:** en este entorno no hay Docker ni `psql`. La migración se validó en modo offline y el modelo está sincronizado con el SQL, pero **no se pudo aplicar contra un PostgreSQL real ni correr el E2E de integración**. Ese es el primer paso pendiente al recibir el proyecto.

---

## 1. Qué se entregó

| Entregable | Ubicación | Estado |
| --- | --- | --- |
| Contrato OpenAPI | `contracts/openapi.yaml` | 39 paths, 50 operaciones, 45 esquemas |
| Migración inicial | `backend/migrations/versions/0001_initial_schema.py` | Validada offline; 15 tablas |
| Modelos | `backend/app/models.py` | Enums, `tenant_id`, `CHECK` de publicación |
| API FastAPI | `backend/app/api/` + `backend/app/main.py` | 54 rutas, prefijo `/api` |
| Schemas | `backend/app/schemas.py` | Pydantic v2 y alias de compatibilidad |
| Seed real | `backend/app/seed.py` + `backend/seeds/*.csv` | Idempotente, requiere passwords por entorno |
| Mock frontend espejo | `backend/seeds/export_mock.py` + `frontend/mocks/paquetes.json` | 12 ofertas, 4 agencias, 3 destinos |
| Tests unitarios/dataset | `backend/tests/test_rules.py`, `test_seed_data.py` | 12 passed |
| Tests integración | `backend/tests/test_api_integration.py` | 7 skipped sin PostgreSQL |
| Job de vencimiento | `backend/app/jobs/vencer_paquetes.py` | CLI y servicio Compose |
| Docker | `backend/Dockerfile`, `backend/docker-compose.yml` | API, migrate, seed, vencimientos |
| Variables de entorno | `backend/.env.example` | Sin secretos reales |
| Documentación | `README.md`, `frontend/README.md`, este archivo | Actualizada |

### Dataset

12 ofertas publicadas por agencias reales, 4 por destino:

- **Bariloche**: Noche y Día, Pedraza, Meridiano, Oeste.
- **Mendoza**: Noche y Día, Pedraza, Meridiano, Oeste.
- **Villa Carlos Paz**: Noche y Día, Pedraza, Meridiano, Oeste.

Cada fila conserva `source_url`. Los precios y fechas están en `backend/seeds/paquetes.csv` y en la tabla del `README.md`.

---

## 2. Decisiones técnicas

1. **Tenant/empresa/vendedor salen del JWT**, no del body. Los recursos de otra empresa responden `404`; los roles sin permiso, `403`.
2. **`tenant_id` en tablas de negocio** y filtros explícitos en todos los routers.
3. **Publicación bloqueada** por un `CHECK` en PostgreSQL y por `paquete_publicable()` en la API. La API devuelve `422` con `campos_faltantes`.
4. **Vencimiento por fecha + job diario**: un paquete deja de ser público si `vigencia_hasta < hoy` o `departure_date < hoy`. El job lo pasa a `vencido`.
5. **Comisión solo tras validar la venta**. Una venta nace `pendiente_validacion`; al validarla se crea la comisión con el porcentaje del paquete.
6. **Compatibilidad con el frontend**:
   - login devuelve `token`;
   - `active` se acepta como alias de `publicado`;
   - existe `POST /empresa/paquetes/{id}/validar-venta` como atajo legacy.
7. **Búsqueda por destino** insensible a mayúsculas/acentos; busca en destino, nombre, región y descripción.
8. **Comparador** acepta `?ids=...` y `?destino=...` en el frontend; el backend limita a 3 ofertas y devuelve `ids_omitidos`.
9. **Datos legales no publicados** se reemplazan por placeholders `NO-PUBLICADO-*`, nunca por CUIT inventados.
10. **Metadatos del marketplace**: `vigencia_desde`, `vigencia_hasta`, `return_date` derivada y `comision_porcentaje` (10 %) no se presentan como datos publicados por la agencia. Están documentados en el README.

---

## 3. Validaciones ejecutadas

### Tests

```text
12 passed, 7 skipped in 2.47s
```

Los 7 skipped son los tests de integración porque `TEST_DATABASE_URL` no está definida. Los 12 unitarios incluyen:

- normalización de destino con acentos/mayúsculas;
- publicación bloqueada por campos faltantes;
- regreso anterior a la salida;
- paquete completo publicable;
- estado público y vencimiento por vigencia y por fecha de salida;
- hash de contraseña sin texto plano;
- integridad del CSV real (12 filas, 4 por destino, 3 por agencia, `source_url`);
- espejo CSV → JSON del mock.

### Mock del frontend

Con `npm start` en `frontend` y el JSON regenerado:

| Consulta | Resultado |
| --- | --- |
| `GET /api/paquetes?destino=bariloche` | 4 ofertas, 4 agencias |
| `GET /api/paquetes?destino=BARILOCHE` | 4 ofertas, 4 agencias |
| `GET /api/paquetes?destino=mendoza` | 4 ofertas, 4 agencias |
| `GET /api/paquetes?destino=villa%20carlos%20paz` | 4 ofertas, 4 agencias |
| `GET /api/paquetes?destino=carlos%20paz` | 4 ofertas, 4 agencias |

Precios observados en el mock: Bariloche `399999 / 399999 / 681200 / 727022`; Mendoza `236981 / 350000 / 350000 / 565980`; Villa Carlos Paz `240000 / 240000 / 407681 / 431740`.

### API

- Importación de `app.main` validada con 54 rutas, 39 paths y 48 esquemas.
- Contrato y routers cubiertos 50/50 en la revisión anterior.
- La migración se validó en modo offline; no se aplicó a PostgreSQL real en este entorno.

---

## 4. Cómo levantar el backend

### Docker (recomendado)

```powershell
cd backend
Copy-Item .env.example .env
# Editar .env con POSTGRES_PASSWORD, JWT_SECRET_KEY y SEED_ADMIN_PASSWORD
docker compose up -d db
docker compose run --rm migrate
docker compose --profile tools run --rm seed
docker compose up -d api vencimientos
```

Servicios:

- `api`: FastAPI en `http://localhost:8000`, docs en `/docs`.
- `migrate`: `alembic upgrade head`, corre una vez.
- `seed`: perfil `tools`, crea tenants/empresas/usuarios/paquetes.
- `vencimientos`: `python -m app.jobs.vencer_paquetes --loop --interval 86400`.

### Local

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

$env:DATABASE_URL="postgresql+psycopg://usuario:password@localhost:5432/dyv"
$env:JWT_SECRET_KEY="un-secreto-largo"
$env:SEED_ADMIN_PASSWORD="clave-local"
$env:SEED_SELLER_PASSWORD="clave-local-vendedor"

alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

### Tests de integración

```powershell
$env:TEST_DATABASE_URL="postgresql+psycopg://usuario:password@localhost:5432/dyv_test"
python -m pytest -q -m integration
```

**El fixture destruye el esquema `public` de `TEST_DATABASE_URL` y vuelve a correr la migración.** Usar una base descartable, nunca la de desarrollo.

---

## 5. Cómo regenerar el dataset y el mock

El CSV es la fuente de verdad:

1. Editar `backend/seeds/empresas.csv` o `backend/seeds/paquetes.csv`.
2. Regenerar el mock:

   ```powershell
   python backend/seeds/export_mock.py
   ```

3. Reiniciar el mock del frontend (`Ctrl+C` y `npm start` en `frontend`).
4. Volver a correr el seed del backend (`python -m app.seed`) para reflejar los cambios en PostgreSQL.

El seed busca paquetes por `empresa_id + source_url`, así que **no duplica** si se ejecuta dos veces. Si cambia la URL de origen de una oferta, se crea una fila nueva; conviene actualizar la URL en el CSV de forma deliberada.

---

## 6. Estructura de datos y responsabilidades

### `backend/seeds/paquetes.csv`

Columnas principales: `mock_id`, `empresa_slug`, `name`, `destination`, `tipo_paquete`, `departure_date`, `return_date`, `duration_days`, `duration_nights`, `transport`, `price`, `currency`, `hotel`, `meals`, `availability`, `services_included`, `services_not_included`, `cancellation_conditions`, `vigencia_desde`, `vigencia_hasta`, `source_url`, `habilitacion_numero`.

- `mock_id` solo se usa para el JSON del frontend.
- `empresa_slug` relaciona con `empresas.csv`.
- `return_date` se deriva si la agencia no la publica; se documenta como metadato.
- `source_url` es obligatoria y se conserva en la base.

### `backend/app/seed.py`

- Crea tenants `sistema`, `empresa` y `vendedor`.
- Crea 4 empresas aprobadas y sus admins.
- Crea un vendedor demo, su suscripción PRO y un cliente demo.
- Carga los 12 paquetes y los deja `publicado` o `vencido` según la fecha.
- Requiere `SEED_ADMIN_PASSWORD` (mínimo 8 caracteres). `SEED_SELLER_PASSWORD` es opcional y cae en la de admin.
- Nunca imprime contraseñas.

### Job de vencimiento

```powershell
python -m app.jobs.vencer_paquetes
python -m app.jobs.vencer_paquetes --loop --interval 86400
```

Marca como `vencido` solo los paquetes `publicado` con `deleted_at IS NULL` que ya pasaron su vigencia o su fecha de salida.

---

## 7. Pendientes / próximos pasos

1. **Aplicar la migración contra PostgreSQL real** y correr los 7 tests de integración. Es el bloqueo principal.
2. Ejecutar el E2E del frontend contra la API real (`?api=http://localhost:8000/api`), no solo contra el mock.
3. Verificar el flujo completo de venta/comisión con usuarios reales del seed.
4. Revisar si se quiere agregar un snapshot de paquete a la cotización (hoy guarda IDs y la vista pública vuelve a consultar; si un paquete se borra, se avisa en vez de inventar precio).
5. Definir política de retención de leads y clientes; hoy no hay purga automática.
6. Si se despliega en producción: `COOKIE_SECURE=true`, HTTPS, secretos fuera del repo, backups de PostgreSQL y monitoreo del job.
7. Si cambian precios/disponibilidad de las agencias, reextraer y actualizar el CSV; no editar el JSON del mock a mano.

---

## 8. Limitaciones conocidas y gotchas

- **No hay Docker ni `psql` en este workspace.** No se pudo probar el contenedor ni la migración contra una base real.
- **Python 3.9 en Windows**: `greenlet >= 3.1` no tiene wheel y falla al compilar. `requirements.txt` fija `greenlet==3.0.1` para Python < 3.10. En Docker se usa Python 3.12.
- **El mock es estático.** Si se reinicia, vuelve a los JSON; las mutaciones viven en memoria. Para ver cambios en paquetes hay que regenerar el JSON y reiniciar `npm start`.
- **Pedraza**: el `source_url` apunta al listado por código de destino (`BRC`, `MDZ`, `VCP`), porque su API interna se alimenta de esa búsqueda. El producto y el precio quedan identificados en el CSV y en la descripción.
- **Datos legales**: Noche y Día, Pedraza y Meridiano no publican CUIT en las páginas relevadas; se usan placeholders `NO-PUBLICADO-*`. No reemplazarlos por valores inventados.
- **`return_date` y `vigencia_*`** son derivados/metadatos del marketplace; no atribuirlos a la agencia.
- **Logs**: no se registran contraseñas, tokens ni datos personales. Mantener esa regla al agregar endpoints.
- **El workspace no es un repositorio git**; no hay commits. Los cambios están en disco.

---

## 9. Archivos clave para revisar primero

| Tema | Archivo |
| --- | --- |
| Contrato | `contracts/openapi.yaml` |
| Tablas y CHECK de publicación | `backend/app/models.py` |
| Migración | `backend/migrations/versions/0001_initial_schema.py` |
| Auth/roles/aislamiento | `backend/app/api/deps.py` |
| Búsqueda y comparación | `backend/app/api/routers/busqueda.py` |
| Paquetes/publicación/CSV | `backend/app/api/routers/paquetes.py` |
| Ventas/comisiones | `backend/app/api/routers/ventas.py` |
| Seed | `backend/app/seed.py` |
| Dataset | `backend/seeds/paquetes.csv` |
| Job diario | `backend/app/jobs/vencer_paquetes.py` |
| Tests | `backend/tests/` |
| Docker | `backend/docker-compose.yml` |
