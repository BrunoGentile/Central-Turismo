/**
 * Servidor de desarrollo: sirve el frontend y una API mock en /api.
 * Los datos iniciales salen de los JSON de esta carpeta. Las mutaciones
 * viven en memoria (se reinician al detener el proceso).
 * No usa localStorage ni dependencias externas.
 */
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { randomUUID } from 'node:crypto';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const FRONTEND = path.resolve(__dirname, '..');
const PUERTO = Number(process.env.PUERTO || 4173);

const CAMPOS_PAQUETE = [
  { campo: 'name', etiqueta: 'Nombre del paquete' },
  { campo: 'destination', etiqueta: 'Destino' },
  { campo: 'tipo_paquete', etiqueta: 'Tipo de paquete' },
  { campo: 'departure_date', etiqueta: 'Fecha de salida' },
  { campo: 'duration_days', etiqueta: 'Duración (días)' },
  { campo: 'price', etiqueta: 'Precio' },
  { campo: 'currency', etiqueta: 'Moneda' },
  { campo: 'vigencia_desde', etiqueta: 'Vigencia desde' },
  { campo: 'vigencia_hasta', etiqueta: 'Vigencia hasta' },
  { campo: 'availability', etiqueta: 'Disponibilidad' },
  { campo: 'services_included', etiqueta: 'Servicios incluidos' },
  { campo: 'cancellation_conditions', etiqueta: 'Condiciones de cancelación' },
  { campo: 'comision_porcentaje', etiqueta: 'Comisión (%)' },
  { campo: 'status', etiqueta: 'Estado' }
];
const CAMPOS_NUMERICOS = [
  'departure_month', 'departure_year', 'duration_days', 'duration_nights',
  'price', 'max_pasajeros', 'comision_porcentaje'
];

let paquetes = [];
let empresas = [];
let usuarios = [];
let cotizaciones = [];
let leads = [];
let ventas = [];
const tokens = new Map();

async function cargar(nombre) {
  const ruta = path.join(__dirname, nombre);
  return JSON.parse(await fs.readFile(ruta, 'utf8'));
}

await (async () => {
  [paquetes, empresas, usuarios, cotizaciones] = await Promise.all([
    cargar('paquetes.json'), cargar('empresas.json'), cargar('usuarios.json'), cargar('cotizaciones.json')
  ]);
})();

// ─── helpers ──────────────────────────────────────────────────
function json(res, estado, datos) {
  const cuerpo = JSON.stringify(datos ?? {});
  res.writeHead(estado, {
    'Content-Type': 'application/json; charset=utf-8',
    'Content-Length': Buffer.byteLength(cuerpo),
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Headers': 'Content-Type, Authorization',
    'Access-Control-Allow-Methods': 'GET, POST, PUT, DELETE, OPTIONS',
    'Cache-Control': 'no-store'
  });
  res.end(cuerpo);
}

function error(res, estado, mensaje, camposFaltantes = [], detalle = undefined) {
  json(res, estado, { mensaje, campos_faltantes: camposFaltantes, ...(detalle ? { detalle } : {}) });
}

async function leerBuffer(req, limite = 4 * 1024 * 1024) {
  const partes = [];
  let total = 0;
  for await (const parte of req) {
    total += parte.length;
    if (total > limite) throw new Error('Archivo demasiado grande');
    partes.push(parte);
  }
  return Buffer.concat(partes);
}

async function leerJSON(req) {
  const buf = await leerBuffer(req, 1024 * 1024);
  if (!buf.length) return {};
  try { return JSON.parse(buf.toString('utf8')); } catch (_) { throw new Error('JSON inválido'); }
}

async function leerMultipart(req, boundary) {
  const buf = await leerBuffer(req);
  const delimitador = Buffer.from(`--${boundary}`);
  const partes = [];
  let inicio = buf.indexOf(delimitador);
  while (inicio !== -1) {
    const siguiente = buf.indexOf(delimitador, inicio + delimitador.length);
    if (siguiente === -1) break;
    let bloque = buf.subarray(inicio + delimitador.length, siguiente);
    if (bloque.subarray(0, 2).toString() === '\r\n') bloque = bloque.subarray(2);
    if (bloque.subarray(-2).toString() === '\r\n') bloque = bloque.subarray(0, -2);
    if (bloque.toString().startsWith('--')) break;
    partes.push(bloque);
    inicio = siguiente;
  }

  for (const parte of partes) {
    const corte = parte.indexOf('\r\n\r\n');
    if (corte === -1) continue;
    const cabeceras = parte.subarray(0, corte).toString();
    if (!/name="archivo"/i.test(cabeceras)) continue;
    const nombreMatch = cabeceras.match(/filename="([^"]*)"/i);
    return {
      nombre: nombreMatch ? nombreMatch[1] : 'importado.csv',
      contenido: parte.subarray(corte + 4).toString('utf8')
    };
  }
  throw new Error('No se encontró el campo archivo');
}

