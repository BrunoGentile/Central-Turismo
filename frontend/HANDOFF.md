# HANDOFF — Frontend MVP (Destinos y Viajes)

Estado: **2026-12-10**. Frontend vanilla JS listo para consumir API. Incluye mock HTTP local
para desarrollo y el backend FastAPI multi-tenant ya está en `backend/`. No se cambió el stack
a framework. El mock fue reemplazado por 12 ofertas reales de cuatro agencias.

---

## 1. Qué se entregó

| Entregable | Ubicación |
| --- | --- |
| 7 pantallas del MVP | `frontend/index.html`, `comparador.html`, `cotizacion.html`, `cotizacion-publica.html`, `login.html`, `panel.html`, `404.html` |
| Único cliente API | `frontend/js/api.js` (todo el `fetch` del proyecto está ahí) |
| Helpers UI / validación | `frontend/js/utils.js` |
| Lógica por pantalla | `frontend/js/buscador.js`, `comparador.js`, `cotizacion.js`, `cotizacion-publica.js`, `panel.js`, `login.js`, `404.js` |
| Estilos mobile first | `frontend/css/estilo.css`, `componentes.css`, `buscador.css` |
| Servidor + datos mock | `frontend/mocks/servidor.mjs`, `mocks/*.json`, `mocks/ejemplo-paquetes.csv` |
| Instrucciones | `frontend/README.md` |
| Necesidades de contrato | `contracts/CHANGES.md` (sección nueva del 2026-11-28) |

Funcionalidades conservadas del prototipo: buscador con filtros, comparador de hasta 3,
modal de detalle, formulario de lead/consulta. Agregadas: cotización + cartera, link público,
login, panel de empresa (alta, CSV, validación de ventas), estados de carga/vacío/error.

Dataset del mock: **12 ofertas reales**, 4 agencias (Noche y Día, Pedraza, Meridiano y Oeste)
en 3 destinos (Bariloche, Mendoza y Villa Carlos Paz). El CSV canónico es
`backend/seeds/paquetes.csv`; `mocks/paquetes.json` se genera con
`python backend/seeds/export_mock.py` y **no se edita a mano**.

---

## 2. Supuestos

1. **El backend expone REST bajo `/api`.** Si está en otro origen, se apunta con
   `?api=http://host:puerto/api`; no hay que tocar código.
2. **Autenticación con Bearer token** devuelto por `POST /auth/login`. El mock usa token en
   memoria. Si la API real prefiere cookie httpOnly, ver §7.
3. **La identidad la decide el servidor.** El front nunca manda `empresa_id` ni
   `vendedor_id` para autorizar. El token resuelve usuario, rol y empresa.
4. **Solo paquetes `active`** son públicos. El panel ve todos los de su empresa (incluye
   borradores). El mock lo hace así; la API real debe replicarlo.
5. **Moneda y formato**: `currency`/`moneda` llega desde la API como código ISO. El front
   usa `Intl.NumberFormat` con ese código. No hay símbolos ni precios fijos en el código.
6. **Vigencia**: `vigencia_desde`/`vigencia_hasta` (ISO `YYYY-MM-DD`). El front muestra el
   estado derivado; la API es la que decide si se puede publicar/validar una venta.
7. **Sin localStorage de datos de negocio.** Se eliminó todo uso de `localStorage`. La
   selección del comparador y de cotizaciones viaja por query string (`?ids=`, `?destino=`, `?id=`).
8. **Sin framework.** Se conservó HTML/CSS/JS modules para no encarecer la migración. Si más
   adelante se quiere pasar a React/Vue/Svelte, hay que evaluar costo/riesgo por separado y
   aprobarlo antes; no estaba dentro de este alcance.

---

## 3. Modelo de sesión

| Dato | Dónde vive | Observaciones |
| --- | --- | --- |
| `dyv_token` | `sessionStorage` | Solo el token. Se envía como `Authorization: Bearer …`. |
| `dyv_usuario` | `sessionStorage` | Normalizado: `{ id, email, nombre, rol, empresaId }`. Solo para pintar UI; **no autoriza**. |
| `dyv_api_base` | `sessionStorage` | Se graba cuando se usa `?api=…` para no perder la base al navegar. |
| `dyv_empresa` / `dyv_vendedor` | **No existen** | El front no guarda ni envía estas decisiones de propiedad. |

- `sessionStorage` se borra al cerrar la pestaña. No persiste información entre sesiones.
- `api.logout()` limpia token y usuario.
- `urlConBase()` propaga `?api=` por los links internos (comparador, cotización, panel, etc.).
- Si la API real usa cookie httpOnly, el front puede seguir guardando el usuario para la UI,
  pero `request()` debe pasar `credentials: 'include'` y dejar de enviar `Authorization`.
  Ese cambio se aísla en `api.js` (una sola función `request`), sin tocar las pantallas.

