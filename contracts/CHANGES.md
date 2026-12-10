# Cambios de contrato necesarios para el frontend

> Este archivo documenta los campos y endpoints que el frontend necesita pero que
> aún no están definidos en el contrato actual (`data/schema.md` del prototipo).
> No se inventan — se anotan para negociar con backend.

## Fecha: 2026-11-28

### 1. Campos nuevos en Paquete (Promoción)

| Campo               | Tipo     | Motivo                                                                 |
|---------------------|----------|------------------------------------------------------------------------|
| `empresa_id`        | string   | Reemplaza `agency_id`. El modelo pasa de "agencia publicada" a "empresa que carga sus paquetes". |
| `tipo_paquete`      | string   | Enum: aventura, playa, crucero, naturaleza, cultural. Para filtro del buscador. |
| `max_pasajeros`     | number   | Filtro por capacidad de pasajeros.                                      |
| `vigencia_desde`    | string   | ISO date. Para que el panel muestre desde cuándo está vigente la oferta. |
| `vigencia_hasta`    | string   | ISO date. Para vigencia y para auto-expirar paquetes.                   |
| `comision_porcentaje` | number | Porcentaje de comisión para el vendedor. Solo visible para vendedores autenticados. |

### 2. Endpoints nuevos

| Método | Ruta                                | Descripción                                              |
|--------|-------------------------------------|----------------------------------------------------------|
| GET    | `/api/health`                       | Health check para detectar si el backend está disponible. |
| POST   | `/api/auth/login`                   | Login. Body: `{ email, contrasena }`. Resp: `{ token, usuario }`. |
| GET    | `/api/paquetes`                     | Búsqueda pública con query params (destino, tipo, mes, etc.). |
| GET    | `/api/paquetes/:id`                 | Detalle de un paquete.                                    |
| GET    | `/api/empresas`                     | Lista de empresas activas (nombre, logo, website).        |
| GET    | `/api/empresas/:id`                 | Detalle de una empresa.                                   |
| GET    | `/api/empresa/paquetes`             | Lista de paquetes de la empresa logueada. Requiere auth.  |
| POST   | `/api/empresa/paquetes`             | Crear paquete. Requiere auth (empresa).                   |
| PUT    | `/api/empresa/paquetes/:id`         | Editar paquete. Requiere auth (empresa, dueño).           |
| DELETE | `/api/empresa/paquetes/:id`         | Eliminar paquete. Requiere auth.                          |
| POST   | `/api/empresa/paquetes/importar-csv`| Importar CSV de paquetes. Multipart form.                 |
| POST   | `/api/empresa/paquetes/:id/validar-venta` | Registrar venta validada.                            |
| POST   | `/api/cotizaciones`                 | Crear cotización. Requiere auth (vendedor).               |
| GET    | `/api/cotizaciones`                 | Listar cotizaciones del vendedor logueado.                |
| GET    | `/api/cotizaciones/:id`             | Detalle cotización (autenticado).                         |
| GET    | `/api/cotizaciones/:id/publica`     | Vista pública de cotización (sin auth, solo lectura).     |
| POST   | `/api/leads`                        | Enviar lead/contacto.                                     |

### 3. Modelo de Usuario

```json
{
  "id": "string",
  "email": "string",
  "nombre": "string",
  "rol": "vendedor | empresa",
  "empresa_id": "string (referencia a empresa)"
}
```

### 4. Modelo de Cotización

```json
{
  "id": "string",
  "vendedor_id": "string",
  "cliente_nombre": "string (obligatorio)",
  "cliente_email": "string",
  "cliente_telefono": "string",
  "paquetes": ["string (IDs de paquetes)"],
  "notas": "string",
  "total_estimado": "number",
  "moneda": "string",
  "estado": "borrador | enviada",
  "link": "string (URL pública)",
  "created_at": "string ISO8601"
}
```

### 5. Notas

- El campo `agency_id` del prototipo pasa a ser `empresa_id`. La migración es responsabilidad del backend.
- El frontend espera que el backend filtre paquetes por `empresa_id` del token para que un usuario de empresa X nunca vea datos de empresa Y.
- La cotización pública no requiere autenticación pero solo muestra datos, no permite editar.
- La importación CSV espera un `Content-Type: multipart/form-data` con campo `archivo`.

---

## Fecha: 2026-11-28 (agregado tras la implementación del frontend)

> Se mantienen las secciones anteriores. Esto complementa el contrato con los detalles
> que el frontend ya consume (implementados en el mock `frontend/mocks/servidor.mjs`).

### 6. Query params exactos de `GET /api/paquetes`

