import { cargarNegocios } from "./negocios.js";
import {
    cargarResumen,
    cargarMovimientos
} from "./dashboard.js";

import { inicializarMovimientos } from "./movimientos.js";
import { inicializarPagos } from "./pagos.js";

function inicializarNavegacion() {

    const enlaces = document.querySelectorAll(".nav-link");
    const vistas = document.querySelectorAll(".page-view");

    enlaces.forEach(enlace => {

        enlace.addEventListener("click", (event) => {

            event.preventDefault();

            const vistaSeleccionada = enlace.dataset.view;

            vistas.forEach(vista => {
                vista.classList.add("hidden");
            });

            const vista = document.getElementById(
                `vista-${vistaSeleccionada}`
            );

            if (vista) {
                vista.classList.remove("hidden");
            }

            enlaces.forEach(item => {
                item.classList.remove("active");
            });

            enlace.classList.add("active");

        });

    });

}

async function iniciarAplicacion() {

    inicializarNavegacion();

    try {

        const negocio = await cargarNegocios();

        if (!negocio) {
            console.warn("No se encontró un negocio.");
            return;
        }

        await cargarResumen();
        await cargarMovimientos();

        inicializarMovimientos();
        inicializarPagos();

        console.log("CuentaClara se inició correctamente.");

    } catch (error) {
        console.error("Error al iniciar CuentaClara:", error);
    }

}

document.addEventListener("DOMContentLoaded", iniciarAplicacion);
