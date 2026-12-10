import {
  buscarPaquetes, obtenerPaquete, obtenerEmpresa, listarEmpresas,
  enviarLead, isLoggedIn, getUsuario, urlConBase, ApiError
} from './api.js';
import {
  escaparHTML, formatearPrecio, fechaSalidaTexto, duracionTexto, vigenciaTexto,
  multilinea, mostrarEstado, ocultarEstado, iniciarShell, validarObligatorios,
  mostrarFaltantes, marcarFaltantes
} from './utils.js';

const MAX_SELECCION = 3;
const seleccion = new Set();
const empresasPorId = new Map();
const opcionesConocidas = {
  monedas: new Set(),
  transportes: new Set(),
  estados: new Set(),
  destinos: new Set()
};
let paquetesVisibles = [];
let gruposDestino = new Map();
let paqueteEnModal = null;

const els = {
  form: document.getElementById('form-busqueda'),
  estado: document.getElementById('resultados-estado'),
  grid: document.getElementById('resultados-grid'),
  contador: document.getElementById('contador-resultados'),
  resumenDestinos: document.getElementById('resumen-comparacion-destinos'),
  avisoPrecios: document.getElementById('aviso-precios'),
  barra: document.getElementById('barra-seleccion'),
  textoSeleccion: document.getElementById('texto-seleccion'),
  modal: document.getElementById('modal-detalle'),
  modalBody: document.getElementById('modal-body'),
  modalTitulo: document.getElementById('modal-titulo'),
  leadForm: document.getElementById('form-lead'),
  leadFaltantes: document.getElementById('lead-faltantes'),
  leadEstado: document.getElementById('lead-estado')
};

function valoresFiltroRapido() {
  return {
    empresa_id: document.getElementById('filtro-empresa').value,
    moneda: document.getElementById('filtro-moneda').value,
    transporte: document.getElementById('filtro-transporte').value,
    estado: document.getElementById('filtro-estado').value,
    orden: document.getElementById('filtro-orden').value
  };
}

function valoresBusqueda() {
  return {
    destino: document.getElementById('destino').value,
    fecha_desde: document.getElementById('fecha_desde').value,
    fecha_hasta: document.getElementById('fecha_hasta').value,
    pasajeros: document.getElementById('pasajeros').value,
    presupuesto_max: document.getElementById('presupuesto_max').value,
    tipo_paquete: document.getElementById('tipo_paquete').value
  };
}

function poblarSelect(select, valores, textoVacio) {
  if (!select) return;
  const actual = select.value;
  const unicos = [...new Set(valores.filter(Boolean))].sort((a, b) => String(a).localeCompare(String(b), 'es'));
  select.innerHTML = `<option value="">${escaparHTML(textoVacio)}</option>` +
    unicos.map((v) => `<option value="${escaparHTML(v)}">${escaparHTML(v)}</option>`).join('');
  if (unicos.includes(actual)) select.value = actual;
}

function empresaDe(id) {
  return empresasPorId.get(id) || null;
}

function nombreEmpresa(id) {
  return empresaDe(id)?.nombre || id || 'No informada';
}

function destinoBase(destino) {
  return String(destino || '').split(',')[0].trim();
}

function claveDestino(destino) {
  return destinoBase(destino)
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();
}

function poblarSugerenciasDestinos(paquetes) {
  paquetes.forEach((p) => {
    if (p.destino) opcionesConocidas.destinos.add(p.destino);
  });
  const datalist = document.getElementById('destinos-sugeridos');
  if (!datalist) return;
  const ordenados = [...opcionesConocidas.destinos].sort((a, b) => a.localeCompare(b, 'es'));
  datalist.innerHTML = ordenados.map((d) => `<option value="${escaparHTML(d)}"></option>`).join('');
}

/** Agrupa las ofertas visibles por destino para detectar comparaciones entre agencias. */
function agruparPorDestino(paquetes) {
  const grupos = new Map();
  paquetes.forEach((p) => {
    const clave = claveDestino(p.destino);
    if (!clave) return;
    if (!grupos.has(clave)) {
      grupos.set(clave, {
        destino: p.destino,
        destinoBase: destinoBase(p.destino),
        empresas: new Set(),
        paquetes: []
      });
    }
    const grupo = grupos.get(clave);
    grupo.empresas.add(p.empresaId);
    grupo.paquetes.push(p);
  });
  return grupos;
}