| Parámetro | Tipo | Uso |
| --- | --- | --- |
| `destino` | string | Búsqueda textual sobre el destino. |
| `fecha_desde` / `fecha_hasta` | ISO date | Filtra por fecha de salida (o mes/año si no hay día). |
| `pasajeros` | number | Requiere `max_pasajeros >= pasajeros` (o sin límite). |
| `presupuesto_max` | number | `price <= presupuesto_max`. |
| `tipo_paquete` | string | Igualdad exacta (aventura, playa, crucero, naturaleza, cultural). |
| `empresa_id` | string | **Filtro público opcional**, nunca autorización. |
| `moneda` | string | Código ISO (comparación case-insensitive). |
| `transporte` | string | Búsqueda textual. |
| `orden` | enum | `fecha_salida` (default), `precio_asc`, `precio_desc`, `duracion`, `actualizacion`. |

Los parámetros vacíos se omiten. La respuesta es una **lista** de paquetes, no un objeto
paginated. Si se quiere paginación, coordinar el shape antes de activarla en el front.

### 7. Formato de errores de validación (422)

```json
{
  "mensaje": "Faltan campos obligatorios.",
  "campos_faltantes": [
    { "campo": "cliente_nombre", "etiqueta": "Nombre del cliente" }
  ]
}
```

El frontend lee `mensaje` y `campos_faltantes` y **no publica** si la lista no está vacía.
Obligatorios por operación:

- **Paquete** (14): `name`, `destination`, `tipo_paquete`, `departure_date`, `duration_days`,
  `price`, `currency`, `vigencia_desde`, `vigencia_hasta`, `availability`,
  `services_included`, `cancellation_conditions`, `comision_porcentaje`, `status`.
- **Cotización**: `cliente_nombre`, `estado`, al menos un id en `paquetes`.
- **Lead**: `nombre`, `email`, `mensaje`.
- **Venta**: `cliente_nombre`, `monto`, `moneda` (más `paquete_id` en la URL).

### 8. Sesión / CORS

- Implementado: `POST /auth/login` → `{ token, usuario }`; el front envía
  `Authorization: Bearer <token>`.
- Preferencia si el backend lo permite: **cookie httpOnly** (`credentials: 'include'`) para no
  exponer el token a JS. El cambio queda aislado en `js/api.js`, sin tocar pantallas.
- Requerir CORS para el origen `http://localhost:4173` si la API está en otro puerto, con
  `Authorization` y `Content-Type` en `Access-Control-Allow-Headers`.

### 9. Cotización pública (whitelist)

`GET /api/cotizaciones/:id/publica` debe ser **sin auth**, solo lectura y devolver únicamente:

`id`, `cliente_nombre`, `paquetes`, `notas`, `total_estimado`, `moneda`, `estado`, `link`,
`created_at`.

**No incluir**: `vendedor_id`, `cliente_email`, `cliente_telefono`, `comision_porcentaje`
ni ningún dato del panel interno. El front ya oculta el `vendedor_id` aunque venga.

### 10. Snapshot de paquetes en la cotización (a decidir)

Hoy el front guarda **ids** (`paquetes: ["paq-…"]`) y la vista pública vuelve a pedir cada
paquete. Si un paquete se elimina o se despublica, se muestra un aviso ("ya no está
disponible") en lugar de inventar un precio.
**Pregunta para backend:** ¿la cotización debe guardar un *snapshot* (nombre, precio, moneda,
vigencia al momento de guardar)? De ser así, definir el shape de `paquetes` como objetos y el
endpoint público dejaría de necesitar `GET /paquetes/:id`.

### 11. Validación de venta

`POST /api/empresa/paquetes/:id/validar-venta`, body:

```json
{ "cliente_nombre": "…", "cliente_email": "…", "monto": "…", "moneda": "ARS" }
```

El servidor debe verificar, además de los obligatorios:
- que el paquete pertenezca a la empresa del token;
- que `status === 'active'`;
- que `vigencia_desde <= hoy <= vigencia_hasta`.

Respuesta esperada: `{ validada: true, id, paquete_id, empresa_id, cliente_nombre, monto, moneda, fecha }`.

### 12. Reglas de propiedad (aislamiento de empresa/vendedor)

- `empresa_id` y `vendedor_id` **se derivan del token**, nunca del body/query para autorizar.
- `GET /empresa/paquetes`, `POST /empresa/paquetes` → solo la empresa del token.
- `PUT`/`DELETE /empresa/paquetes/:id` y `validar-venta` sobre paquete ajeno → **404**.
- `GET /cotizaciones` y `GET /cotizaciones/:id` → solo las del vendedor del token.
- Importación CSV asigna `empresa_id` del token a **todas** las filas, ignorando esa columna
  si viniera en el archivo.

