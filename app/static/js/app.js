import { cargarNegocios } from "./negocios.js";
import { cargarResumen, cargarMovimientos } from "./dashboard.js";
import { inicializarMovimientos } from "./movimientos.js";
import { inicializarInventario } from "./inventario.js";
import { inicializarPagos } from "./pagos.js";
import { inicializarProveedores } from "./proveedores.js";
import { inicializarAsistente, ejecutarPilotoAutonomo } from "./asistente.js";
import { navegarAVista, abrirMenuMovil, cerrarMenuMovil } from "./ui.js";

function inicializarNavegacion() {
    const enlaces = document.querySelectorAll(".nav-link");

    enlaces.forEach(enlace => {
        enlace.addEventListener("click", event => {
            event.preventDefault();
            navegarAVista(enlace.dataset.view);
        });
    });

    document.querySelectorAll("[data-goto]").forEach(elemento => {
        elemento.addEventListener("click", () => {
            navegarAVista(elemento.dataset.goto);
        });
    });

    const btnIrInv = document.getElementById("btn-alerta-ir-inventario");
    if (btnIrInv) {
        btnIrInv.addEventListener("click", () => navegarAVista("inventario"));
    }

    // Controles del menú móvil / tablet (drawer)
    const btnAbrirMenu = document.getElementById("btn-abrir-sidebar");
    const btnCerrarMenu = document.getElementById("btn-cerrar-sidebar");
    const overlay = document.getElementById("sidebar-overlay");
    const btnMobilePiloto = document.getElementById("btn-mobile-piloto");

    if (btnAbrirMenu) btnAbrirMenu.addEventListener("click", abrirMenuMovil);
    if (btnCerrarMenu) btnCerrarMenu.addEventListener("click", cerrarMenuMovil);
    if (overlay) overlay.addEventListener("click", cerrarMenuMovil);

    if (btnMobilePiloto) {
        btnMobilePiloto.addEventListener("click", () => {
            navegarAVista("asistente");
            ejecutarPilotoAutonomo();
        });
    }
}

async function iniciarAplicacion() {
    inicializarNavegacion();

    try {
        const negocio = await cargarNegocios();
        if (!negocio) {
            console.warn("No se encontró un negocio registrado.");
            return;
        }

        await cargarResumen();
        await cargarMovimientos();

        inicializarMovimientos();
        inicializarInventario();
        inicializarPagos();
        inicializarProveedores();
        inicializarAsistente();

        console.log("CuentaClara Hackathon Edition iniciada correctamente.");
    } catch (error) {
        console.error("Error al iniciar CuentaClara:", error);
    }
}

document.addEventListener("DOMContentLoaded", iniciarAplicacion);
