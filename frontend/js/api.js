/**
 * api.js — Único módulo cliente de API
 * =====================================
 * TODA lectura/escritura de datos pasa por acá. La UI nunca accede a JSON
 * directamente ni guarda datos en localStorage.
 *
 * Configuración de la API base (en orden de prioridad):
 *   1) query string ?api=https://host/api
 *   2) sessionStorage 'dyv_api_base' (se graba cuando se usa el query string)
 *   3) window.API_BASE_URL (definido antes de cargar este módulo)
 *   4) '/api' por defecto (servidor de desarrollo incluido en /frontend/mocks)
 *
 * Para pasar a la API real: levantar la UI con ?api=http://localhost:8090/api
 * o definir window.API_BASE_URL. La UI no cambia.
 */

const TOKEN_KEY = 'dyv_token';
const USUARIO_KEY = 'dyv_usuario';
const BASE_KEY = 'dyv_api_base';

function limpiarBase(valor) {
  return String(valor || '').replace(/\/+$/, '');
}

function leerBaseURL() {
  try {
    const desdeQuery = new URLSearchParams(window.location.search).get('api');
    if (desdeQuery) {
      const base = limpiarBase(desdeQuery);
      sessionStorage.setItem(BASE_KEY, base);
      return base;
    }
    const guardada = sessionStorage.getItem(BASE_KEY);
    if (guardada) return limpiarBase(guardada);
  } catch (_) { /* sessionStorage puede no estar disponible */ }

  if (window.API_BASE_URL) return limpiarBase(window.API_BASE_URL);
  return '/api';
}

const API_BASE_URL = leerBaseURL();

let _token = null;
let _usuario = null;
try {
  _token = sessionStorage.getItem(TOKEN_KEY) || null;
  const crudo = sessionStorage.getItem(USUARIO_KEY);
  _usuario = crudo ? normalizarUsuario(JSON.parse(crudo)) : null;
} catch (_) {
  _token = null;
  _usuario = null;
}

export function getBaseURL() { return API_BASE_URL; }

/** Agrega la base configurada a links internos para no perderla al navegar. */
export function urlConBase(ruta) {
  if (!API_BASE_URL || API_BASE_URL === '/api') return ruta;
  const [sinHash, hash] = String(ruta).split('#');
  const separador = sinHash.includes('?') ? '&' : '?';
  return `${sinHash}${separador}api=${encodeURIComponent(API_BASE_URL)}${hash ? `#${hash}` : ''}`;
}

export function getToken() { return _token; }
export function getUsuario() { return _usuario; }
export function getEmpresaId() { return _usuario?.empresaId || null; }
export function isLoggedIn() { return !!_token && !!_usuario; }

function setSession(token, usuario) {
  _token = token || null;
  _usuario = usuario ? normalizarUsuario(usuario) : null;
  try {
    if (_token && _usuario) {
      sessionStorage.setItem(TOKEN_KEY, _token);
      sessionStorage.setItem(USUARIO_KEY, JSON.stringify(_usuario));
    } else {
      sessionStorage.removeItem(TOKEN_KEY);
      sessionStorage.removeItem(USUARIO_KEY);
    }
  } catch (_) { /* sesión en memoria solamente */ }
}

// ─── Normalización ────────────────────────────────────────────
// La UI consume siempre estas formas, venga la API real o el mock.

function texto(v) { return v == null ? '' : String(v); }
function numero(v) {
  if (v === '' || v == null) return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}
function booleano(v) {
  if (typeof v === 'boolean') return v;
  return ['true', '1', 'si', 'sí', 'active', 'activa'].includes(String(v).toLowerCase());
}
function lista(v) { return Array.isArray(v) ? v : []; }
function lineas(v) {
  if (Array.isArray(v)) return v.join('\n');
  return texto(v);
}

function normalizarUsuario(u) {
  const x = u || {};
  return {
    id: texto(x.id),
    email: texto(x.email),
    nombre: texto(x.nombre || x.name),
    rol: texto(x.rol || x.role),
    empresaId: texto(x.empresa_id || x.empresaId || null)
  };
}

export function normalizarEmpresa(e) {
  const x = e || {};
  return {
    id: texto(x.id),
    nombre: texto(x.nombre || x.name),
    website: texto(x.website || x.sitio),
    logo: texto(x.logo),
    descripcion: texto(x.descripcion),
    activa: x.activa === undefined ? true : booleano(x.activa)
  };
}

