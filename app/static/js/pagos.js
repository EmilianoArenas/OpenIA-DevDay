
import { negocioActual } from "./negocios.js";
import {
    cargarResumen,
    cargarMovimientos
} from "./dashboard.js";

let pagoSeleccionado = null;

export function inicializarPagos() {
    const formulario = document.getElementById("form-pago");
    const botonSimular = document.getElementById("btn-simular-pago");

    if (!formulario || !botonSimular) {
        console.warn("No se encontraron los elementos de pagos.");
        return;
    }

    formulario.addEventListener("submit", crearSolicitud);
    botonSimular.addEventListener("click", confirmarPago);

    cargarPagos();
}

function mostrarError(mensaje) {
    const elemento = document.getElementById("error-pago");

    if (elemento) {
        elemento.textContent = mensaje;
    }
}

async function crearSolicitud(event) {
    event.preventDefault();
    mostrarError("");

    if (!negocioActual) {
        mostrarError("No se encontró el negocio.");
        return;
    }

    const concepto = document.getElementById("concepto-pago").value.trim();
    const monto = document.getElementById("monto-pago").value;

    try {
        const respuesta = await fetch(
            `/api/negocios/${negocioActual.id}/pagos`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    concepto,
                    monto
                })
            }
        );

        const datos = await respuesta.json();

        if (!respuesta.ok) {
            throw new Error(datos.error || "No se pudo crear el pago.");
        }

        pagoSeleccionado = datos.pago || datos;

        mostrarQR(pagoSeleccionado);

        event.target.reset();

        await cargarPagos();

    } catch (error) {
        mostrarError(error.message);
    }
}

function mostrarQR(pago) {
    const resultado = document.getElementById("resultado-qr");
    const imagen = document.getElementById("imagen-qr");
    const referencia = document.getElementById("referencia-pago");

    resultado.classList.remove("hidden");

    referencia.textContent =
        `Referencia: ${pago.referencia}`;

    imagen.src =
        `/api/negocios/${negocioActual.id}/pagos/${pago.id}/qr`;
}

async function confirmarPago() {
    if (!negocioActual || !pagoSeleccionado) {
        mostrarError("Primero debes generar una solicitud de pago.");
        return;
    }

    try {
        const respuesta = await fetch(
            `/api/negocios/${negocioActual.id}/pagos/${pagoSeleccionado.id}/confirmar-demo`,
            {
                method: "POST"
            }
        );

        const datos = await respuesta.json();

        if (!respuesta.ok) {
            throw new Error(datos.error || "No se pudo confirmar el pago.");
        }

        mostrarError("");

        alert("Pago confirmado en modo demostración.");

        pagoSeleccionado = null;

        document.getElementById("resultado-qr").classList.add("hidden");

        await cargarPagos();
        await cargarResumen();
        await cargarMovimientos();

    } catch (error) {
        mostrarError(error.message);
    }
}

async function cargarPagos() {
    if (!negocioActual) return;

    const tabla = document.getElementById("tabla-pagos");

    try {
        const respuesta = await fetch(
            `/api/negocios/${negocioActual.id}/pagos`
        );

        const datos = await respuesta.json();

        if (!respuesta.ok) {
            throw new Error(datos.error || "No se pudieron cargar los pagos.");
        }

        const pagos = datos.pagos || datos;

        tabla.innerHTML = "";

        if (!pagos.length) {
            tabla.innerHTML = `
                <tr>
                    <td colspan="5">Todavía no hay pagos registrados.</td>
                </tr>
            `;
            return;
        }

        pagos.forEach(pago => {
            const fila = document.createElement("tr");

            const concepto = document.createElement("td");
            concepto.textContent = pago.concepto;

            const monto = document.createElement("td");
            monto.textContent = `$${Number(pago.monto).toFixed(2)}`;

            const referencia = document.createElement("td");
            referencia.textContent = pago.referencia;

            const estado = document.createElement("td");
            estado.textContent = pago.estado;

            const acciones = document.createElement("td");

            const botonQR = document.createElement("button");
            botonQR.textContent = "Ver QR";
            botonQR.type = "button";
            botonQR.id = "btn-ver-qr";
            botonQR.addEventListener("click", () => {
                pagoSeleccionado = pago;
                mostrarQR(pago);
            });

            acciones.appendChild(botonQR);

            fila.append(
                concepto,
                monto,
                referencia,
                estado,
                acciones
            );

            tabla.appendChild(fila);
        });

    } catch (error) {
        console.error("Error al cargar pagos:", error);
        mostrarError(error.message);
    }
}
