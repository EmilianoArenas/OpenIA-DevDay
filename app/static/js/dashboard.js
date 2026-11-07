
import { negocioActual } from "./negocios.js";

// Formatear cantidades como moneda mexicana
export function formatearMoneda(cantidad) {
    return new Intl.NumberFormat("es-MX", {
        style: "currency",
        currency: "MXN"
    }).format(Number(cantidad));
}

// Obtener y mostrar el resumen financiero
export async function cargarResumen() {
    if (!negocioActual) return;

    try {
        const respuesta = await fetch(
            `/api/negocios/${negocioActual.id}/resumen`
        );

        if (!respuesta.ok) {
            throw new Error("No se pudo obtener el resumen financiero");
        }

        const datos = await respuesta.json();

        document.getElementById("total-ingresos").textContent =
            formatearMoneda(datos.ingresos);

        document.getElementById("total-gastos").textContent =
            formatearMoneda(datos.gastos);

        document.getElementById("total-ganancias").textContent =
            formatearMoneda(datos.ganancias);

    } catch (error) {
        console.error("Error al cargar el resumen:", error);
    }
}

// Obtener y mostrar los movimientos del negocio
export async function cargarMovimientos() {
    if (!negocioActual) return;

    try {
        const respuesta = await fetch(
            `/api/negocios/${negocioActual.id}/movimientos`
        );

        if (!respuesta.ok) {
            throw new Error("No se pudieron obtener los movimientos");
        }

        const movimientos = await respuesta.json();
        const tabla = document.getElementById("tabla-movimientos");

        tabla.replaceChildren();

        if (movimientos.length === 0) {
            const fila = document.createElement("tr");
            const celda = document.createElement("td");

            celda.colSpan = 6;
            celda.className = "empty-message";
            celda.textContent = "Todavía no hay movimientos registrados.";

            fila.appendChild(celda);
            tabla.appendChild(fila);
            return;
        }

        movimientos.forEach(movimiento => {
            const fila = document.createElement("tr");

            const valores = [
                movimiento.descripcion,
                movimiento.categoria,
                new Date(movimiento.fecha).toLocaleDateString("es-MX"),
                movimiento.tipo,
                formatearMoneda(movimiento.monto)
            ];

            valores.forEach(valor => {
                const celda = document.createElement("td");
                celda.textContent = valor;
                fila.appendChild(celda);
            });

            // Columna de acciones
            const celdaAcciones = document.createElement("td");

            const botonEditar = document.createElement("button");
            botonEditar.textContent = "Editar";
            botonEditar.className = "btn-editar";
            botonEditar.addEventListener("click", () => {
                document.dispatchEvent(
                    new CustomEvent("editar-movimiento", {
                        detail: movimiento
                    })
                );
            });

            const botonEliminar = document.createElement("button");
            botonEliminar.textContent = "Eliminar";
            botonEliminar.className = "btn-eliminar";
            botonEliminar.addEventListener("click", () => {
                document.dispatchEvent(
                    new CustomEvent("eliminar-movimiento", {
                        detail: movimiento
                    })
                );
            });

            celdaAcciones.append(botonEditar, botonEliminar);
            fila.appendChild(celdaAcciones);

            tabla.appendChild(fila);
        });

    } catch (error) {
        console.error("Error al cargar movimientos:", error);
    }
}