export function normalizarPaquete(p) {
  const x = p || {};
  const fechaSalida = texto(x.departure_date || x.fecha_salida);
  let mesSalida = numero(x.departure_month ?? x.mes_salida);
  let anioSalida = numero(x.departure_year ?? x.anio_salida);
  if ((!mesSalida || !anioSalida) && /^\d{4}-\d{2}/.test(fechaSalida)) {
    const partes = fechaSalida.split('-');
    anioSalida = numero(partes[0]);
    mesSalida = numero(partes[1]);
  }

  return {
    id: texto(x.id),
    empresaId: texto(x.empresa_id || x.empresaId),
    nombre: texto(x.name || x.nombre),
    destino: texto(x.destination || x.destino),
    region: texto(x.region),
    pais: texto(x.country || x.pais),
    tipoPaquete: texto(x.tipo_paquete || x.tipoPaquete),
    fechaSalida,
    mesSalida,
    anioSalida,
    duracionDias: numero(x.duration_days ?? x.duracion_dias),
    duracionNoches: numero(x.duration_nights ?? x.duracion_noches),
    transporte: texto(x.transport || x.transporte),
    precio: numero(x.price ?? x.precio),
    moneda: texto(x.currency || x.moneda),
    basePrecio: texto(x.price_basis || x.base_precio) || 'por persona',
    impuestosNota: texto(x.taxes_fees_note || x.impuestos_nota),
    hotel: texto(x.hotel),
    comidas: texto(x.meals || x.comidas),
    alojamiento: texto(x.accommodation_type || x.alojamiento),
    lugarSalida: texto(x.departure_place || x.lugar_salida),
    financiacion: texto(x.financing || x.financiacion),
    disponibilidad: texto(x.availability || x.disponibilidad),
    maxPasajeros: numero(x.max_pasajeros ?? x.maxPasajeros),
    descripcion: texto(x.description || x.descripcion),
    itinerario: lineas(x.itinerary ?? x.itinerario),
    incluye: lineas(x.services_included ?? x.incluye),
    excluye: lineas(x.services_not_included ?? x.excluye),
    cancelacion: texto(x.cancellation_conditions || x.cancelacion),
    vigenciaDesde: texto(x.vigencia_desde || x.vigenciaDesde),
    vigenciaHasta: texto(x.vigencia_hasta || x.vigenciaHasta),
    comisionPorcentaje: numero(x.comision_porcentaje ?? x.comisionPorcentaje),
    imagen: texto(x.image || x.imagen),
    imagenes: lista(x.images).map(texto),
    urlOrigen: texto(x.source_url || x.url_origen),
    estado: texto(x.status || x.estado),
    destacado: booleano(x.featured || x.destacado),
    verificado: booleano(x.discount_verified || x.verificado),
    verificadoEn: texto(x.last_verified_at || x.verificado_en),
    creadoEn: texto(x.created_at || x.creado_en),
    actualizadoEn: texto(x.updated_at || x.actualizado_en)
  };
}

export function normalizarCotizacion(c) {
  const x = c || {};
  return {
    id: texto(x.id),
    vendedorId: texto(x.vendedor_id || x.vendedorId),
    clienteNombre: texto(x.cliente_nombre || x.clienteNombre),
    clienteEmail: texto(x.cliente_email || x.clienteEmail),
    clienteTelefono: texto(x.cliente_telefono || x.clienteTelefono),
    paquetesIds: lista(x.paquetes).map(texto),
    notas: texto(x.notas),
    totalEstimado: numero(x.total_estimado ?? x.totalEstimado),
    moneda: texto(x.moneda),
    estado: texto(x.estado),
    link: texto(x.link),
    creadoEn: texto(x.created_at || x.creado_en)
  };
}

// ─── Helpers HTTP ─────────────────────────────────────────────

export class ApiError extends Error {
  constructor(status, mensaje, camposFaltantes = [], detalle = null) {
    super(mensaje || 'Error del servidor');
    this.name = 'ApiError';
    this.status = status;
    this.camposFaltantes = camposFaltantes;
    this.detalle = detalle;
  }
}

async function request(method, ruta, body = null, extraHeaders = {}) {
  const headers = { ...extraHeaders };
  if (_token) headers['Authorization'] = `Bearer ${_token}`;

  const opciones = { method, headers };
  if (body instanceof FormData) {
    opciones.body = body;
  } else if (body !== null && body !== undefined) {
    headers['Content-Type'] = 'application/json';
    opciones.body = JSON.stringify(body);
  }

  let res;
  try {
    res = await fetch(`${API_BASE_URL}${ruta}`, opciones);
  } catch (error) {
    throw new ApiError(0, 'No se pudo conectar con la API. Revisá el servidor y volvé a intentar.');
  }

  const crudo = await res.text();
  let datos = null;
  if (crudo) {
    try { datos = JSON.parse(crudo); } catch (_) { datos = { mensaje: crudo }; }
  }

  if (!res.ok) {
    throw new ApiError(
      res.status,
      datos?.mensaje || datos?.message || `Error del servidor (${res.status})`,
      datos?.campos_faltantes || [],
      datos
    );
  }
  return datos;
}