function resumenPrecioMinimo(paquetes) {
  const conPrecio = paquetes.filter((p) => p.precio != null && Number.isFinite(Number(p.precio)));
  if (!conPrecio.length) return '';
  const monedas = new Set(conPrecio.map((p) => String(p.moneda || '').toUpperCase()).filter(Boolean));
  if (monedas.size !== 1) return '';
  const menor = conPrecio.reduce((min, p) => (Number(p.precio) < Number(min.precio) ? p : min), conPrecio[0]);
  return `desde ${formatearPrecio(menor.precio, menor.moneda, '')}`;
}

function renderResumenDestinos(grupos) {
  if (!els.resumenDestinos) return;
  const comparables = [...grupos.values()].filter((g) => g.empresas.size >= 2);
  if (!comparables.length) {
    els.resumenDestinos.hidden = true;
    els.resumenDestinos.innerHTML = '';
    return;
  }
  els.resumenDestinos.hidden = false;
  els.resumenDestinos.innerHTML = '<span class="comparacion-destinos__titulo">Comparar por destino:</span>' +
    comparables.map((g) => {
      const desde = resumenPrecioMinimo(g.paquetes);
      const url = urlConBase(`comparador.html?destino=${encodeURIComponent(g.destinoBase)}`);
      return `
        <a class="destino-chip" href="${escaparHTML(url)}">
          <span>${escaparHTML(g.destinoBase)}</span>
          <span class="destino-chip__meta">${g.empresas.size} agencias${desde ? ` · ${escaparHTML(desde)}` : ''}</span>
        </a>`;
    }).join('');
}

function actualizarAccionComparar(grupos) {
  const boton = document.getElementById('btn-comparar-destino');
  if (!boton) return;
  const comparables = [...grupos.values()].filter((g) => g.empresas.size >= 2);
  const buscado = document.getElementById('destino').value.trim();
  const agenciasVisibles = new Set(paquetesVisibles.map((p) => p.empresaId).filter(Boolean)).size;

  if (comparables.length === 1) {
    const grupo = comparables[0];
    boton.hidden = false;
    boton.dataset.destino = grupo.destinoBase;
    boton.textContent = `Comparar ${grupo.empresas.size} agencias en ${grupo.destinoBase}`;
  } else if (buscado && agenciasVisibles >= 2) {
    boton.hidden = false;
    boton.dataset.destino = buscado;
    boton.textContent = `Comparar ${agenciasVisibles} agencias para "${buscado}"`;
  } else {
    boton.hidden = true;
    boton.textContent = 'Comparar precios del destino';
    delete boton.dataset.destino;
  }
}

async function cargarEmpresas() {
  try {
    const empresas = await listarEmpresas();
    empresas.forEach((e) => empresasPorId.set(e.id, e));
    const select = document.getElementById('filtro-empresa');
    const actual = select.value;
    select.innerHTML = '<option value="">Todas</option>' + empresas.map((e) =>
      `<option value="${escaparHTML(e.id)}">${escaparHTML(e.nombre || e.id)}</option>`).join('');
    if (empresas.some((e) => e.id === actual)) select.value = actual;
    if (paquetesVisibles.length) {
      els.grid.innerHTML = paquetesVisibles.map(plantillaTarjeta).join('');
    }
  } catch (error) {
    // El buscador sigue funcionando; el filtro por empresa queda deshabilitado.
    const select = document.getElementById('filtro-empresa');
    if (select) select.disabled = true;
  }
}

function filtrarPorValores(paquetes, rapidos) {
  return paquetes.filter((p) => {
    if (rapidos.empresa_id && p.empresaId !== rapidos.empresa_id) return false;
    if (rapidos.moneda && p.moneda.toUpperCase() !== rapidos.moneda.toUpperCase()) return false;
    if (rapidos.transporte && !p.transporte.toLowerCase().includes(rapidos.transporte.toLowerCase())) return false;
    if (rapidos.estado && p.disponibilidad !== rapidos.estado) return false;
    return true;
  });
}

