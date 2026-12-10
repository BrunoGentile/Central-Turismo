import { buscarPaquetes, listarEmpresas, isLoggedIn, getUsuario, urlConBase } from './api.js';
import {
  escaparHTML, formatearPrecio, fechaSalidaTexto, duracionTexto, vigenciaTexto,
  multilinea, mostrarEstado, ocultarEstado, iniciarShell
} from './utils.js';

const MAX = 3;
let paquetes = [];
const empresas = new Map();
const destinosSugeridos = new Set();
let destinoComparado = '';

const estado = document.getElementById('comparador-estado');
const contenedor = document.getElementById('comparacionContainer');
const agenciasDestino = document.getElementById('agencias-destino');
const formDestino = document.getElementById('form-comparador-destino');
const inputDestino = document.getElementById('comp-destino');
const descripcion = document.getElementById('comparador-descripcion');
const selectores = [1, 2, 3].map((n) => document.getElementById(`sel${n}`));

function idsDeURL() {
  const valor = new URLSearchParams(window.location.search).get('ids') || '';
  return valor.split(',').filter(Boolean).slice(0, MAX);
}

function destinoDeURL() {
  return String(new URLSearchParams(window.location.search).get('destino') || '').trim();
}

function empresaDe(id) {
  return empresas.get(id) || null;
}

function nombreEmpresa(id) {
  return empresaDe(id)?.nombre || id || 'No informada';
}

function precioNumerico(p) {
  const n = Number(p?.precio);
  return Number.isFinite(n) ? n : Infinity;
}

function ordenarPorPrecio(lista) {
  return [...lista].sort((a, b) => {
    const monedaA = String(a.moneda || '');
    const monedaB = String(b.moneda || '');
    if (monedaA !== monedaB) return monedaA.localeCompare(monedaB);
    return precioNumerico(a) - precioNumerico(b);
  });
}

function poblarSugerencias(lista) {
  lista.forEach((p) => { if (p.destino) destinosSugeridos.add(p.destino); });
  const datalist = document.getElementById('comp-destinos-sugeridos');
  if (!datalist) return;
  const ordenados = [...destinosSugeridos].sort((a, b) => a.localeCompare(b, 'es'));
  datalist.innerHTML = ordenados.map((d) => `<option value="${escaparHTML(d)}"></option>`).join('');
}

function seleccionados() {
  return selectores.map((s) => s.value).filter(Boolean);
}

function idsUnicos() {
  return [...new Set(seleccionados())].slice(0, MAX);
}

function actualizarOpcionesSelectores() {
  const elegidos = new Set(seleccionados());
  selectores.forEach((sel) => {
    const actual = sel.value;
    [...sel.options].forEach((opt) => {
      if (!opt.value) return;
      opt.disabled = opt.value !== actual && elegidos.has(opt.value);
    });
  });
}

function poblarSelectores(preseleccion) {
  selectores.forEach((sel, idx) => {
    sel.disabled = !paquetes.length;
    sel.innerHTML = '<option value="">-- Seleccionar --</option>' + paquetes.map((p) => {
      const precio = formatearPrecio(p.precio, p.moneda, '');
      const etiqueta = `${p.nombre} · ${nombreEmpresa(p.empresaId)} (${precio})`;
      return `<option value="${escaparHTML(p.id)}">${escaparHTML(etiqueta)}</option>`;
    }).join('');
    if (preseleccion[idx] && paquetes.some((p) => p.id === preseleccion[idx])) {
      sel.value = preseleccion[idx];
    }
  });
  actualizarOpcionesSelectores();
}

