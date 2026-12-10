import {
  crearCotizacion, listarCotizaciones, obtenerPaquete,
  isLoggedIn, getUsuario, urlConBase, ApiError
} from './api.js';
import {
  escaparHTML, formatearPrecio, fechaSalidaTexto, mostrarEstado, ocultarEstado,
  iniciarShell, validarObligatorios, mostrarFaltantes, marcarFaltantes, formatearFecha
} from './utils.js';

const MAX = 3;
const estadoGeneral = document.getElementById('cotizacion-estado');
const contenido = document.getElementById('contenido-cotizacion');
const listaPaquetes = document.getElementById('paquetes-cotizar');
const form = document.getElementById('form-cotizacion');
const faltantes = document.getElementById('cotizacion-faltantes');
const resultado = document.getElementById('cotizacion-resultado');
const carteraEstado = document.getElementById('cartera-estado');
const carteraContenido = document.getElementById('cartera-contenido');
const totalTexto = document.getElementById('total-estimado');
const totalDetalle = document.getElementById('total-detalle');

let paquetes = [];
let totalCalculado = null;
let monedaCalculada = '';
let ids = (new URLSearchParams(window.location.search).get('ids') || '')
  .split(',').filter(Boolean).slice(0, MAX);

function configurarNav() {
  if (!isLoggedIn()) return;
  document.getElementById('nav-login').hidden = true;
  if (getUsuario()?.rol === 'empresa') document.getElementById('nav-panel').hidden = false;
}

async function cargarPaquetes() {
  if (!ids.length) {
    ocultarEstado(estadoGeneral);
    mostrarEstado(listaPaquetes, 'empty', 'No hay paquetes seleccionados. Volvé al buscador para elegir hasta tres.');
    totalTexto.textContent = 'Sin paquetes seleccionados';
    return;
  }
  mostrarEstado(listaPaquetes, 'loading', 'Cargando paquetes seleccionados…');
  const respuestas = await Promise.allSettled(ids.map((id) => obtenerPaquete(id)));
  paquetes = respuestas.filter((r) => r.status === 'fulfilled').map((r) => r.value);
  const fallidos = respuestas.filter((r) => r.status === 'rejected');

  if (!paquetes.length) {
    mostrarEstado(listaPaquetes, 'error', 'No se pudieron cargar los paquetes seleccionados.');
    return;
  }
  ocultarEstado(listaPaquetes);
  if (fallidos.length) {
    mostrarEstado(estadoGeneral, 'info', `${fallidos.length} paquete(s) ya no están disponibles y se quitaron de la cotización.`);
  }
  listaPaquetes.innerHTML = paquetes.map((p) => `
    <li class="lista-item">
      <h3>${escaparHTML(p.nombre)}</h3>
      <div class="lista-meta">
        <span>Destino: ${escaparHTML(p.destino) || 'No informado'}</span>
        <span>Salida: ${escaparHTML(fechaSalidaTexto(p)) || 'No informada'}</span>
        <span>${formatearPrecio(p.precio, p.moneda, p.basePrecio)}</span>
      </div>
      <div class="form-actions">
        <button type="button" class="btn btn--ghost btn--sm" data-quitar="${escaparHTML(p.id)}">Quitar</button>
      </div>
    </li>`).join('');
  calcularTotal();
}

function calcularTotal() {
  const conPrecio = paquetes.filter((p) => p.precio != null);
  if (!conPrecio.length) {
    totalCalculado = null;
    monedaCalculada = '';
    totalTexto.textContent = 'Consultar';
    totalDetalle.textContent = 'Los paquetes seleccionados no informaron precio.';
    return;
  }
  const monedas = new Set(conPrecio.map((p) => p.moneda.toUpperCase()));
  const bases = new Set(conPrecio.map((p) => p.basePrecio.toLowerCase()));
  if (monedas.size !== 1 || bases.size !== 1) {
    totalCalculado = null;
    monedaCalculada = '';
    totalTexto.textContent = 'Sin total único';
    totalDetalle.textContent = 'Las monedas o bases tarifarias son distintas; se cotiza cada paquete por separado.';
    return;
  }

  monedaCalculada = conPrecio[0].moneda;
  const base = conPrecio[0].basePrecio.toLowerCase();
  const pasajeros = Math.max(1, Number(document.getElementById('cot-pasajeros').value) || 1);
  const suma = conPrecio.reduce((acc, p) => acc + Number(p.precio), 0);
  totalCalculado = base === 'por persona' ? suma * pasajeros : suma;
  totalTexto.textContent = formatearPrecio(totalCalculado, monedaCalculada, '');
  totalDetalle.textContent = base === 'por persona'
    ? `Calculado con ${pasajeros} ${pasajeros === 1 ? 'pasajero' : 'pasajeros'} a partir de los precios informados.`
    : 'Calculado con la base tarifaria informada por la API.';
}

