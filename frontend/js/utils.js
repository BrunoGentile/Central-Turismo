// Utilidades compartidas: formateo, estados de UI, validación y navegación.
// No contiene datos de negocio (precios, disponibilidad, comisiones ni condiciones).

export function escaparHTML(texto) {
  const div = document.createElement('div');
  div.textContent = texto == null ? '' : String(texto);
  return div.innerHTML;
}

export function normalizarTexto(texto) {
  return texto == null ? '' : String(texto).trim();
}

export function formatearPrecio(precio, moneda = '', base = 'por persona') {
  if (precio === null || precio === undefined || precio === '') return 'Consultar';
  const numero = typeof precio === 'number' ? precio : Number(String(precio).replace(',', '.'));
  if (!Number.isFinite(numero)) return escaparHTML(precio);

  const codigo = normalizarTexto(moneda).toUpperCase();
  let textoPrecio;
  if (codigo.length === 3) {
    try {
      textoPrecio = new Intl.NumberFormat('es-AR', {
        style: 'currency', currency: codigo, maximumFractionDigits: 2
      }).format(numero);
    } catch (_) {
      textoPrecio = `${numero.toLocaleString('es-AR')} ${codigo}`;
    }
  } else {
    textoPrecio = numero.toLocaleString('es-AR');
  }

  const b = normalizarTexto(base).toLowerCase();
  return b && b !== 'por persona' ? `${textoPrecio} ${escaparHTML(b)}` : textoPrecio;
}

export function mesNombre(numero) {
  const n = Number(numero);
  if (!Number.isInteger(n) || n < 1 || n > 12) return '';
  return new Intl.DateTimeFormat('es-AR', { month: 'long' }).format(new Date(2020, n - 1, 1));
}

export function formatearFecha(valor, opciones = { dia: '2-digit', mes: 'short', anio: 'numeric' }) {
  const texto = normalizarTexto(valor);
  if (!texto) return '';
  const fecha = new Date(texto.length === 7 ? `${texto}-01` : texto);
  if (Number.isNaN(fecha.getTime())) return escaparHTML(texto);
  const fmt = {};
  if (opciones.dia) fmt.day = '2-digit';
  if (opciones.mes) fmt.month = 'short';
  if (opciones.anio) fmt.year = 'numeric';
  return new Intl.DateTimeFormat('es-AR', fmt).format(fecha);
}

export function fechaSalidaTexto(paquete) {
  if (!paquete) return '';
  if (paquete.fechaSalida) return formatearFecha(paquete.fechaSalida);
  if (paquete.mesSalida && paquete.anioSalida) {
    const mes = mesNombre(paquete.mesSalida);
    return mes ? `${mes.charAt(0).toUpperCase()}${mes.slice(1)} ${paquete.anioSalida}` : String(paquete.anioSalida);
  }
  return '';
}

export function duracionTexto(paquete) {
  if (!paquete) return '';
  const partes = [];
  if (paquete.duracionDias != null) partes.push(`${paquete.duracionDias} ${paquete.duracionDias === 1 ? 'día' : 'días'}`);
  if (paquete.duracionNoches != null) partes.push(`${paquete.duracionNoches} ${paquete.duracionNoches === 1 ? 'noche' : 'noches'}`);
  return partes.join(' / ');
}

/** Estado de vigencia calculado con fechas que vienen de la API. */
export function vigenciaTexto(paquete) {
  if (!paquete) return '';
  const hoy = new Date().toISOString().slice(0, 10);
  if (paquete.vigenciaHasta && paquete.vigenciaHasta < hoy) return 'Vencida';
  if (paquete.vigenciaDesde && paquete.vigenciaDesde > hoy) return 'Próxima';
  if (paquete.vigenciaDesde || paquete.vigenciaHasta) return 'Vigente';
  return '';
}

export function multilinea(texto, clase = 'texto-multilinea') {
  const valor = normalizarTexto(texto);
  return valor ? `<div class="${clase}">${escaparHTML(valor)}</div>` : '<span class="dato-vacio">No informado</span>';
}