function renderAgenciasDestino() {
  if (!agenciasDestino) return;
  if (!paquetes.length || (!destinoComparado && paquetes.length > 8)) {
    agenciasDestino.hidden = true;
    agenciasDestino.innerHTML = '';
    return;
  }

  const activos = new Set(idsUnicos());
  const totalAgencias = new Set(paquetes.map((p) => p.empresaId).filter(Boolean)).size;
  agenciasDestino.hidden = false;
  agenciasDestino.innerHTML = `
    <div class="agencias-destino__header">
      <h2 class="agencias-destino__titulo">${destinoComparado ? `Agencias con ofertas en ${escaparHTML(destinoComparado)}` : 'Ofertas disponibles por agencia'}</h2>
      <span class="agencias-destino__subtitulo">${paquetes.length} ofertas de ${totalAgencias} ${totalAgencias === 1 ? 'agencia' : 'agencias'} · Elegí hasta ${MAX} para comparar (${activos.size}/${MAX})</span>
    </div>
    <div class="agencias-destino__lista">
      ${paquetes.map((p) => {
        const activa = activos.has(p.id);
        const emp = empresaDe(p.empresaId);
        const llena = !activa && activos.size >= MAX;
        return `
          <div class="agencia-oferta${activa ? ' agencia-oferta--activa' : ''}">
            <div class="agencia-oferta__nombre">${escaparHTML(nombreEmpresa(p.empresaId))}</div>
            <div class="agencia-oferta__paquete">${escaparHTML(p.nombre)}${!destinoComparado && p.destino ? ` · ${escaparHTML(p.destino)}` : ''}</div>
            <div class="agencia-oferta__precio">${formatearPrecio(p.precio, p.moneda, p.basePrecio)}</div>
            <div class="promo-meta">
              ${duracionTexto(p) ? `<span>⏱️ ${escaparHTML(duracionTexto(p))}</span>` : ''}
              ${p.transporte ? `<span>🚆 ${escaparHTML(p.transporte)}</span>` : ''}
            </div>
            <div class="agencia-oferta__acciones">
              <button type="button" class="btn ${activa ? 'btn--ghost' : 'btn--primary'} btn--sm" data-toggle-paquete="${escaparHTML(p.id)}" ${llena ? 'disabled' : ''}>
                ${activa ? 'Quitar' : (llena ? 'Máx. 3' : 'Comparar')}
              </button>
              ${emp?.website ? `<a class="btn btn--ghost btn--sm" href="${escaparHTML(emp.website)}" target="_blank" rel="noopener noreferrer">Web</a>` : ''}
            </div>
          </div>`;
      }).join('')}
    </div>`;
}