async function cargarResultados() {
  const filtros = { ...valoresBusqueda(), ...valoresFiltroRapido() };
  mostrarEstado(els.estado, 'loading', 'Buscando paquetes…');
  els.grid.innerHTML = '';
  els.contador.textContent = 'Buscando…';

  try {
    const datos = await buscarPaquetes(filtros);
    const filtrados = filtrarPorValores(datos, valoresFiltroRapido());
    paquetesVisibles = filtrados;
    gruposDestino = agruparPorDestino(filtrados);
    actualizarAccionComparar(gruposDestino);
    renderResumenDestinos(gruposDestino);
    poblarSugerenciasDestinos(datos);

    datos.forEach((p) => {
      if (p.moneda) opcionesConocidas.monedas.add(p.moneda);
      if (p.transporte) opcionesConocidas.transportes.add(p.transporte);
      if (p.disponibilidad) opcionesConocidas.estados.add(p.disponibilidad);
    });
    poblarSelect(document.getElementById('filtro-moneda'), [...opcionesConocidas.monedas], 'Todas');
    poblarSelect(document.getElementById('filtro-transporte'), [...opcionesConocidas.transportes], 'Todos');
    poblarSelect(document.getElementById('filtro-estado'), [...opcionesConocidas.estados], 'Todas');

    const agencias = new Set(filtrados.map((p) => p.empresaId).filter(Boolean)).size;
    els.contador.textContent = `${filtrados.length} ${filtrados.length === 1 ? 'paquete' : 'paquetes'}` +
      (agencias > 1 ? ` · ${agencias} agencias` : '');
    if (!filtrados.length) {
      ocultarEstado(els.estado);
      mostrarEstado(els.estado, 'empty', 'No encontramos paquetes con esos criterios. Probá con otros filtros.');
      els.avisoPrecios.hidden = true;
      renderResumenDestinos(new Map());
      actualizarAccionComparar(new Map());
      return;
    }
    ocultarEstado(els.estado);
    els.avisoPrecios.hidden = false;
    els.grid.innerHTML = filtrados.map(plantillaTarjeta).join('');
  } catch (error) {
    paquetesVisibles = [];
    gruposDestino = new Map();
    renderResumenDestinos(gruposDestino);
    actualizarAccionComparar(gruposDestino);
    els.contador.textContent = 'Sin resultados';
    els.avisoPrecios.hidden = true;
    mostrarEstado(els.estado, 'error', error.message || 'No pudimos cargar los resultados.', {
      accion: 'Reintentar', onAccion: cargarResultados
    });
  }
}