function linkPublico(cotizacion) {
  if (/^https?:\/\//i.test(cotizacion.link)) return cotizacion.link;
  return urlConBase(cotizacion.link || `cotizacion-publica.html?id=${encodeURIComponent(cotizacion.id)}`);
}

async function guardarCotizacion(ev) {
  ev.preventDefault();
  const listaFaltantes = validarObligatorios(form, [
    { campo: 'cliente_nombre', etiqueta: 'Nombre del cliente' }
  ]);
  if (!paquetes.length) listaFaltantes.push({ campo: 'paquetes', etiqueta: 'Al menos un paquete' });
  mostrarFaltantes(faltantes, listaFaltantes);
  if (listaFaltantes.length) return;

  const boton = document.getElementById('btn-guardar-cotizacion');
  boton.disabled = true;
  mostrarEstado(resultado, 'loading', 'Guardando cotización…');
  try {
    const datos = {
      cliente_nombre: form.elements.cliente_nombre.value,
      cliente_email: form.elements.cliente_email.value,
      cliente_telefono: form.elements.cliente_telefono.value,
      paquetes: paquetes.map((p) => p.id),
      notas: form.elements.notas.value,
      total_estimado: totalCalculado,
      moneda: monedaCalculada,
      estado: form.elements.estado.value
    };
    const cotizacion = await crearCotizacion(datos);
    mostrarEstado(resultado, 'info', 'Cotización guardada en la cartera.');
    resultado.querySelector('.estado').insertAdjacentHTML('beforeend',
      `<a class="btn btn--primary btn--sm" href="${escaparHTML(linkPublico(cotizacion))}" target="_blank" rel="noopener noreferrer">Abrir link para el cliente</a>`);
    await cargarCartera();
  } catch (error) {
    if (error instanceof ApiError && error.camposFaltantes?.length) {
      mostrarFaltantes(faltantes, error.camposFaltantes);
    }
    mostrarEstado(resultado, 'error', error.message || 'No se pudo guardar la cotización.');
  } finally {
    boton.disabled = false;
  }
}

async function cargarCartera() {
  mostrarEstado(carteraEstado, 'loading', 'Cargando cartera…');
  carteraContenido.innerHTML = '';
  try {
    const cotizaciones = await listarCotizaciones();
    ocultarEstado(carteraEstado);
    if (!cotizaciones.length) {
      mostrarEstado(carteraContenido, 'empty', 'Todavía no guardaste cotizaciones.');
      return;
    }
    carteraContenido.innerHTML = `
      <div class="tabla-wrap">
        <table class="tabla">
          <caption class="oculto">Cotizaciones guardadas</caption>
          <thead><tr><th>Cliente</th><th>Estado</th><th>Fecha</th><th>Total</th><th>Link</th></tr></thead>
          <tbody>${cotizaciones.map((c) => `
            <tr>
              <td>${escaparHTML(c.clienteNombre)}</td>
              <td>${escaparHTML(c.estado)}</td>
              <td>${formatearFecha(c.creadoEn)}</td>
              <td>${formatearPrecio(c.totalEstimado, c.moneda, '')}</td>
              <td><a href="${escaparHTML(linkPublico(c))}" target="_blank" rel="noopener noreferrer">Ver</a></td>
            </tr>`).join('')}</tbody>
        </table>
      </div>`;
  } catch (error) {
    mostrarEstado(carteraEstado, 'error', error.message || 'No se pudo cargar la cartera.', {
      accion: 'Reintentar', onAccion: cargarCartera
    });
  }
}

function init() {
  iniciarShell();
  configurarNav();

  if (!isLoggedIn()) {
    contenido.hidden = true;
    mostrarEstado(estadoGeneral, 'error', 'Iniciá sesión como vendedor para armar y guardar cotizaciones.', {
      accion: 'Ir a acceso', onAccion: () => window.location.assign(urlConBase('login.html'))
    });
    return;
  }

  contenido.hidden = false;
  cargarPaquetes().catch((error) => {
    mostrarEstado(listaPaquetes, 'error', error.message || 'No se pudieron cargar los paquetes.');
  });
  cargarCartera();

  document.getElementById('cot-pasajeros').addEventListener('input', calcularTotal);
  listaPaquetes.addEventListener('click', (ev) => {
    const boton = ev.target.closest('[data-quitar]');
    if (!boton) return;
    ids = ids.filter((id) => id !== boton.dataset.quitar);
    paquetes = paquetes.filter((p) => p.id !== boton.dataset.quitar);
    cargarPaquetes();
  });
  form.addEventListener('submit', guardarCotizacion);
  form.addEventListener('input', () => marcarFaltantes(form, []));
}

init();