function renderComparacion() {
  actualizarOpcionesSelectores();
  renderAgenciasDestino();

  const ids = idsUnicos();
  if (ids.length < 2) {
    contenedor.innerHTML = '';
    const msg = paquetes.length >= 2
      ? 'Elegí al menos dos paquetes diferentes para comparar.'
      : 'Este destino tiene una sola oferta publicada por ahora. Probá con otro destino para comparar.';
    mostrarEstado(contenedor, 'empty', msg);
    return;
  }
  const items = ids.map((id) => paquetes.find((p) => p.id === id)).filter(Boolean);
  if (items.length < 2) {
    contenedor.innerHTML = '';
    mostrarEstado(contenedor, 'empty', 'Elegí al menos dos paquetes diferentes para comparar.');
    return;
  }
  ocultarEstado(contenedor);

  const monedas = new Set(items.map((p) => String(p.moneda || '')).filter(Boolean));
  const mismaMoneda = monedas.size <= 1;
  const mejor = mismaMoneda
    ? items.reduce((min, p) => (precioNumerico(p) < precioNumerico(min) ? p : min), items[0])
    : null;
  const agenciasEnComparacion = new Set(items.map((p) => p.empresaId).filter(Boolean)).size;
  const resumen = mejor
    ? `<div class="comparacion-resumen">
        <div class="comparacion-resumen__texto">
          <strong>${destinoComparado ? `Comparación en ${escaparHTML(destinoComparado)}` : 'Comparación de precios'}</strong>
          <span>${items.length} opciones de ${agenciasEnComparacion} ${agenciasEnComparacion === 1 ? 'agencia' : 'agencias'}</span>
        </div>
        <span class="badge badge--mejor">Mejor precio: ${formatearPrecio(mejor.precio, mejor.moneda, '')} · ${escaparHTML(nombreEmpresa(mejor.empresaId))}</span>
      </div>`
    : '';

  contenedor.innerHTML = `
    ${resumen}
    <div class="comparacion-grid">
      ${items.map((p) => {
        const emp = empresaDe(p.empresaId);
        const esMejor = mejor && p.id === mejor.id;
        const diferencia = mejor ? precioNumerico(p) - precioNumerico(mejor) : 0;
        const textoDiferencia = Number.isFinite(diferencia) && diferencia > 0
          ? `<span class="comp-ahorro">+ ${formatearPrecio(diferencia, p.moneda, '')} vs. mejor precio</span>`
          : '';
        const linkAgencia = emp?.website
          ? ` · <a href="${escaparHTML(emp.website)}" target="_blank" rel="noopener noreferrer">Sitio oficial</a>`
          : '';
        return `
        <article class="comp-card${esMejor ? ' comp-card--mejor' : ''}">
          <div class="comp-header">${escaparHTML(p.nombre)}${esMejor ? '<span class="badge badge--mejor">Mejor precio</span>' : ''}</div>
          <div class="comp-body">
            <div class="comp-item"><span class="comp-label">Agencia / Empresa</span><span class="comp-valor">${escaparHTML(nombreEmpresa(p.empresaId))}${linkAgencia}</span></div>
            <div class="comp-item"><span class="comp-label">Destino</span><span class="comp-valor">${escaparHTML(p.destino) || 'No informado'}</span></div>
            <div class="comp-item"><span class="comp-label">Fecha de salida</span><span class="comp-valor">${escaparHTML(fechaSalidaTexto(p)) || 'No informada'}</span></div>
            <div class="comp-item"><span class="comp-label">Duración</span><span class="comp-valor">${escaparHTML(duracionTexto(p)) || 'No informada'}</span></div>
            <div class="comp-item"><span class="comp-label">Transporte</span><span class="comp-valor">${escaparHTML(p.transporte) || 'No informado'}</span></div>
            <div class="comp-item"><span class="comp-label">Alojamiento</span><span class="comp-valor">${escaparHTML(p.hotel || p.alojamiento) || 'No informado'}</span></div>
            <div class="comp-item"><span class="comp-label">Régimen de comidas</span><span class="comp-valor">${escaparHTML(p.comidas) || 'No informado'}</span></div>
            <div class="comp-item"><span class="comp-label">Precio informado</span><span class="comp-valor comp-precio">${formatearPrecio(p.precio, p.moneda, p.basePrecio)}</span>${textoDiferencia}</div>
            <div class="comp-item"><span class="comp-label">Tasas e impuestos</span><span class="comp-valor">${escaparHTML(p.impuestosNota) || 'No informado'}</span></div>
            <div class="comp-item"><span class="comp-label">Financiación</span><span class="comp-valor">${escaparHTML(p.financiacion) || 'No informada'}</span></div>
            <div class="comp-item"><span class="comp-label">Disponibilidad</span><span class="comp-valor">${escaparHTML(p.disponibilidad) || 'No informada'}</span></div>
            <div class="comp-item"><span class="comp-label">Vigencia</span><span class="comp-valor">${escaparHTML(vigenciaTexto(p)) || 'No informada'}</span></div>
            <div class="comp-item"><span class="comp-label">Incluye</span><span class="comp-valor">${multilinea(p.incluye)}</span></div>
            <div class="comp-item"><span class="comp-label">No incluye</span><span class="comp-valor">${multilinea(p.excluye)}</span></div>
            <div class="comp-item"><span class="comp-label">Cancelación</span><span class="comp-valor">${multilinea(p.cancelacion)}</span></div>
            <div class="form-actions">
              <a class="btn btn--ghost btn--sm" href="${urlConBase(`index.html?detalle=${encodeURIComponent(p.id)}#resultados`)}">Ver detalle</a>
              ${p.urlOrigen ? `<a class="btn btn--ghost btn--sm" href="${escaparHTML(p.urlOrigen)}" target="_blank" rel="noopener noreferrer">Ver en agencia</a>` : ''}
              <button type="button" class="btn btn--primary btn--sm" data-quitar="${escaparHTML(p.id)}">Quitar</button>
            </div>
          </div>
        </article>`;
      }).join('')}
    </div>
    <p class="aviso">Los precios se muestran en la moneda y base informadas por cada empresa. No se sumaron ni homogeneizaron. La comparación de precios es válida cuando todos los paquetes están en la misma moneda.</p>
  `;
}

function actualizarURLDestino(destino) {
  try {
    const url = new URL(window.location.href);
    url.searchParams.delete('ids');
    if (destino) url.searchParams.set('destino', destino);
    else url.searchParams.delete('destino');
    window.history.replaceState({}, '', url.toString());
  } catch (_) { /* noop */ }
}

