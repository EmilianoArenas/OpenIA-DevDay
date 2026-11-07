
import { negocioActual } from "./negocios.js";
import {
    cargarResumen,
    cargarMovimientos
} from "./dashboard.js";

export function inicializarMovimientos() {
    const modal = document.getElementById("modal-movimiento");
    const botonNuevo = document.getElementById("btn-nuevo-movimiento");
    const botonCerrar = document.getElementById("cerrar-modal");
    const formulario = document.getElementById("form-movimiento");
    const mensajeError = document.getElementById("error-movimiento");

    const tituloModal = document.getElementById("titulo-modal");
    const botonGuardar = formulario.querySelector(
        'button[type="submit"]'
    );

    let movimientoEditando = null;

    if (!modal || !botonNuevo || !botonCerrar || !formulario) {
        console.error("No se encontraron los elementos del formulario.");
        return;
    }

    botonNuevo.addEventListener("click", () => {
        movimientoEditando = null;
        formulario.reset();
        tituloModal.textContent = "Nuevo movimiento";
        botonGuardar.textContent = "Guardar movimiento";
        mensajeError.textContent = "";
        modal.classList.remove("hidden");
    });

    botonCerrar.addEventListener("click", cerrarModal);

    modal.addEventListener("click", evento => {
        if (evento.target === modal) cerrarModal();
    });

    // Abrir formulario con los datos del movimiento
    document.addEventListener("editar-movimiento", evento => {
        const movimiento = evento.detail;

        movimientoEditando = movimiento.id;

        document.getElementById("tipo").value = movimiento.tipo;
        document.getElementById("monto").value = movimiento.monto;
        document.getElementById("descripcion").value =
            movimiento.descripcion;
        document.getElementById("categoria").value =
            movimiento.categoria;
        document.getElementById("metodo-pago").value =
            movimiento.metodo_pago;

        tituloModal.textContent = "Editar movimiento";
        botonGuardar.textContent = "Guardar cambios";
        mensajeError.textContent = "";

        modal.classList.remove("hidden");
    });

    // Eliminar movimiento
    document.addEventListener("eliminar-movimiento", async evento => {
        const movimiento = evento.detail;

        const confirmar = confirm(
            `¿Deseas eliminar el movimiento "${movimiento.descripcion}"?`
        );

        if (!confirmar || !negocioActual) return;

        try {
            const respuesta = await fetch(
                `/api/negocios/${negocioActual.id}/movimientos/${movimiento.id}`,
                { method: "DELETE" }
            );

            const resultado = await respuesta.json();

            if (!respuesta.ok) {
                throw new Error(
                    resultado.error || "No se pudo eliminar el movimiento"
                );
            }

            await actualizarDashboard();
            alert("Movimiento eliminado correctamente.");

        } catch (error) {
            alert(error.message);
            console.error(error);
        }
    });

    // Crear o actualizar movimiento
    formulario.addEventListener("submit", async evento => {
        evento.preventDefault();

        if (!negocioActual) {
            mensajeError.textContent = "No hay un negocio seleccionado.";
            return;
        }

        const datos = {
            tipo: document.getElementById("tipo").value,
            monto: document.getElementById("monto").value,
            descripcion: document.getElementById("descripcion").value.trim(),
            categoria: document.getElementById("categoria").value,
            metodo_pago: document.getElementById("metodo-pago").value
        };

        const editando = movimientoEditando !== null;

        const url = editando
            ? `/api/negocios/${negocioActual.id}/movimientos/${movimientoEditando}`
            : `/api/negocios/${negocioActual.id}/movimientos`;

        try {
            const respuesta = await fetch(url, {
                method: editando ? "PUT" : "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(datos)
            });

            const resultado = await respuesta.json();

            if (!respuesta.ok) {
                throw new Error(
                    resultado.error || "No se pudo guardar el movimiento"
                );
            }

            cerrarModal();
            await actualizarDashboard();

            alert(
                editando
                    ? "Movimiento actualizado correctamente."
                    : "Movimiento registrado correctamente."
            );

        } catch (error) {
            mensajeError.textContent = error.message;
            console.error(error);
        }
    });

    function cerrarModal() {
        modal.classList.add("hidden");
        formulario.reset();
        mensajeError.textContent = "";
        movimientoEditando = null;
    }

    async function actualizarDashboard() {
        await cargarResumen();
        await cargarMovimientos();
    }
}