function plantillaTarjeta(p) {
  const imagen = p.imagen || p.imagenes?.[0];
  const vigencia = vigenciaTexto(p);
  const enComparador = seleccion.has(p.id);
  const grupo = gruposDestino.get(claveDestino(p.destino));
  const puedeComparar = grupo && grupo.empresas.size >= 2;
  const enlaceComparar = puedeComparar
    ? `<a class="btn btn--ghost btn--sm" href="${urlConBase(`comparador.html?destino=${encodeURIComponent(grupo.destinoBase)}`)}">Comparar (${grupo.empresas.size})</a>`
    : '';
  const empresa = empresaDe(p.empresaId);
  const webEmpresa = empresa?.website
    ? ` · <a href="${escaparHTML(empresa.website)}" target="_blank" rel="noopener noreferrer">Web</a>`
    : '';
  return `
    <article class="promo-card">
      ${imagen ? `<img class="promo-img" src="${escaparHTML(imagen)}" alt="${escaparHTML(p.nombre)}" loading="lazy">` : ''}
      <div class="promo-body">
        <h3 class="promo-titulo">${escaparHTML(p.nombre || 'Paquete')}</h3>
        <div class="promo-empresa">Agencia: <strong>${escaparHTML(nombreEmpresa(p.empresaId))}</strong>${webEmpresa}</div>
        <div class="promo-meta">
          ${p.destino ? `<span>📍 ${escaparHTML(p.destino)}</span>` : ''}
          ${fechaSalidaTexto(p) ? `<span>📅 ${escaparHTML(fechaSalidaTexto(p))}</span>` : ''}
          ${duracionTexto(p) ? `<span>⏱️ ${escaparHTML(duracionTexto(p))}</span>` : ''}
          ${p.transporte ? `<span>🚆 ${escaparHTML(p.transporte)}</span>` : ''}
        </div>
        ${p.disponibilidad ? `<span class="badge">${escaparHTML(p.disponibilidad)}</span>` : ''}
        ${vigencia ? `<span class="badge badge--${vigencia === 'Vigente' ? 'activa' : 'pausada'}">${vigencia}</span>` : ''}
        <div class="promo-precio">${formatearPrecio(p.precio, p.moneda, p.basePrecio)}</div>
        ${p.impuestosNota ? `<p class="promo-nota">${escaparHTML(p.impuestosNota)}</p>` : ''}
        <div class="promo-botones">
          <button type="button" class="btn btn--ghost btn--sm" data-detalle="${escaparHTML(p.id)}">Ver detalle</button>
          <button type="button" class="btn btn--primary btn--sm" data-seleccionar="${escaparHTML(p.id)}" ${enComparador ? 'disabled' : ''}>
            ${enComparador ? 'Agregado' : 'Seleccionar'}
          </button>
          ${enlaceComparar}
        </div>
      </div>
    </article>`;
}

function actualizarBarra() {
  const n = seleccion.size;
  els.barra.hidden = n === 0;
  els.textoSeleccion.textContent = `${n} de ${MAX_SELECCION} paquetes seleccionados`;
  document.querySelectorAll('[data-seleccionar]').forEach((boton) => {
    boton.disabled = seleccion.has(boton.dataset.seleccionar);
    boton.textContent = seleccion.has(boton.dataset.seleccionar) ? 'Agregado' : 'Seleccionar';
  });
}

function agregarSeleccion(id) {
  if (seleccion.has(id)) return;
  if (seleccion.size >= MAX_SELECCION) {
    const aviso = `Podés seleccionar hasta ${MAX_SELECCION} paquetes. Quitá uno para agregar otro.`;
    mostrarEstado(els.estado, 'info', aviso);
    els.textoSeleccion.textContent = `${seleccion.size} de ${MAX_SELECCION} (máximo alcanzado — tocá "Vaciar" o compará)`;
    return;
  }
  seleccion.add(id);
  actualizarBarra();
}

function idsSeleccionados() {
  return [...seleccion].join(',');
}

function abrirComparador() {
  if (seleccion.size < 2) {
    mostrarEstado(els.estado, 'info', 'Elegí al menos dos paquetes para comparar.');
    return;
  }
  window.location.assign(urlConBase(`comparador.html?ids=${encodeURIComponent(idsSeleccionados())}`));
}

function abrirCotizacion() {
  if (!seleccion.size) return;
  window.location.assign(urlConBase(`cotizacion.html?ids=${encodeURIComponent(idsSeleccionados())}`));
}