---

## 4. Mapeo mock → API real

El mock (`frontend/mocks/servidor.mjs`) implementa **exactamente** los endpoints de
`contracts/CHANGES.md`:

| Método | Ruta (base `/api`) | Uso en el front |
| --- | --- | --- |
| GET | `/health` | `verificarSalud()` (opcional) |
| POST | `/auth/login` | Body `{ email, contrasena }`; resp `{ token, usuario }` |
| GET | `/paquetes?<filtros>` | Búsqueda pública |
| GET | `/paquetes/:id` | Detalle / modal |
| GET | `/empresas`, `/empresas/:id` | Datos de empresa del modal |
| GET | `/empresa/paquetes` | Panel (solo empresa del token) |
| POST | `/empresa/paquetes` | Alta rápida |
| PUT / DELETE | `/empresa/paquetes/:id` | Edición / baja (con control de dueño) |
| POST | `/empresa/paquetes/importar-csv` | `multipart/form-data`, campo `archivo` |
| POST | `/empresa/paquetes/:id/validar-venta` | Registro de venta |
| POST | `/cotizaciones` | Guardar cotización (vendedor autenticado) |
| GET | `/cotizaciones` | Cartera del vendedor |
| GET | `/cotizaciones/:id` | Detalle autenticado |
| GET | `/cotizaciones/:id/publica` | Vista pública, sin auth, solo lectura |
| POST | `/leads` | Consulta desde el buscador |

### Query params que el front envía a `GET /paquetes`

`destino`, `fecha_desde`, `fecha_hasta`, `pasajeros`, `presupuesto_max`, `tipo_paquete`,
`empresa_id`, `moneda`, `transporte`, `orden` (`fecha_salida` por defecto; también
`precio_asc`, `precio_desc`, `duracion`, `actualizacion`).
Los parámetros vacíos se omiten. `empresa_id` es un **filtro público opcional**, nunca un
mecanismo de permisos. `destino` no distingue mayúsculas ni acentos y también busca en el
nombre, la región y la descripción del paquete, para que “Cataratas” o “Iguazu” encuentren
las ofertas de Puerto Iguazú.

### Cuerpos que envía el front

```jsonc
// POST /auth/login
{ "email": "…", "contrasena": "…" }

// POST /leads
{ "nombre": "…", "email": "…", "mensaje": "…", "paquete_id": "…" }

// POST /cotizaciones
{
  "cliente_nombre": "…",
  "cliente_email": "…",
  "cliente_telefono": "…",
  "paquetes": ["paq-…", "paq-…"],
  "notas": "…",
  "total_estimado": 560000,
  "moneda": "ARS",
  "estado": "enviada"
}

// POST /empresa/paquetes/:id/validar-venta
{
  "cliente_nombre": "…",
  "cliente_email": "…",
  "monto": "…",
  "moneda": "…"
}

// POST /empresa/paquetes  (campos del formulario; los mismos que el CSV)
{
  "name": "…", "destination": "…", "tipo_paquete": "…",
  "departure_date": "YYYY-MM-DD", "duration_days": 8, "price": 123, "currency": "ARS",
  "vigencia_desde": "YYYY-MM-DD", "vigencia_hasta": "YYYY-MM-DD",
  "availability": "…", "services_included": "…", "cancellation_conditions": "…",
  "comision_porcentaje": 10, "status": "active"
}
```

La respuesta de error esperada es:

```json
{
  "mensaje": "Faltan campos obligatorios.",
  "campos_faltantes": [
    { "campo": "cliente_nombre", "etiqueta": "Nombre del cliente" }
  ]
}
```

`ApiError` expone `status`, `mensaje`, `camposFaltantes` y `detalle`. La UI marca los campos
con `aria-invalid` y enumera las etiquetas; **si falta algo, no se publica**.

---

## 5. Validaciones (cliente + servidor)

El front valida primero para dar feedback inmediato, pero **no reemplaza** la validación del
backend. El servidor debe volver a validar y responder `422` con `campos_faltantes`.

| Acción | Obligatorios |
| --- | --- |
| Publicar/editar paquete | `name`, `destination`, `tipo_paquete`, `departure_date`, `duration_days`, `price`, `currency`, `vigencia_desde`, `vigencia_hasta`, `availability`, `services_included`, `cancellation_conditions`, `comision_porcentaje`, `status` (14 campos) |
| Guardar cotización | `cliente_nombre`, `estado`, al menos un paquete (`paquetes`) |
| Enviar lead | `nombre`, `email`, `mensaje` |
| Validar venta | `paquete_id` (en la URL), `cliente_nombre`, `monto`, `moneda`. Además: paquete publicado y vigente hoy. |
| Importar CSV | Misma lista que publicar paquete, por fila. El mock devuelve `{ importados, errores: [{ fila, campos_faltantes }] }`. |

