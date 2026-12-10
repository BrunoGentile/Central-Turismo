import { login, getUsuario, urlConBase, ApiError } from './api.js';
import {
  mostrarEstado, iniciarShell, validarObligatorios, mostrarFaltantes
} from './utils.js';

const form = document.getElementById('form-login');
const faltantes = document.getElementById('login-faltantes');
const estado = document.getElementById('login-estado');

async function ingresar(ev) {
  ev.preventDefault();
  const lista = validarObligatorios(form, [
    { campo: 'email', etiqueta: 'Email' },
    { campo: 'contrasena', etiqueta: 'Contraseña' }
  ]);
  mostrarFaltantes(faltantes, lista);
  if (lista.length) return;

  const boton = document.getElementById('btn-login');
  boton.disabled = true;
  mostrarEstado(estado, 'loading', 'Validando credenciales…');
  try {
    await login(form.elements.email.value, form.elements.contrasena.value);
    const usuario = getUsuario();
    mostrarEstado(estado, 'info', 'Sesión iniciada. Redirigiendo…');
    const destino = usuario?.rol === 'empresa' ? 'panel.html' : 'cotizacion.html';
    window.location.assign(urlConBase(destino));
  } catch (error) {
    if (error instanceof ApiError && error.camposFaltantes?.length) {
      mostrarFaltantes(faltantes, error.camposFaltantes);
    }
    mostrarEstado(estado, 'error', error.message || 'No se pudo iniciar sesión.');
  } finally {
    boton.disabled = false;
  }
}

iniciarShell();
form.addEventListener('submit', ingresar);
form.addEventListener('input', () => mostrarFaltantes(faltantes, []));
