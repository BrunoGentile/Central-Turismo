import {
  listarPaquetesEmpresa, crearPaquete, actualizarPaquete, importarCSV,
  validarVenta, obtenerEmpresa, logout, isLoggedIn, getUsuario,
  urlConBase, ApiError
} from './api.js';
import {
  escaparHTML, formatearPrecio, formatearFecha, vigenciaTexto, mostrarEstado,
  ocultarEstado, iniciarShell, validarObligatorios, mostrarFaltantes
} from './utils.js';

// Debe coincidir con la validación del endpoint (ver /contracts/CHANGES.md).
const OBLIGATORIOS = [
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
const OBLIGATORIOS_VENTA = [
  { campo: 'paquete_id', etiqueta: 'Paquete' },
  { campo: 'cliente_nombre', etiqueta: 'Nombre del cliente' },
  { campo: 'monto', etiqueta: 'Monto' },
  { campo: 'moneda', etiqueta: 'Moneda' }
];

const form = document.getElementById('form-paquete');
const formVenta = document.getElementById('form-venta');
const contenido = document.getElementById('contenido-panel');
let paquetes = [];

function activarTab(nombre) {
  ['paquetes', 'carga', 'csv', 'ventas'].forEach((id) => {
    const seccion = document.getElementById(`tab-${id}`);
    const boton = document.getElementById(`tab-${id}-btn`);
    const activo = id === nombre;
    seccion.hidden = !activo;
    boton.setAttribute('aria-selected', String(activo));
  });
}

function poner(nombre, valor) {
  const el = form.querySelector(`[name="${nombre}"]`);
  if (el) el.value = valor == null ? '' : String(valor);
}

function llenarFormulario(p) {
  poner('id', p.id);
  poner('name', p.nombre);
  poner('destination', p.destino);
  poner('region', p.region);
  poner('country', p.pais);
  poner('tipo_paquete', p.tipoPaquete);
  poner('departure_date', p.fechaSalida);
  poner('duration_days', p.duracionDias);
  poner('duration_nights', p.duracionNoches);
  poner('transport', p.transporte);
  poner('price', p.precio);
  poner('currency', p.moneda);
  poner('price_basis', p.basePrecio);
  poner('vigencia_desde', p.vigenciaDesde);
  poner('vigencia_hasta', p.vigenciaHasta);
  poner('availability', p.disponibilidad);
  poner('max_pasajeros', p.maxPasajeros);
  poner('comision_porcentaje', p.comisionPorcentaje);
  poner('status', p.estado);
  poner('hotel', p.hotel);
  poner('meals', p.comidas);
  poner('accommodation_type', p.alojamiento);
  poner('departure_place', p.lugarSalida);
  poner('taxes_fees_note', p.impuestosNota);
  poner('financing', p.financiacion);
  poner('image', p.imagen);
  poner('source_url', p.urlOrigen);
  poner('description', p.descripcion);
  poner('itinerary', p.itinerario);
  poner('services_included', p.incluye);
  poner('services_not_included', p.excluye);
  poner('cancellation_conditions', p.cancelacion);
  form.querySelector('[name="featured"]').checked = !!p.destacado;
  form.querySelector('[name="discount_verified"]').checked = !!p.verificado;
  document.getElementById('titulo-form').textContent = 'Editar paquete';
  document.getElementById('btn-guardar-paquete').textContent = 'Guardar cambios';
  activarTab('carga');
  form.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function limpiarFormulario() {
  form.reset();
  poner('id', '');
  poner('status', 'active');
  document.getElementById('titulo-form').textContent = 'Cargar paquete';
  document.getElementById('btn-guardar-paquete').textContent = 'Publicar paquete';
  mostrarFaltantes(document.getElementById('form-faltantes'), []);
  ocultarEstado(document.getElementById('form-estado'));
}

function leerFormulario() {
  const datos = {};
  form.querySelectorAll('[name]').forEach((el) => {
    if (el.name === 'id') return;
    datos[el.name] = el.type === 'checkbox' ? el.checked : el.value;
  });
  return datos;
}

async function guardarPaquete(ev) {
  ev.preventDefault();
  const falta = validarObligatorios(form, OBLIGATORIOS);
  mostrarFaltantes(document.getElementById('form-faltantes'), falta);
  if (falta.length) return;

  const id = form.elements.id.value;
  const estado = document.getElementById('form-estado');
  const boton = document.getElementById('btn-guardar-paquete');
  boton.disabled = true;
  mostrarEstado(estado, 'loading', id ? 'Guardando cambios…' : 'Publicando paquete…');
  try {
    const datos = leerFormulario();
    if (id) await actualizarPaquete(id, datos);
    else await crearPaquete(datos);
    mostrarEstado(estado, 'info', id ? 'Paquete actualizado.' : 'Paquete publicado.');
    limpiarFormulario();
    await cargarLista();
  } catch (error) {
    if (error instanceof ApiError && error.camposFaltantes?.length) {
      mostrarFaltantes(document.getElementById('form-faltantes'), error.camposFaltantes);
    }
    mostrarEstado(estado, 'error', error.message || 'No se pudo guardar el paquete.');
  } finally {
    boton.disabled = false;
  }
}

async function cargarLista() {
  const estado = document.getElementById('lista-estado');
  const contenedor = document.getElementById('lista-contenido');
  mostrarEstado(estado, 'loading', 'Cargando paquetes de tu empresa…');
  contenedor.innerHTML = '';
  try {
    paquetes = await listarPaquetesEmpresa();
    ocultarEstado(estado);
    if (!paquetes.length) {
      mostrarEstado(contenedor, 'empty', 'Tu empresa todavía no cargó paquetes.');
      actualizarSelectVentas();
      return;
    }
    contenedor.innerHTML = `
      <div class="tabla-wrap">
        <table class="tabla">
          <caption class="oculto">Paquetes de la empresa</caption>
          <thead><tr><th>Paquete</th><th>Destino</th><th>Precio</th><th>Estado</th><th>Vigencia</th><th>Comisión</th><th></th></tr></thead>
          <tbody>${paquetes.map((p) => `
            <tr>
              <td>${escaparHTML(p.nombre)}</td>
              <td>${escaparHTML(p.destino)}</td>
              <td>${formatearPrecio(p.precio, p.moneda, p.basePrecio)}</td>
              <td><span class="badge badge--${p.estado === 'active' ? 'activa' : 'pausada'}">${escaparHTML(p.estado)}</span></td>
              <td>${escaparHTML(vigenciaTexto(p)) || '—'}<br><span class="promo-nota">${formatearFecha(p.vigenciaDesde)} – ${formatearFecha(p.vigenciaHasta)}</span></td>
              <td>${p.comisionPorcentaje == null ? 'No informada' : `${escaparHTML(p.comisionPorcentaje)}%`}</td>
              <td><button type="button" class="btn btn--ghost btn--sm" data-editar="${escaparHTML(p.id)}">Editar</button></td>
            </tr>`).join('')}</tbody>
        </table>
      </div>`;
    actualizarSelectVentas();
  } catch (error) {
    mostrarEstado(estado, 'error', error.message || 'No se pudieron cargar tus paquetes.', {
      accion: 'Reintentar', onAccion: cargarLista
    });
  }
}

function actualizarSelectVentas() {
  const select = document.getElementById('venta-paquete');
  const actual = select.value;
  select.innerHTML = '<option value="">-- Seleccionar --</option>' + paquetes.map((p) =>
    `<option value="${escaparHTML(p.id)}">${escaparHTML(p.nombre)} (${escaparHTML(p.estado)})</option>`).join('');
  if (paquetes.some((p) => p.id === actual)) select.value = actual;
}

async function importar(evento) {
  evento.preventDefault();
  const archivo = document.getElementById('csv-archivo').files?.[0];
  const estado = document.getElementById('csv-estado');
  const resultado = document.getElementById('csv-resultado');
  resultado.innerHTML = '';
  if (!archivo) {
    mostrarEstado(estado, 'error', 'Seleccioná un archivo CSV.');
    return;
  }
  const boton = document.getElementById('btn-importar');
  boton.disabled = true;
  mostrarEstado(estado, 'loading', 'Importando paquetes…');
  try {
    const respuesta = await importarCSV(archivo);
    ocultarEstado(estado);
    const errores = respuesta.errores || [];
    resultado.innerHTML = `
      <p class="aviso" role="status">Se importaron ${respuesta.importados} paquete(s).</p>
      ${errores.length ? `<div class="aviso aviso-error" role="alert"><strong>Filas con campos faltantes:</strong><ul>${errores.map((e) => {
        const etiquetas = (e.campos_faltantes || []).map((c) => c.etiqueta || c.campo).join(', ');
        return `<li>Fila ${escaparHTML(e.fila)}: ${escaparHTML(etiquetas)}</li>`;
      }).join('')}</ul></div>` : ''}`;
    await cargarLista();
  } catch (error) {
    mostrarEstado(estado, 'error', error.message || 'No se pudo importar el CSV.');
  } finally {
    boton.disabled = false;
  }
}

async function registrarVenta(ev) {
  ev.preventDefault();
  const falta = validarObligatorios(formVenta, OBLIGATORIOS_VENTA);
  mostrarFaltantes(document.getElementById('venta-faltantes'), falta);
  if (falta.length) return;
  const estado = document.getElementById('venta-estado');
  const paqueteId = formVenta.elements.paquete_id.value;
  const datos = {
    cliente_nombre: formVenta.elements.cliente_nombre.value,
    cliente_email: formVenta.elements.cliente_email.value,
    monto: formVenta.elements.monto.value,
    moneda: formVenta.elements.moneda.value
  };
  const boton = formVenta.querySelector('button[type="submit"]');
  boton.disabled = true;
  mostrarEstado(estado, 'loading', 'Validando venta…');
  try {
    const respuesta = await validarVenta(paqueteId, datos);
    mostrarEstado(estado, 'info', `Venta validada con ID ${respuesta.id || respuesta.paquete_id || ''}.`);
    formVenta.reset();
  } catch (error) {
    if (error instanceof ApiError && error.camposFaltantes?.length) {
      mostrarFaltantes(document.getElementById('venta-faltantes'), error.camposFaltantes);
    }
    mostrarEstado(estado, 'error', error.message || 'No se pudo validar la venta.');
  } finally {
    boton.disabled = false;
  }
}

async function init() {
  iniciarShell();
  if (!isLoggedIn() || getUsuario()?.rol !== 'empresa') {
    contenido.hidden = true;
    mostrarEstado(document.getElementById('panel-estado'), 'error',
      'Ingresá con un usuario de empresa para ver tu panel.', {
        accion: 'Ir a acceso', onAccion: () => window.location.assign(urlConBase('login.html'))
      });
    return;
  }

  contenido.hidden = false;
  const idEmpresa = getUsuario().empresaId;
  document.getElementById('empresa-actual').textContent = `Empresa: ${idEmpresa}`;
  try {
    const empresa = await obtenerEmpresa(idEmpresa);
    if (empresa?.nombre) document.getElementById('empresa-actual').textContent = `Empresa: ${empresa.nombre}`;
  } catch (_) { /* se muestra el ID */ }

  ['paquetes', 'carga', 'csv', 'ventas'].forEach((id) => {
    document.getElementById(`tab-${id}-btn`).addEventListener('click', () => activarTab(id));
  });
  form.addEventListener('submit', guardarPaquete);
  form.addEventListener('input', () => mostrarFaltantes(document.getElementById('form-faltantes'), []));
  document.getElementById('btn-limpiar-form').addEventListener('click', limpiarFormulario);
  document.getElementById('form-csv').addEventListener('submit', importar);
  formVenta.addEventListener('submit', registrarVenta);
  formVenta.addEventListener('input', () => mostrarFaltantes(document.getElementById('venta-faltantes'), []));
  document.getElementById('lista-contenido').addEventListener('click', (ev) => {
    const boton = ev.target.closest('[data-editar]');
    if (!boton) return;
    const paquete = paquetes.find((p) => p.id === boton.dataset.editar);
    if (paquete) llenarFormulario(paquete);
  });
  document.getElementById('btn-logout').addEventListener('click', () => {
    logout();
    window.location.assign(urlConBase('index.html'));
  });

  limpiarFormulario();
  cargarLista();
}

init();