function usuarioDe(req) {
  const cabecera = String(req.headers.authorization || '');
  const token = cabecera.replace(/^Bearer\s+/i, '').trim();
  const id = tokens.get(token);
  return id ? usuarios.find((u) => u.id === id) || null : null;
}

function requiereAuth(req, res, roles) {
  const usuario = usuarioDe(req);
  if (!usuario) {
    error(res, 401, 'Necesitás iniciar sesión para continuar.');
    return null;
  }
  if (roles && !roles.includes(usuario.rol)) {
    error(res, 403, 'Tu usuario no tiene permiso para esta acción.');
    return null;
  }
  return usuario;
}

function validarPaquete(datos) {
  return CAMPOS_PAQUETE.filter(({ campo }) => {
    const v = datos?.[campo];
    return v === undefined || v === null || String(v).trim() === '';
  });
}

function normalizarValores(datos) {
  const salida = { ...datos };
  CAMPOS_NUMERICOS.forEach((campo) => {
    if (salida[campo] !== '' && salida[campo] != null) {
      const n = Number(salida[campo]);
      salida[campo] = Number.isFinite(n) ? n : salida[campo];
    }
  });
  ['featured', 'discount_verified'].forEach((campo) => {
    if (salida[campo] !== undefined) salida[campo] = ['true', '1', true, 'sí', 'si'].includes(String(salida[campo]).toLowerCase());
  });
  return salida;
}

function fechaSalida(p) {
  if (p.departure_date) return p.departure_date;
  const mes = String(p.departure_month || '').padStart(2, '0');
  return p.departure_year && mes ? `${p.departure_year}-${mes}-01` : '';
}