// ─── Estados de carga / error / vacío ─────────────────────────
export function mostrarEstado(container, tipo, mensaje = '', opciones = {}) {
  if (!container) return;
  const iconos = { loading: '⏳', error: '⚠️', empty: '📭', info: 'ℹ️' };
  const clases = { loading: 'estado-loading', error: 'estado-error', empty: 'estado-vacio', info: 'estado-info' };
  const rol = tipo === 'error' ? 'alert' : 'status';
  const accion = opciones.accion
    ? `<button type="button" class="btn btn--ghost" data-estado-accion>${escaparHTML(opciones.accion)}</button>`
    : '';
  container.innerHTML = `
    <div class="estado ${clases[tipo] || ''}" role="${rol}" aria-live="polite">
      <span class="estado-icono" aria-hidden="true">${iconos[tipo] || ''}</span>
      <p class="estado-texto">${escaparHTML(mensaje)}</p>
      ${accion}
    </div>`;
  if (opciones.onAccion) {
    container.querySelector('[data-estado-accion]')?.addEventListener('click', opciones.onAccion);
  }
}

export function ocultarEstado(container) {
  if (container) container.innerHTML = '';
}

// ─── Validación ───────────────────────────────────────────────
export function marcarFaltantes(form, camposFaltantes) {
  if (!form) return;
  form.querySelectorAll('[aria-invalid]').forEach((el) => el.removeAttribute('aria-invalid'));
  form.querySelectorAll('.campo-invalido').forEach((el) => el.classList.remove('campo-invalido'));
  camposFaltantes.forEach((item) => {
    const campo = typeof item === 'string' ? item : (item.campo || item.id);
    if (!campo) return;
    const elemento = form.querySelector(`[name="${CSS.escape(campo)}"], #${CSS.escape(campo)}`);
    if (elemento) {
      elemento.classList.add('campo-invalido');
      elemento.setAttribute('aria-invalid', 'true');
    }
  });
}

export function validarObligatorios(form, campos) {
  const faltantes = [];
  campos.forEach(({ campo, id, etiqueta, label }) => {
    const clave = campo || id;
    const elemento = form.querySelector(`[name="${CSS.escape(clave)}"], #${CSS.escape(clave)}`);
    if (!elemento) return;
    if (!normalizarTexto(elemento.value)) {
      faltantes.push({ campo: clave, etiqueta: etiqueta || label || clave });
    }
  });
  marcarFaltantes(form, faltantes);
  return faltantes;
}

export function mostrarFaltantes(container, faltantes) {
  if (!container) return;
  if (!faltantes.length) {
    container.innerHTML = '';
    container.hidden = true;
    return;
  }
  container.hidden = false;
  const items = faltantes.map((f) => {
    const etiqueta = typeof f === 'string' ? f : (f.etiqueta || f.campo);
    return `<li>${escaparHTML(etiqueta)}</li>`;
  }).join('');
  container.innerHTML = `
    <div class="aviso aviso-error" role="alert">
      <strong>Revisá los campos obligatorios:</strong>
      <ul>${items}</ul>
    </div>`;
}

// ─── Navegación / shell ───────────────────────────────────────
export function iniciarShell() {
  const anio = document.getElementById('footer-year');
  if (anio) anio.textContent = String(new Date().getFullYear());

  const boton = document.querySelector('.nav-toggle');
  const nav = document.getElementById('main-nav');
  if (boton && nav) {
    const cerrar = () => {
      nav.classList.remove('nav--abierta');
      boton.setAttribute('aria-expanded', 'false');
    };
    boton.addEventListener('click', () => {
      const abierta = nav.classList.toggle('nav--abierta');
      boton.setAttribute('aria-expanded', String(abierta));
    });
    nav.addEventListener('click', (ev) => {
      if (ev.target.closest('a')) cerrar();
    });
    document.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') cerrar();
    });
  }
}

export function generarId(prefix = 'id') {
  return `${prefix}_${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
}
