# Frontend — Destinos y Viajes (MVP)

Prototipo **vanilla JS** (HTML + CSS + módulos ES) que consume **únicamente la API** a través de `js/api.js`.
No tiene datos de negocio hardcodeados, no usa `localStorage` y no cambia de framework.

El mock incluye **12 ofertas reales** publicadas por Noche y Día, Pedraza, Meridiano y Oeste para
Bariloche, Mendoza y Villa Carlos Paz. Cada oferta conserva su `source_url`; el CSV canónico vive
en `backend/seeds/paquetes.csv` y el JSON se regenera con `python backend/seeds/export_mock.py`.

## Arrancar en local (con el mock incluido)

Requiere **Node.js 18+** (usa `node --version`).

```powershell
cd frontend
npm start
```

Abrir: **http://localhost:4173/index.html**

El servidor (`mocks/servidor.mjs`) hace dos cosas:

1. Sirve los archivos del frontend por HTTP (necesario para que los módulos ES funcionen).
2. Expone la API REST en `http://localhost:4173/api`, leyendo los JSON de `mocks/`.

> **Importante:** no abras los `.html` con doble clic (`file://`). Los módulos ES y el `fetch` requieren HTTP.

### Usuarios de prueba del mock

| Usuario | Password | Rol | Empresa |
| --- | --- | --- | --- |
| `vendedor@destinosyviajes.com` | cualquiera (≥ 6 caracteres) | `vendedor` | Noche y Día (`emp-noche-y-dia`) |
| `admin@nocheydia.com` | cualquiera (≥ 6 caracteres) | `empresa` | Noche y Día (`emp-noche-y-dia`) |
| `admin@meridiano.com` | cualquiera (≥ 6 caracteres) | `empresa` | Meridiano (`emp-meridiano`) |
| `admin@pedraza.com` | cualquiera (≥ 6 caracteres) | `empresa` | Pedraza (`emp-pedraza`) |
| `admin@oeste.com` | cualquiera (≥ 6 caracteres) | `empresa` | Oeste (`emp-oeste`) |

El mock no valida el contenido de la contraseña, solo que tenga al menos 6 caracteres.
El token se devuelve en la respuesta de login; el frontend lo guarda solo en `sessionStorage`
(bajo `dyv_token`) y lo envía como `Authorization: Bearer <token>`.

**Las mutaciones del mock viven solo en memoria.** Para volver al estado inicial, detener el
servidor (`Ctrl+C`) y ejecutar `npm start` otra vez.

## Conectar una API real

El frontend elige la base de la API en este orden:

1. Query string: `?api=http://localhost:8090/api`
2. `sessionStorage['dyv_api_base']` (se guarda cuando usas `?api=`)
3. `window.API_BASE_URL` (si se define antes de cargar los scripts)
4. `/api` (por defecto, el mock)

Ejemplos:

```text
http://localhost:4173/index.html?api=http://localhost:8090/api
http://localhost:4173/panel.html?api=https://tu-servidor.com/api
```

**No hace falta cambiar ni una línea de JS ni de HTML**: la misma UI funciona contra el mock
o contra la API real. `js/api.js` es el único sitio donde se llama a `fetch`; normaliza las
respuestas, gestiona el token y lanza `ApiError` con `status`, `mensaje` y `campos_faltantes`.

Si la API real corre en otro puerto, habilitar CORS para el origen `http://localhost:4173`.
Si la API real usa cookie httpOnly en lugar de Bearer, ver el apartado "Contrato" en `HANDOFF.md`.

## Pantallas del MVP

| Archivo | Qué hace |
| --- | --- |
| `index.html` | Buscador con filtros, resultados, detalle (modal) y formulario de lead/consulta. |
| `comparador.html` | Compara entre **2 y 3** paquetes (selector con límite duro de 3). Recibe `?ids=...` o `?destino=...` para comparar automáticamente las agencias de un destino. |
| `cotizacion.html` | Arma una cotización con hasta 3 paquetes, calcula el total con la API y la guarda. |
| `cotizacion-publica.html` | Vista **solo lectura** de una cotización por `?id=...`; no expone email/teléfono ni vendedor. |
| `login.html` | Ingreso de vendedor/empresa; solo guarda token y usuario en sesión. |
| `panel.html` | Panel de la empresa: paquetes propios, alta rápida, importación CSV y validación de ventas. |
| `404.html` | Página de error. |

## Flujo recomendo para probar de punta a punta

1. `index.html` → buscar (sin filtros hay 12 resultados) → filtrar por destino, fecha, precio y/o categoría.
   Al buscar un destino con ofertas de varias agencias (por ejemplo `Bariloche`), aparece el botón
   **Comparar agencias en …** y cada tarjeta tiene su acceso **Comparar precios**.
2. Abrir el detalle de un paquete (modal con galería, incluye/excluye, cancelación, vigencia y empresa).
3. Enviar la consulta/lead (si faltan campos, el formulario marca qué falta y **no publica**).
4. Tildar hasta 3 paquetes → **Comparar** → `comparador.html?ids=...` (un 4º id es descartado),
   o usar **Comparar precios** para abrir `comparador.html?destino=...` con las ofertas ya ordenadas por precio.