async function cargarPaquetesParaComparar(destino, preseleccion = []) {
  destinoComparado = String(destino || '').trim();
  if (inputDestino) inputDestino.value = destinoComparado;
  if (descripcion) {
    descripcion.textContent = destinoComparado
      ? `Comparando precios y condiciones de las agencias que ofrecen ${destinoComparado} (hasta ${MAX} paquetes en paralelo).`
      : `Buscá un destino o elegí hasta tres paquetes de distintas agencias para verlos lado a lado.`;
  }

  mostrarEstado(estado, 'loading', 'Cargando paquetes para comparar…');
  contenedor.innerHTML = '';
  if (agenciasDestino) agenciasDestino.hidden = true;

  try {
    const filtros = destinoComparado ? { destino: destinoComparado } : {};
    const [lista, companias] = await Promise.all([
      buscarPaquetes(filtros),
      empresas.size ? Promise.resolve([]) : listarEmpresas().catch(() => [])
    ]);
    companias.forEach((e) => empresas.set(e.id, e));
    paquetes = ordenarPorPrecio(lista);
    poblarSugerencias(paquetes);

    if (!paquetes.length) {
      const mensaje = destinoComparado
        ? `No encontramos paquetes publicados para "${destinoComparado}". Probá con otro destino.`
        : 'No hay paquetes publicados disponibles para comparar.';
      mostrarEstado(estado, 'empty', mensaje);
      poblarSelectores([]);
      return;
    }

    ocultarEstado(estado);
    let iniciales = [];
    if (preseleccion.length) {
      const idsValidos = new Set(paquetes.map((p) => p.id));
      iniciales = preseleccion.filter((id) => idsValidos.has(id));
      if (iniciales.length < preseleccion.length) {
        mostrarEstado(estado, 'info', 'Algún paquete del enlace ya no está disponible y fue quitado.');
      }
    } else if (destinoComparado) {
      iniciales = paquetes.slice(0, MAX).map((p) => p.id);
      if (paquetes.length > MAX) {
        mostrarEstado(estado, 'info', `Encontramos ${paquetes.length} ofertas para ${destinoComparado}. Mostramos las ${MAX} más económicas y podés cambiar cualquiera desde la lista de agencias.`);
      }
    }

    poblarSelectores(iniciales);
    renderComparacion();
  } catch (error) {
    mostrarEstado(estado, 'error', error.message || 'No se pudieron cargar los paquetes.', {
      accion: 'Reintentar', onAccion: () => cargarPaquetesParaComparar(destinoComparado, preseleccion)
    });
  }
}

function togglePaqueteEnComparador(id) {
  const existente = selectores.find((s) => s.value === id);
  if (existente) {
    existente.value = '';
    ocultarEstado(estado);
    renderComparacion();
    return;
  }
  const libre = selectores.find((s) => !s.value);
  if (!libre) {
    mostrarEstado(estado, 'info', `El comparador admite hasta ${MAX} paquetes. Quitá uno para agregar otro.`);
    return;
  }
  libre.value = id;
  ocultarEstado(estado);
  renderComparacion();
}

function init() {
  iniciarShell();
  if (isLoggedIn()) {
    document.getElementById('nav-login').hidden = true;
    if (getUsuario()?.rol === 'empresa') document.getElementById('nav-panel').hidden = false;
  }

  // Cargar sugerencias globales de destinos en segundo plano
  buscarPaquetes({}).then(poblarSugerencias).catch(() => {});

  const destinoInicial = destinoDeURL();
  const idsIniciales = idsDeURL();
  cargarPaquetesParaComparar(destinoInicial, idsIniciales);

  formDestino?.addEventListener('submit', (ev) => {
    ev.preventDefault();
    const d = inputDestino.value.trim();
    actualizarURLDestino(d);
    cargarPaquetesParaComparar(d, []);
  });

  document.getElementById('btn-ver-todos')?.addEventListener('click', () => {
    inputDestino.value = '';
    actualizarURLDestino('');
    cargarPaquetesParaComparar('', []);
  });

  selectores.forEach((sel) => {
    sel.addEventListener('change', renderComparacion);
  });

  agenciasDestino?.addEventListener('click', (ev) => {
    const boton = ev.target.closest('[data-toggle-paquete]');
    if (boton) togglePaqueteEnComparador(boton.dataset.togglePaquete);
  });

  document.getElementById('btn-comparar').addEventListener('click', renderComparacion);
  document.getElementById('btn-cotizar').addEventListener('click', () => {
    const ids = idsUnicos();
    if (!ids.length) {
      mostrarEstado(estado, 'info', 'Seleccioná al menos un paquete para cotizar.');
      return;
    }
    window.location.assign(urlConBase(`cotizacion.html?ids=${encodeURIComponent(ids.join(','))}`));
  });
  document.getElementById('btn-limpiar').addEventListener('click', () => {
    selectores.forEach((s) => { s.value = ''; });
    renderComparacion();
  });
  contenedor.addEventListener('click', (ev) => {
    const boton = ev.target.closest('[data-quitar]');
    if (!boton) return;
    const indice = selectores.findIndex((s) => s.value === boton.dataset.quitar);
    if (indice >= 0) selectores[indice].value = '';
    ocultarEstado(estado);
    renderComparacion();
  });
}

init();