// ─── Modal de detalle ────────────────────────────────────────
async function abrirDetalle(id) {
  paqueteEnModal = null;
  els.modalTitulo.textContent = 'Detalle del paquete';
  mostrarEstado(els.modalBody, 'loading', 'Cargando detalle…');
  els.modal.showModal();

  try {
    const paquete = await obtenerPaquete(id);
    let empresa = null;
    if (paquete.empresaId) {
      try { empresa = await obtenerEmpresa(paquete.empresaId); } catch (_) { empresa = null; }
    }
    paqueteEnModal = paquete;
    els.modalTitulo.textContent = paquete.nombre || 'Detalle del paquete';
    const vigencia = [
      paquete.vigenciaDesde ? `Desde ${formatearFechaSegura(paquete.vigenciaDesde)}` : '',
      paquete.vigenciaHasta ? `Hasta ${formatearFechaSegura(paquete.vigenciaHasta)}` : ''
    ].filter(Boolean).join(' · ');

    els.modalBody.innerHTML = `
      ${plantillaEmpresa(empresa, paquete)}
      <div class="aviso">Precios, disponibilidad y condiciones informados por la empresa. Verificá vigencia antes de contratar.</div>
      <div class="detalle-grid">
        <section class="detalle-seccion"><h3>Salida y duración</h3>
          <p><strong>Destino:</strong> ${escaparHTML(paquete.destino) || 'No informado'}</p>
          <p><strong>Fecha de salida:</strong> ${escaparHTML(fechaSalidaTexto(paquete)) || 'No informada'}</p>
          <p><strong>Duración:</strong> ${escaparHTML(duracionTexto(paquete)) || 'No informada'}</p>
          <p><strong>Transporte:</strong> ${escaparHTML(paquete.transporte) || 'No informado'}</p>
          <p><strong>Alojamiento:</strong> ${escaparHTML(paquete.hotel || paquete.alojamiento) || 'No informado'}</p>
        </section>
        <section class="detalle-seccion"><h3>Precio y vigencia</h3>
          <p><strong>Precio:</strong> ${formatearPrecio(paquete.precio, paquete.moneda, paquete.basePrecio)}</p>
          <p><strong>Disponibilidad:</strong> ${escaparHTML(paquete.disponibilidad) || 'No informada'}</p>
          <p><strong>Vigencia:</strong> ${escaparHTML(vigencia) || 'No informada'}</p>
          ${plantillaComision(paquete)}
          ${paquete.impuestosNota ? `<p><strong>Impuestos y tasas:</strong> ${escaparHTML(paquete.impuestosNota)}</p>` : ''}
          ${paquete.financiacion ? `<p><strong>Financiación:</strong> ${escaparHTML(paquete.financiacion)}</p>` : ''}
        </section>
      </div>
      ${paquete.descripcion ? `<section class="detalle-seccion"><h3>Descripción</h3>${multilinea(paquete.descripcion)}</section>` : ''}
      ${paquete.itinerario ? `<section class="detalle-seccion"><h3>Itinerario</h3>${multilinea(paquete.itinerario)}</section>` : ''}
      <div class="detalle-grid">
        <section class="detalle-seccion"><h3>Incluye</h3>${multilinea(paquete.incluye)}</section>
        <section class="detalle-seccion"><h3>No incluye</h3>${multilinea(paquete.excluye)}</section>
      </div>
      <section class="detalle-seccion"><h3>Cancelación</h3>${multilinea(paquete.cancelacion)}</section>
    `;
  } catch (error) {
    paqueteEnModal = null;
    mostrarEstado(els.modalBody, 'error', error.message || 'No se pudo cargar el detalle.', {
      accion: 'Reintentar', onAccion: () => abrirDetalle(id)
    });
  }
}

function formatearFechaSegura(valor) {
  const fecha = new Date(valor);
  return Number.isNaN(fecha.getTime()) ? valor : new Intl.DateTimeFormat('es-AR').format(fecha);
}

function plantillaEmpresa(empresa, paquete) {
  const nombre = empresa?.nombre || paquete.empresaId || 'No informada';
  const enlaces = [];
  if (empresa?.website) {
    enlaces.push(`<a href="${escaparHTML(empresa.website)}" target="_blank" rel="noopener noreferrer">Sitio oficial</a>`);
  }
  if (paquete.urlOrigen) {
    enlaces.push(`<a href="${escaparHTML(paquete.urlOrigen)}" target="_blank" rel="noopener noreferrer">Ver oferta en agencia</a>`);
  }
  return `<p><strong>Empresa:</strong> ${escaparHTML(nombre)}${enlaces.length ? ` · ${enlaces.join(' · ')}` : ''}</p>`;
}

function plantillaComision(paquete) {
  // La comisión solo existe si la API la devuelve para el usuario autenticado.
  if (!isLoggedIn() || paquete.comisionPorcentaje == null) return '';
  return `<p><strong>Comisión:</strong> ${escaparHTML(paquete.comisionPorcentaje)}%</p>`;
}