Reglas de propiedad que el back debe garantizar (el front confía en el token):

- `GET /empresa/paquetes` devuelve **solo** `empresa_id == usuario.empresa_id`.
- `PUT`/`DELETE` sobre un paquete de otra empresa → **404** (no 403, para no filtrar existencia).
- `validar-venta` sobre paquete ajeno → **404**.
- `GET /cotizaciones` y `GET /cotizaciones/:id` filtran por `vendedor_id` del token.
- `GET /cotizaciones/:id/publica` no incluye `vendedor_id`, `cliente_email`, `cliente_telefono`
  ni comisión. El front además borra `vendedorId` en `obtenerCotizacionPublica()`.

---

## 6. Normalización y límites

- `normalizarPaquete()`, `normalizarEmpresa()`, `normalizarCotizacion()` en `api.js` aceptan
  tanto `snake_case` del mock como variantes `camelCase`/alias (`agency_id` → `empresa_id`,
  `destination` → `destino`, `price` → `precio`, etc.). La UI siempre ve el mismo shape.
- `mes_salida`/`anio_salida` se derivan de `departure_date` si no vienen.
- Listas (`incluye`, `excluye`, `itinerario`, `imagenes`) se normalizan desde array o texto.
- **Comparador máximo 3**: el selector deshabilita las opciones ya elegidas y `idsDeURL()`
  hace `.slice(0, 3)`. Un 4º id en la URL se descarta sin romper la pantalla.
- **Cotización máximo 3** paquetes por el mismo criterio.
- Todos los textos del DOM se escapan con `escaparHTML()`/`multilinea()` antes de insertar.
- Estados: `mostrarEstado(contenedor, 'loading'|'error'|'empty'|'info', …)` con `aria-live`;
  los errores ofrecen botón **Reintentar** cuando aplica.

---

## 7. Estado de la integración con backend

El contrato ya está implementado en `contracts/openapi.yaml` y en `backend/`. Puntos cerrados:

1. `GET /paquetes` acepta `destino`, fechas, pasajeros, presupuesto, tipo, empresa, moneda,
   transporte y `orden` (`fecha_salida`, `precio_asc`, `precio_desc`, `duracion`, `actualizacion`).
2. El error `422` conserva `campos_faltantes: [{ campo, etiqueta }]`.
3. El login devuelve `token` Bearer; el frontend ya lo envía en `Authorization`.
4. CORS está configurado por `CORS_ORIGINS` (por defecto incluye `http://localhost:4173`).
5. `GET /cotizaciones/:id/publica` no expone email, teléfono, vendedor ni comisión.
6. La cotización guarda **ids** de paquetes y la vista pública vuelve a consultar la oferta.
   Si un paquete ya no existe, se muestra un aviso en vez de inventar precio.
7. `POST /empresa/paquetes/{id}/validar-venta` sigue disponible como atajo legacy, además de
   `POST /empresas/me/ventas/{id}/validar`.
8. `empresa_id`/`vendedor_id` **nunca** se toman del body para autorizar; salen del JWT.

Pendiente real: ejecutar el E2E contra PostgreSQL y la API levantada, porque en el entorno de
entrega no había Docker ni `psql`. Ver `HANDOFF.md` de la raíz.

---

## 8. Cómo verificar contra API real

El backend ya está en `backend/` (ver `README.md` raíz para migración y seed). Levantar la API en
`http://localhost:8000` y luego:

```powershell
cd frontend
npm start
```

Abrir `http://localhost:4173/index.html?api=http://localhost:8090/api` y repetir el flujo:

1. Buscar → filtrar → abrir modal → enviar lead.
2. Buscar un destino con varias agencias → **Comparar precios** → comparar 3 paquetes → cotizar → guardar → abrir link público.
3. Login de vendedor → cartera con la cotización creada.
4. Login de empresa → panel con paquetes propios → alta → CSV → validar venta.
5. Probar en celular (viewport ~390 px) y con teclado (Tab / Escape).

Sin `?api=` se usa el mock, que ya pasó ese flujo completo. **Falta ejecutar el E2E contra el
backend real**, que aún no está disponible en este workspace.

---

## 9. Notas finales

- El mock guarda mutaciones **solo en memoria**; reiniciar `npm start` restaura los JSON.
- El backend multi-tenant está en `backend/`; el contrato canónico es `contracts/openapi.yaml`.
- `mocks/paquetes.json` ya no tiene paquetes inventados: se genera desde el CSV real con
  `python backend/seeds/export_mock.py` y conserva `source_url` por oferta.
- En este entorno no se pudo ejecutar el E2E contra PostgreSQL/API real por falta de Docker y
  `psql`; el mock sí quedó validado con 4 agencias por destino.