5. Desde el comparador o el buscador → **Cotizar** → `cotizacion.html?ids=...`.
6. Completar los datos del cliente → **Calcular cotización** (total desde la API) → **Guardar cotización**.
7. Copiar el link público y abrirlo en otra pestaña: `cotizacion-publica.html?id=...` (solo lectura).
8. `login.html` → entrar como `admin@nocheydia.com` → `panel.html`: ver 3 paquetes propios
   (cada agencia tiene 3). Para validar una venta vigente hoy, entrá como
   `admin@nocheydia.com` y elegí `paq-noche-brc-3847` (salida 2027-01-22): la respuesta trae
   un `ven-...`. La importación se prueba con `mocks/ejemplo-paquetes.csv`.

## Plantilla CSV de importación

Ver **`mocks/ejemplo-paquetes.csv`**. Es una fila real de Noche y Día, no un paquete inventado.
Cabecera (una fila por paquete):

```csv
name,destination,tipo_paquete,departure_date,return_date,duration_days,duration_nights,price,currency,price_basis,availability,services_included,services_not_included,cancellation_conditions,vigencia_desde,vigencia_hasta,habilitacion_numero,source_url,comision_porcentaje,status
```

- `name`, `destination`: texto libre; `destination` se usa para comparar agencias.
- `tipo_paquete`: `aventura`, `playa`, `crucero`, `naturaleza` o `cultural`.
- `currency`: código ISO (`ARS`, `USD`, …). El front no inventa el símbolo.
- `status`: `active` para publicado (lo que ve el buscador) u otro valor para borrador.
- Fechas: `YYYY-MM-DD`. `return_date` es obligatoria para publicar.
- `source_url`: URL real de la oferta o del listado de origen. No completar con una URL inventada.
- `habilitacion_numero`: número de habilitación publicado por la agencia o placeholder explícito.
- Columnas opcionales habituales: `region`, `country`, `transport`, `hotel`, `meals`,
  `accommodation_type`, `departure_place`, `max_pasajeros`, `image`, `images`,
  `featured`, `discount_verified`.
- El `empresa_id` **no se importa**: la API lo toma del usuario autenticado.

El panel muestra cuántas filas se importaron y, para las que fallaron, el número de fila y los
campos faltantes. Si falta algún obligatorio, la API responde `422` con `campos_faltantes`
y el frontend marca los campos con `aria-invalid` en el formulario manual.

## Estructura

```text
frontend/
├── index.html, comparador.html, cotizacion.html, cotizacion-publica.html,
│   login.html, panel.html, 404.html
├── css/
│   ├── estilo.css        # base, tokens, layout mobile first, foco visible
│   ├── componentes.css   # botones, chips, tarjetas, tablas, estados, modal
│   └── buscador.css      # buscador y resultados
├── js/
│   ├── api.js            # ÚNICO cliente HTTP + sesión + normalización
│   ├── utils.js          # formato desde la API, estados, validación, shell/nav
│   ├── buscador.js       # búsqueda, filtros, detalle y lead
│   ├── comparador.js     # comparador ≤ 3
│   ├── cotizacion.js     # armado y guardado de cotizaciones
│   ├── cotizacion-publica.js
│   ├── panel.js          # alta, CSV y validación de ventas
│   ├── login.js
│   └── 404.js
├── mocks/
│   ├── servidor.mjs      # servidor HTTP + API en memoria
│   ├── paquetes.json, destinos.json, categorias.json, clientes.json,
│   ├── cotizaciones.json, ventas.json, usuarios.json, ...
│   └── ejemplo-paquetes.csv
├── package.json
├── HANDOFF.md
└── README.md             # este archivo
```

## Accesibilidad y mobile

- Layout **mobile first** con `@media (min-width: 720px)` / `(min-width: 1024px)`.
- Foco visible en todos los interactivos (`:focus-visible` con outline de 3 px).
- Navegación por teclado en el modal (Escape cierra, el foco vuelve al botón que lo abrió).
- `aria-live` para estados de carga/error/vacío; `aria-invalid` en campos con error.
- Contraste de texto sobre fondos claros ≥ 4.5:1 (paleta en `css/estilo.css`).

## Decisiones de diseño (resumen)

- **Sin framework**: se conserva el stack del prototipo. No hubo que proponer migración.
- **Sin `localStorage`**: ni precios, ni paquetes, ni cotizaciones se guardan en el navegador.
  `sessionStorage` solo conserva token/usuario/base de la API; se borra al cerrar la pestaña.
- **Identidad del servidor**: el front **no envía** `empresa_id` ni `vendedor_id` para decidir
  permisos; el mock los deriva del token. La API real debe hacer lo mismo (ver `HANDOFF.md`).
- **Comparador y cotizaciones por URL**: `?ids=1,2,3`, `?destino=...` / `?id=...` en vez de almacenamiento local.
- **Todo desde la API**: precios, moneda, disponibilidad, comisión, vigencia, condiciones e
  incluye/excluye llegan en el JSON; el front solo los formatea.
