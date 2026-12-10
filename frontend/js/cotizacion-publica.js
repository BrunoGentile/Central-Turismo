import { obtenerCotizacionPublica, obtenerPaquete } from './api.js';
import {
  escaparHTML, formatearPrecio, fechaSalidaTexto, duracionTexto, multilinea,
  formatearFecha, mostrarEstado, ocultarEstado, iniciarShell
} from './utils.js';

const estado = document.getElementById('publica-estado');
const contenido = document.getElementById('publica-contenido');

async function cargar() {
  const id = new URLSearchParams(window.location.search).get('id');
  if (!id) {
    mostrarEstado(estado, 'empty', 'El link de la cotización no incluye un identificador.');
    return;
  }

  mostrarEstado(estado, 'loading', 'Cargando cotización…');
  contenido.innerHTML = '';
  try {
    const cotizacion = await obtenerCotizacionPublica(id);
    const respuestas = await Promise.allSettled(cotizacion.paquetesIds.map((pid) => obtenerPaquete(pid)));
    const paquetes = respuestas.filter((r) => r.status === 'fulfilled').map((r) => r.value);
    const noDisponibles = respuestas.length - paquetes.length;

    ocultarEstado(estado);
    contenido.innerHTML = `
      <section class="lista-item">
        <dl class="detalle-grid">
          <div class="detalle-seccion"><dt>Cliente</dt><dd>${escaparHTML(cotizacion.clienteNombre)}</dd></div>
          <div class="detalle-seccion"><dt>Estado</dt><dd>${escaparHTML(cotizacion.estado)}</dd></div>
          <div class="detalle-seccion"><dt>Fecha</dt><dd>${formatearFecha(cotizacion.creadoEn)}</dd></div>
          <div class="detalle-seccion"><dt>Total estimado</dt><dd>${formatearPrecio(cotizacion.totalEstimado, cotizacion.moneda, '')}</dd></div>
        </dl>
        ${cotizacion.notas ? `<section class="detalle-seccion"><h2>Notas</h2>${multilinea(cotizacion.notas)}</section>` : ''}
      </section>

      <h2 class="section-title">Paquetes incluidos</h2>
      ${noDisponibles ? `<p class="aviso aviso-error" role="status">${noDisponibles} paquete(s) ya no están disponibles.</p>` : ''}
      ${paquetes.length ? `<div class="lista">${paquetes.map((p) => `
        <article class="lista-item">
          <h3>${escaparHTML(p.nombre)}</h3>
          <div class="lista-meta">
            <span>Destino: ${escaparHTML(p.destino) || 'No informado'}</span>
            <span>Salida: ${escaparHTML(fechaSalidaTexto(p)) || 'No informada'}</span>
            <span>Duración: ${escaparHTML(duracionTexto(p)) || 'No informada'}</span>
          </div>
          <p><strong>Precio:</strong> ${formatearPrecio(p.precio, p.moneda, p.basePrecio)}</p>
          <p><strong>Disponibilidad:</strong> ${escaparHTML(p.disponibilidad) || 'No informada'}</p>
          <section class="detalle-seccion"><h4>Incluye</h4>${multilinea(p.incluye)}</section>
          <section class="detalle-seccion"><h4>No incluye</h4>${multilinea(p.excluye)}</section>
          <section class="detalle-seccion"><h4>Cancelación</h4>${multilinea(p.cancelacion)}</section>
        </article>`).join('')}</div>` : '<p class="aviso" role="status">No hay paquetes disponibles para mostrar.</p>'}
    `;
  } catch (error) {
    mostrarEstado(estado, 'error', error.message || 'No se pudo cargar la cotización.', {
      accion: 'Reintentar', onAccion: cargar
    });
  }
}

iniciarShell();
cargar();
