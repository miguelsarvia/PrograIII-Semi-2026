/**
 * app.js  –  Lógica cliente para ConversorIA
 * Vanilla JS ES2020+, sin dependencias externas.
 *
 * Flujo:
 *  1. El usuario escribe °C y pulsa "Convertir".
 *  2. Se hace un POST a /api/convertir con { celsius: <número> }.
 *  3. El servidor responde con { celsius, fahrenheit, formula_referencia }.
 *  4. Se actualiza el panel de resultado y el historial.
 */

"use strict";

// ── Constantes ────────────────────────────────────────────────────────────────
const API_URL = "http://localhost:8000/api/convertir";

// ── Referencias DOM ───────────────────────────────────────────────────────────
const form         = document.getElementById("formConverter");
const inputCelsius = document.getElementById("inputCelsius");
const btnConvertir = document.getElementById("btnConvertir");
const btnText      = document.getElementById("btnText");
const btnSpinner   = document.getElementById("btnSpinner");

const resultPanel  = document.getElementById("resultPanel");
const resultValue  = document.getElementById("resultValue");
const cmpCelsius   = document.getElementById("cmpCelsius");
const cmpFormula   = document.getElementById("cmpFormula");
const errorBadge   = document.getElementById("errorBadge");

const errorPanel   = document.getElementById("errorPanel");
const errorMsg     = document.getElementById("errorMsg");

const historialCard = document.getElementById("historialCard");
const historialBody = document.getElementById("historialBody");
const btnLimpiar    = document.getElementById("btnLimpiar");

// ── Estado local ──────────────────────────────────────────────────────────────
/** @type {Array<{celsius: number, fahrenheit: number, formula: number}>} */
let historial = [];

// ── Utilidades ────────────────────────────────────────────────────────────────

/**
 * Formatea un número con hasta 4 decimales eliminando ceros finales.
 * @param {number} n
 * @returns {string}
 */
function fmt(n) {
  return parseFloat(n.toFixed(4)).toString();
}

function fmtInteger(n) {
  return Math.round(n).toString();
}

/**
 * Calcula la diferencia entre los Fahrenheit enteros que se muestran.
 * @param {number} predicted
 * @param {number} exact
 * @returns {number}
 */
function calcError(predicted, exact) {
  return Math.abs(Math.round(predicted) - Math.round(exact));
}

/**
 * Devuelve clases de Bootstrap y texto para el badge de error.
 * @param {number} err  Error absoluto en °F
 * @returns {{ cls: string, label: string }}
 */
function errorClass(err) {
  if (err === 0) return { cls: "badge-perfect", label: `Error entre enteros: ${fmt(err)} °F ✅` };
  if (err === 1) return { cls: "badge-good",    label: `Error entre enteros: ${fmt(err)} °F 🔵` };
  return          { cls: "badge-warn",         label: `Error entre enteros: ${fmt(err)} °F ⚠️` };
}

// ── UI helpers ────────────────────────────────────────────────────────────────

function setLoading(isLoading) {
  btnConvertir.disabled = isLoading;
  btnText.classList.toggle("d-none", isLoading);
  btnSpinner.classList.toggle("d-none", !isLoading);
}

function showError(msg) {
  errorPanel.classList.remove("d-none");
  errorMsg.textContent = msg;
  resultPanel.classList.add("d-none");
}

function hideError() {
  errorPanel.classList.add("d-none");
  errorMsg.textContent = "";
}

function showResult(celsius, fahrenheit, formula) {
  hideError();

  resultValue.textContent = fmtInteger(fahrenheit);
  cmpCelsius.textContent  = fmt(celsius);
  cmpFormula.textContent  = fmt(formula);

  const err = calcError(fahrenheit, formula);
  const { cls, label } = errorClass(err);
  errorBadge.className = `badge ${cls}`;
  errorBadge.textContent = label;

  resultPanel.classList.remove("d-none");
  // Reinicia la animación del panel
  resultPanel.style.animation = "none";
  void resultPanel.offsetWidth; // reflow
  resultPanel.style.animation = "";
}

// ── Historial ────────────────────────────────────────────────────────────────

function agregarHistorial(celsius, fahrenheit, formula) {
  historial.unshift({ celsius, fahrenheit, formula });

  // Mantener máximo 10 registros
  if (historial.length > 10) historial.pop();

  renderHistorial();
  historialCard.classList.remove("d-none");
}

function renderHistorial() {
  historialBody.innerHTML = historial
    .map(({ celsius, fahrenheit, formula }) => {
      const err = calcError(fahrenheit, formula);
      const { cls } = errorClass(err);
      return `
        <tr>
          <td class="fw-semibold">${fmt(celsius)} °C</td>
          <td class="text-primary fw-semibold">${fmtInteger(fahrenheit)}</td>
          <td class="text-success">${fmt(formula)}</td>
          <td><span class="badge ${cls}">${fmt(err)}</span></td>
        </tr>`;
    })
    .join("");
}

function limpiarHistorial() {
  historial = [];
  historialBody.innerHTML = "";
  historialCard.classList.add("d-none");
}

// ── Llamada a la API ──────────────────────────────────────────────────────────

/**
 * Envía la temperatura al servidor Python y retorna la respuesta JSON.
 * @param {number} celsius
 * @returns {Promise<{celsius: number, fahrenheit: number, formula_referencia: number}>}
 */
async function fetchConversion(celsius) {
  const response = await fetch(API_URL, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ celsius }),
  });

  if (!response.ok) {
    let detail = `Error HTTP ${response.status}`;
    try {
      const json = await response.json();
      if (json.error) detail += `: ${json.error}`;
    } catch (_) { /* ignorar */ }
    throw new Error(detail);
  }

  return response.json();
}

// ── Manejadores de eventos ───────────────────────────────────────────────────

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  hideError();

  // Validación HTML5 nativa
  if (!form.checkValidity()) {
    form.classList.add("was-validated");
    return;
  }
  form.classList.remove("was-validated");

  const celsius = parseFloat(inputCelsius.value);

  if (isNaN(celsius)) {
    showError("El valor ingresado no es un número válido.");
    return;
  }

  setLoading(true);

  try {
    const data = await fetchConversion(celsius);
    showResult(data.celsius, data.fahrenheit, data.formula_referencia);
    agregarHistorial(data.celsius, data.fahrenheit, data.formula_referencia);
  } catch (err) {
    if (err.name === "TypeError") {
      // Fallo de red (servidor apagado, CORS, etc.)
      showError(
        "No se pudo conectar con el servidor. Asegúrate de que server.py esté corriendo en http://localhost:8000"
      );
    } else {
      showError(err.message);
    }
  } finally {
    setLoading(false);
  }
});

// Limpiar historial
btnLimpiar.addEventListener("click", limpiarHistorial);

// Limpiar resultado al modificar el input
inputCelsius.addEventListener("input", () => {
  resultPanel.classList.add("d-none");
  hideError();
  form.classList.remove("was-validated");
});

// Enviar también con Enter en el input
inputCelsius.addEventListener("keydown", (e) => {
  if (e.key === "Enter") form.requestSubmit();
});