function query(filtros, permitidos) {
  const params = new URLSearchParams();
  permitidos.forEach((clave) => {
    const valor = filtros?.[clave];
    if (valor !== undefined && valor !== null && String(valor).trim() !== '') {
      params.set(clave, String(valor));
    }
  });
  const s = params.toString();
  return s ? `?${s}` : '';
}

/** Verificación opcional de salud del backend configurado. */
export async function verificarSalud() {
  try {
    await request('GET', '/health');
    return true;
  } catch (_) {
    return false;
  }
}

export async function init() {
  // El cliente no necesita estado previo; se mantiene por compatibilidad.
  return true;
}

// ═══════════════════════════════════════════════════════════════
//  AUTH
// ═══════════════════════════════════════════════════════════════
export async function login(email, contrasena) {
  const datos = await request('POST', '/auth/login', { email, contrasena });
  setSession(datos?.token, datos?.usuario || datos?.user);
  return { token: getToken(), usuario: getUsuario() };
}

export function logout() {
  setSession(null, null);
}

// ═══════════════════════════════════════════════════════════════
//  BÚSQUEDA PÚBLICA
// ═══════════════════════════════════════════════════════════════
const FILTROS_PERMITIDOS = [
  'destino', 'fecha_desde', 'fecha_hasta', 'pasajeros', 'presupuesto_max',
  'tipo_paquete', 'empresa_id', 'moneda', 'transporte', 'orden'
];

export async function buscarPaquetes(filtros = {}) {
  const datos = await request('GET', `/paquetes${query(filtros, FILTROS_PERMITIDOS)}`);
  return lista(datos).map(normalizarPaquete);
}

export async function obtenerPaquete(id) {
  const datos = await request('GET', `/paquetes/${encodeURIComponent(id)}`);
  return normalizarPaquete(datos);
}

// ═══════════════════════════════════════════════════════════════
//  EMPRESAS
// ═══════════════════════════════════════════════════════════════
export async function obtenerEmpresa(id) {
  const datos = await request('GET', `/empresas/${encodeURIComponent(id)}`);
  return normalizarEmpresa(datos);
}

export async function listarEmpresas() {
  const datos = await request('GET', '/empresas');
  return lista(datos).map(normalizarEmpresa);
}

// ═══════════════════════════════════════════════════════════════
//  PANEL DE EMPRESA (siempre con token; el backend filtra por empresa)
// ═══════════════════════════════════════════════════════════════
export async function listarPaquetesEmpresa() {
  const datos = await request('GET', '/empresa/paquetes');
  return lista(datos).map(normalizarPaquete);
}

export async function crearPaquete(datos) {
  const respuesta = await request('POST', '/empresa/paquetes', datos);
  return normalizarPaquete(respuesta);
}

export async function actualizarPaquete(id, datos) {
  const respuesta = await request('PUT', `/empresa/paquetes/${encodeURIComponent(id)}`, datos);
  return normalizarPaquete(respuesta);
}

export async function eliminarPaquete(id) {
  return request('DELETE', `/empresa/paquetes/${encodeURIComponent(id)}`);
}

export async function importarCSV(file) {
  const form = new FormData();
  form.append('archivo', file, file.name);
  const respuesta = await request('POST', '/empresa/paquetes/importar-csv', form);
  return {
    importados: numero(respuesta?.importados) || 0,
    errores: lista(respuesta?.errores)
  };
}

export async function validarVenta(paqueteId, datos) {
  return request('POST', `/empresa/paquetes/${encodeURIComponent(paqueteId)}/validar-venta`, datos);
}

// ═══════════════════════════════════════════════════════════════
//  COTIZACIONES / CARTERA
// ═══════════════════════════════════════════════════════════════
export async function crearCotizacion(datos) {
  const respuesta = await request('POST', '/cotizaciones', datos);
  return normalizarCotizacion(respuesta);
}

export async function listarCotizaciones() {
  const datos = await request('GET', '/cotizaciones');
  return lista(datos).map(normalizarCotizacion);
}

export async function obtenerCotizacion(id) {
  const datos = await request('GET', `/cotizaciones/${encodeURIComponent(id)}`);
  return normalizarCotizacion(datos);
}

/** Vista pública: el backend devuelve solo campos aptos para el cliente. */
export async function obtenerCotizacionPublica(id) {
  const datos = await request('GET', `/cotizaciones/${encodeURIComponent(id)}/publica`);
  const c = normalizarCotizacion(datos);
  // La vista pública nunca muestra identificador de vendedor.
  return { ...c, vendedorId: '' };
}

export async function enviarLead(datos) {
  return request('POST', '/leads', datos);
}