function sinAcentos(valor) {
  return String(valor || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();
}

function paquetePublico(p) {
  const { comision_porcentaje, ...publico } = p;
  return publico;
}

function hoy() { return new Date().toISOString().slice(0, 10); }

// ─── CSV ──────────────────────────────────────────────────────
function parsearCSV(texto) {
  const filas = [];
  let fila = [];
  let celda = '';
  let entreComillas = false;
  const limpio = texto.replace(/^\uFEFF/, '');
  for (let i = 0; i < limpio.length; i++) {
    const ch = limpio[i];
    if (entreComillas) {
      if (ch === '"' && limpio[i + 1] === '"') { celda += '"'; i++; }
      else if (ch === '"') entreComillas = false;
      else celda += ch;
    } else if (ch === '"') entreComillas = true;
    else if (ch === ',') { fila.push(celda); celda = ''; }
    else if (ch === '\n') { fila.push(celda.replace(/\r$/, '')); filas.push(fila); fila = []; celda = ''; }
    else celda += ch;
  }
  if (celda || fila.length) { fila.push(celda.replace(/\r$/, '')); filas.push(fila); }
  const encabezados = (filas.shift() || []).map((h) => h.trim().toLowerCase());
  return filas.filter((f) => f.some((c) => String(c).trim())).map((fila, idx) => {
    const obj = { _fila: idx + 2 };
    encabezados.forEach((h, j) => { if (h) obj[h] = (fila[j] || '').trim(); });
    return obj;
  });
}

// ─── rutas API ────────────────────────────────────────────────
async function api(req, res, url) {
  const ruta = url.pathname.replace(/^\/api/, '') || '/';
  const metodo = req.method;

  if (ruta === '/health' && metodo === 'GET') return json(res, 200, { ok: true });

  if (ruta === '/auth/login' && metodo === 'POST') {
    const datos = await leerJSON(req);
    const email = String(datos.email || '').trim().toLowerCase();
    const usuario = usuarios.find((u) => String(u.email).toLowerCase() === email);
    if (!usuario || String(datos.contrasena || '').length < 6) {
      return error(res, 401, 'Credenciales inválidas.');
    }
    const token = `mock-${randomUUID()}`;
    tokens.set(token, usuario.id);
    return json(res, 200, { token, usuario });
  }

  if (ruta === '/paquetes' && metodo === 'GET') {
    const q = url.searchParams;
    let resultado = paquetes.filter((p) => p.status === 'active');
    const destino = sinAcentos(q.get('destino'));
    if (destino) {
      const destinoBase = sinAcentos(destino.split(',')[0]);
      resultado = resultado.filter((p) => {
        const campos = [p.destination, p.name, p.region, p.country, p.description];
        return campos.some((valor) => {
          const norm = sinAcentos(valor);
          return norm.includes(destino) || (destinoBase && norm.includes(destinoBase));
        });
      });
    }
    if (q.get('tipo_paquete')) resultado = resultado.filter((p) => p.tipo_paquete === q.get('tipo_paquete'));
    if (q.get('empresa_id')) resultado = resultado.filter((p) => p.empresa_id === q.get('empresa_id'));
    if (q.get('moneda')) resultado = resultado.filter((p) => String(p.currency || '').toUpperCase() === q.get('moneda').toUpperCase());
    if (q.get('transporte')) resultado = resultado.filter((p) => String(p.transport || '').toLowerCase().includes(q.get('transporte').toLowerCase()));
    const desde = q.get('fecha_desde');
    const hasta = q.get('fecha_hasta');
    if (desde) resultado = resultado.filter((p) => { const f = fechaSalida(p); return f && f >= desde; });
    if (hasta) resultado = resultado.filter((p) => { const f = fechaSalida(p); return f && f <= hasta; });
    const presupuesto = q.get('presupuesto_max');
    if (presupuesto !== null && presupuesto !== '') {
      resultado = resultado.filter((p) => p.price != null && Number(p.price) <= Number(presupuesto));
    }
    const pasajeros = Number(q.get('pasajeros'));
    if (Number.isFinite(pasajeros) && pasajeros > 0) {
      resultado = resultado.filter((p) => p.max_pasajeros == null || Number(p.max_pasajeros) >= pasajeros);
    }
    const orden = q.get('orden') || 'fecha_salida';
    resultado = [...resultado].sort((a, b) => {
      if (orden === 'precio_asc' || orden === 'precio_desc') {
        const pa = a.price == null ? Infinity : Number(a.price);
        const pb = b.price == null ? Infinity : Number(b.price);
        return orden === 'precio_asc' ? pa - pb : pb - pa;
      }
      if (orden === 'duracion') return (Number(b.duration_days) || 0) - (Number(a.duration_days) || 0);
      if (orden === 'actualizacion') return String(b.updated_at || '').localeCompare(String(a.updated_at || ''));
      return fechaSalida(a).localeCompare(fechaSalida(b));
    });
    return json(res, 200, resultado.map(paquetePublico));
  }

  let coincidencia = ruta.match(/^\/paquetes\/([^/]+)$/);
  if (coincidencia && metodo === 'GET') {
    const p = paquetes.find((x) => x.id === decodeURIComponent(coincidencia[1]) && x.status === 'active');
    if (!p) return error(res, 404, 'No se encontró el paquete.');
    return json(res, 200, paquetePublico(p));
  }

  if (ruta === '/empresas' && metodo === 'GET') {
    return json(res, 200, empresas.filter((e) => e.activa !== false));
  }
  coincidencia = ruta.match(/^\/empresas\/([^/]+)$/);
  if (coincidencia && metodo === 'GET') {
    const e = empresas.find((x) => x.id === decodeURIComponent(coincidencia[1]) && x.activa !== false);
    if (!e) return error(res, 404, 'No se encontró la empresa.');
    return json(res, 200, e);
  }

  if (ruta === '/empresa/paquetes') {
    const usuario = requiereAuth(req, res, ['empresa']);
    if (!usuario) return;
    if (metodo === 'GET') {
      return json(res, 200, paquetes.filter((p) => p.empresa_id === usuario.empresa_id));
    }
    if (metodo === 'POST') {
      const datos = normalizarValores(await leerJSON(req));
      const faltantes = validarPaquete(datos);
      if (faltantes.length) return error(res, 422, 'Faltan campos obligatorios.', faltantes);
      const ahora = new Date().toISOString();
      const paquete = {
        ...datos,
        id: `paq-${randomUUID().slice(0, 8)}`,
        empresa_id: usuario.empresa_id,
        created_at: ahora,
        updated_at: ahora
      };
      paquetes.push(paquete);
      return json(res, 201, paquete);
    }
  }

  if (ruta === '/empresa/paquetes/importar-csv' && metodo === 'POST') {
    const usuario = requiereAuth(req, res, ['empresa']);
    if (!usuario) return;
    const tipo = String(req.headers['content-type'] || '');
    const boundary = tipo.match(/boundary=(?:"([^"]+)"|([^;]+))/i);
    if (!boundary) return error(res, 400, 'Se esperaba multipart/form-data con el campo archivo.');
    let archivo;
    try { archivo = await leerMultipart(req, (boundary[1] || boundary[2]).trim()); }
    catch (e) { return error(res, 400, e.message || 'No se pudo leer el CSV.'); }
    const filas = parsearCSV(archivo.contenido);
    if (!filas.length) return error(res, 400, 'El CSV está vacío o no tiene encabezados.');
    const errores = [];
    const ahora = new Date().toISOString();
    filas.forEach((fila) => {
      const datos = normalizarValores(fila);
      const faltantes = validarPaquete(datos);
      if (faltantes.length) {
        errores.push({ fila: fila._fila, campos_faltantes: faltantes });
        return;
      }
      paquetes.push({
        ...datos,
        id: `paq-${randomUUID().slice(0, 8)}`,
        empresa_id: usuario.empresa_id,
        created_at: ahora,
        updated_at: ahora
      });
    });
    return json(res, 200, { importados: filas.length - errores.length, errores });
  }

  coincidencia = ruta.match(/^\/empresa\/paquetes\/([^/]+)\/validar-venta$/);
  if (coincidencia && metodo === 'POST') {
    const usuario = requiereAuth(req, res, ['empresa']);
    if (!usuario) return;
    const p = paquetes.find((x) => x.id === decodeURIComponent(coincidencia[1]));
    if (!p || p.empresa_id !== usuario.empresa_id) return error(res, 404, 'No se encontró el paquete.');
    const datos = await leerJSON(req);
    const campos = [
      { campo: 'cliente_nombre', etiqueta: 'Nombre del cliente' },
      { campo: 'monto', etiqueta: 'Monto' },
      { campo: 'moneda', etiqueta: 'Moneda' }
    ];
    const faltantes = campos.filter(({ campo }) => !String(datos[campo] ?? '').trim());
    if (faltantes.length) return error(res, 422, 'Faltan campos obligatorios.', faltantes);
    if (p.status !== 'active') return error(res, 422, 'El paquete no está publicado.');
    if ((p.vigencia_desde && p.vigencia_desde > hoy()) || (p.vigencia_hasta && p.vigencia_hasta < hoy())) {
      return error(res, 422, 'El paquete no está vigente en este momento.');
    }
    const venta = {
      id: `ven-${randomUUID().slice(0, 8)}`,
      paquete_id: p.id,
      empresa_id: usuario.empresa_id,
      cliente_nombre: String(datos.cliente_nombre),
      cliente_email: String(datos.cliente_email || ''),
      monto: Number(datos.monto),
      moneda: String(datos.moneda),
      fecha: new Date().toISOString()
    };
    ventas.push(venta);
    return json(res, 201, { validada: true, ...venta });
  }

  coincidencia = ruta.match(/^\/empresa\/paquetes\/([^/]+)$/);
  if (coincidencia) {
    const usuario = requiereAuth(req, res, ['empresa']);
    if (!usuario) return;
    const id = decodeURIComponent(coincidencia[1]);
    const indice = paquetes.findIndex((p) => p.id === id);
    if (indice < 0 || paquetes[indice].empresa_id !== usuario.empresa_id) {
      return error(res, 404, 'No se encontró el paquete.');
    }
    if (metodo === 'PUT') {
      const datos = normalizarValores(await leerJSON(req));
      const faltantes = validarPaquete(datos);
      if (faltantes.length) return error(res, 422, 'Faltan campos obligatorios.', faltantes);
      paquetes[indice] = {
        ...paquetes[indice], ...datos,
        empresa_id: usuario.empresa_id,
        updated_at: new Date().toISOString()
      };
      return json(res, 200, paquetes[indice]);
    }
    if (metodo === 'DELETE') {
      paquetes.splice(indice, 1);
      return json(res, 200, { ok: true });
    }
  }

  if (ruta === '/cotizaciones') {
    const usuario = requiereAuth(req, res);
    if (!usuario) return;
    if (metodo === 'GET') {
      return json(res, 200, cotizaciones.filter((c) => c.vendedor_id === usuario.id));
    }
    if (metodo === 'POST') {
      const datos = await leerJSON(req);
      const ids = Array.isArray(datos.paquetes) ? datos.paquetes.filter(Boolean) : [];
      const campos = [
        { campo: 'cliente_nombre', etiqueta: 'Nombre del cliente' },
        { campo: 'estado', etiqueta: 'Estado' }
      ];
      const faltantes = campos.filter(({ campo }) => !String(datos[campo] ?? '').trim());
      if (!ids.length) faltantes.push({ campo: 'paquetes', etiqueta: 'Al menos un paquete' });
      if (faltantes.length) return error(res, 422, 'Faltan campos obligatorios.', faltantes);
      const inexistentes = ids.filter((id) => !paquetes.some((p) => p.id === id));
      if (inexistentes.length) return error(res, 422, 'Uno de los paquetes seleccionados no existe.');
      const id = `cot-${randomUUID().slice(0, 8)}`;
      const cotizacion = {
        id,
        vendedor_id: usuario.id,
        cliente_nombre: String(datos.cliente_nombre),
        cliente_email: String(datos.cliente_email || ''),
        cliente_telefono: String(datos.cliente_telefono || ''),
        paquetes: ids,
        notas: String(datos.notas || ''),
        total_estimado: datos.total_estimado === '' || datos.total_estimado == null ? null : Number(datos.total_estimado),
        moneda: String(datos.moneda || ''),
        estado: String(datos.estado),
        link: `cotizacion-publica.html?id=${id}`,
        created_at: new Date().toISOString()
      };
      cotizaciones.push(cotizacion);
      return json(res, 201, cotizacion);
    }
  }

  coincidencia = ruta.match(/^\/cotizaciones\/([^/]+)\/publica$/);
  if (coincidencia && metodo === 'GET') {
    const c = cotizaciones.find((x) => x.id === decodeURIComponent(coincidencia[1]));
    if (!c) return error(res, 404, 'No se encontró la cotización.');
    const publica = {
      id: c.id, cliente_nombre: c.cliente_nombre, paquetes: c.paquetes,
      notas: c.notas, total_estimado: c.total_estimado, moneda: c.moneda,
      estado: c.estado, link: c.link, created_at: c.created_at
    };
    return json(res, 200, publica);
  }

  coincidencia = ruta.match(/^\/cotizaciones\/([^/]+)$/);
  if (coincidencia && metodo === 'GET') {
    const usuario = requiereAuth(req, res);
    if (!usuario) return;
    const c = cotizaciones.find((x) => x.id === decodeURIComponent(coincidencia[1]));
    if (!c || c.vendedor_id !== usuario.id) return error(res, 404, 'No se encontró la cotización.');
    return json(res, 200, c);
  }

  if (ruta === '/leads' && metodo === 'POST') {
    const datos = await leerJSON(req);
    const campos = [
      { campo: 'nombre', etiqueta: 'Nombre' },
      { campo: 'email', etiqueta: 'Email' },
      { campo: 'mensaje', etiqueta: 'Mensaje' }
    ];
    const faltantes = campos.filter(({ campo }) => !String(datos[campo] ?? '').trim());
    if (faltantes.length) return error(res, 422, 'Faltan campos obligatorios.', faltantes);
    const lead = { id: `lead-${randomUUID().slice(0, 8)}`, ...datos, created_at: new Date().toISOString() };
    leads.push(lead);
    return json(res, 201, { ok: true, id: lead.id });
  }

  return error(res, 404, 'Endpoint no encontrado.');
}

// ─── estáticos ────────────────────────────────────────────────
const TIPOS = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.csv': 'text/csv; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon'
};