// ─── Lead ────────────────────────────────────────────────────
const CAMPOS_LEAD = [
  { campo: 'nombre', etiqueta: 'Nombre y apellido' },
  { campo: 'email', etiqueta: 'Email' },
  { campo: 'mensaje', etiqueta: 'Mensaje' }
];

async function enviarConsulta(ev) {
  ev.preventDefault();
  const faltantes = validarObligatorios(els.leadForm, CAMPOS_LEAD);
  mostrarFaltantes(els.leadFaltantes, faltantes);
  if (faltantes.length) return;

  const boton = document.getElementById('btn-enviar-lead');
  boton.disabled = true;
  mostrarEstado(els.leadEstado, 'loading', 'Enviando consulta…');
  try {
    const datos = Object.fromEntries(new FormData(els.leadForm).entries());
    await enviarLead(datos);
    els.leadForm.reset();
    marcarFaltantes(els.leadForm, []);
    mostrarEstado(els.leadEstado, 'info', 'Consulta enviada. Te vamos a contactar por el medio indicado.');
  } catch (error) {
    if (error instanceof ApiError && error.camposFaltantes?.length) {
      mostrarFaltantes(els.leadFaltantes, error.camposFaltantes);
    }
    mostrarEstado(els.leadEstado, 'error', error.message || 'No se pudo enviar la consulta.');
  } finally {
    boton.disabled = false;
  }
}

function configurarNav() {
  if (isLoggedIn()) {
    document.getElementById('nav-login').hidden = true;
    const panel = document.getElementById('nav-panel');
    if (getUsuario()?.rol === 'empresa') panel.hidden = false;
  }
}

async function init() {
  iniciarShell();
  configurarNav();

  els.form.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    await cargarResultados();
    document.getElementById('resultados')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
  document.getElementById('btn-limpiar-busqueda').addEventListener('click', () => {
    els.form.reset();
    document.querySelectorAll('.filtros-rapidos select').forEach((s) => { s.value = ''; });
    document.getElementById('filtro-orden').value = 'fecha_salida';
    cargarResultados();
  });
  document.querySelectorAll('.filtros-rapidos select').forEach((s) => {
    s.addEventListener('change', cargarResultados);
  });
  document.getElementById('btn-recargar').addEventListener('click', cargarResultados);
  document.getElementById('btn-comparar-destino').addEventListener('click', (ev) => {
    const destino = ev.currentTarget.dataset.destino;
    if (!destino) return;
    window.location.assign(urlConBase(`comparador.html?destino=${encodeURIComponent(destino)}`));
  });

  els.grid.addEventListener('click', (ev) => {
    const detalle = ev.target.closest('[data-detalle]');
    const seleccionar = ev.target.closest('[data-seleccionar]');
    if (detalle) abrirDetalle(detalle.dataset.detalle);
    if (seleccionar) agregarSeleccion(seleccionar.dataset.seleccionar);
  });

  document.getElementById('btn-cerrar-modal').addEventListener('click', () => els.modal.close());
  document.getElementById('btn-detalle-comparar').addEventListener('click', () => {
    if (paqueteEnModal) agregarSeleccion(paqueteEnModal.id);
  });
  document.getElementById('btn-detalle-cotizar').addEventListener('click', () => {
    if (!paqueteEnModal) return;
    seleccion.clear();
    seleccion.add(paqueteEnModal.id);
    actualizarBarra();
    abrirCotizacion();
  });

  document.getElementById('btn-comparar').addEventListener('click', abrirComparador);
  document.getElementById('btn-cotizar').addEventListener('click', abrirCotizacion);
  document.getElementById('btn-vaciar-seleccion').addEventListener('click', () => {
    seleccion.clear();
    actualizarBarra();
    cargarResultados();
  });

  els.leadForm.addEventListener('submit', enviarConsulta);

  // Cargar empresas primero permite mostrar el nombre de la agencia en las tarjetas.
  await cargarEmpresas();
  await cargarResultados();

  const detalleSolicitado = new URLSearchParams(window.location.search).get('detalle');
  if (detalleSolicitado) abrirDetalle(detalleSolicitado);
}

init();