async function estatico(req, res, url) {
  const nombre = decodeURIComponent(url.pathname === '/' ? '/index.html' : url.pathname);
  const destino = path.resolve(FRONTEND, `.${nombre}`);
  if (!destino.startsWith(FRONTEND)) return error(res, 403, 'Acceso denegado.');
  try {
    const datos = await fs.readFile(destino);
    res.writeHead(200, {
      'Content-Type': TIPOS[path.extname(destino).toLowerCase()] || 'application/octet-stream',
      'Cache-Control': 'no-cache',
      'Access-Control-Allow-Origin': '*'
    });
    res.end(datos);
  } catch (_) {
    error(res, 404, 'Archivo no encontrado.');
  }
}

const servidor = http.createServer(async (req, res) => {
  const url = new URL(req.url, `http://${req.headers.host || 'localhost'}`);
  if (req.method === 'OPTIONS') return json(res, 204, null);
  try {
    if (url.pathname.startsWith('/api/') || url.pathname === '/api') return await api(req, res, url);
    return await estatico(req, res, url);
  } catch (e) {
    console.error('[mock-api]', e);
    if (!res.headersSent) error(res, 500, e.message || 'Error interno del servidor mock.');
  }
});

servidor.listen(PUERTO, () => {
  console.log(`Frontend + API mock en http://localhost:${PUERTO}`);
  console.log('Los datos iniciales están en /mocks/*.json. Los cambios viven en memoria.');
});
