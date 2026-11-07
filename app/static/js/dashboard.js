import { negocioActual } from "./negocios.js";
import { formatearMoneda, escaparHTML } from "./ui.js";

export { formatearMoneda };

export async function cargarResumen() {
    if (!negocioActual) return;

    try {
        const respuesta = await fetch(`/api/negocios/${negocioActual.id}/resumen`);
        if (!respuesta.ok) {
            throw new Error("No se pudo obtener el resumen financiero");
        }

        const datos = await respuesta.json();

        document.getElementById("total-ingresos").textContent = formatearMoneda(datos.ingresos);
        document.getElementById("total-gastos").textContent = formatearMoneda(datos.gastos);
        document.getElementById("total-ganancias").textContent = formatearMoneda(datos.ganancias);

        const subCodi = document.getElementById("sub-ingresos-codi");
        if (subCodi) {
            subCodi.textContent = `Cobrado vía CoDi (0% com.): ${formatearMoneda(datos.ingresos_codi || 0)}`;
        }

        const kpiStock = document.getElementById("kpi-stock-bajo");
        if (kpiStock) {
            const bajos = Number(datos.productos_stock_bajo || 0);
            kpiStock.textContent = bajos > 0 ? `${bajos} en alerta` : `${datos.total_productos || 0} óptimos`;
        }

        const subInv = document.getElementById("sub-valor-inventario");
        if (subInv) {
            subInv.textContent = `Valor inventario: ${formatearMoneda(datos.valor_inventario || 0)}`;
        }

        const kpiPagos = document.getElementById("kpi-pagos-pendientes");
        if (kpiPagos) kpiPagos.textContent = String(datos.pagos_pendientes ?? 0);

        const kpiOrdenes = document.getElementById("kpi-ordenes-activas");
        if (kpiOrdenes) kpiOrdenes.textContent = String(datos.ordenes_activas ?? 0);

        // Badges del menú lateral
        const badgeStock = document.getElementById("badge-stock-sidebar");
        if (badgeStock) {
            const nStock = Number(datos.productos_stock_bajo || 0);
            badgeStock.textContent = String(nStock);
            badgeStock.classList.toggle("hidden", nStock === 0);
        }

        const badgePagos = document.getElementById("badge-pagos-sidebar");
        if (badgePagos) {
            const nPagos = Number(datos.pagos_pendientes || 0);
            badgePagos.textContent = String(nPagos);
            badgePagos.classList.toggle("hidden", nPagos === 0);
        }

        // Banner proactivo de alerta en Dashboard
        const banner = document.getElementById("alerta-stock-dashboard");
        const bannerTitulo = document.getElementById("alerta-stock-titulo");
        if (banner && bannerTitulo) {
            const nStock = Number(datos.productos_stock_bajo || 0);
            if (nStock > 0) {
                bannerTitulo.textContent = `Tienes ${nStock} producto(s) en nivel crítico de inventario`;
                banner.classList.remove("hidden");
            } else {
                banner.classList.add("hidden");
            }
        }
    } catch (error) {
        console.error("Error al cargar el resumen:", error);
    }
}

export async function cargarMovimientos() {
    if (!negocioActual) return;

    try {
        const respuesta = await fetch(`/api/negocios/${negocioActual.id}/movimientos`);
        if (!respuesta.ok) {
            throw new Error("No se pudieron obtener los movimientos");
        }

        const movimientos = await respuesta.json();
        const tabla = document.getElementById("tabla-movimientos");
        if (!tabla) return;

        tabla.replaceChildren();

        if (movimientos.length === 0) {
            const fila = document.createElement("tr");
            const celda = document.createElement("td");
            celda.colSpan = 7;
            celda.className = "empty-message";
            celda.textContent = "Todavía no hay movimientos registrados.";
            fila.appendChild(celda);
            tabla.appendChild(fila);
            return;
        }

        movimientos.forEach(movimiento => {
            const fila = document.createElement("tr");

            const tdDesc = document.createElement("td");
            tdDesc.dataset.label = "Descripción";
            tdDesc.innerHTML = `<strong>${escaparHTML(movimiento.descripcion)}</strong>`;

            const tdCat = document.createElement("td");
            tdCat.dataset.label = "Categoría";
            tdCat.textContent = movimiento.categoria;

            const tdMetodo = document.createElement("td");
            tdMetodo.dataset.label = "Método";
            const badgeMetodo = document.createElement("span");
            badgeMetodo.className = movimiento.metodo_pago === "codi" ? "pill pill-codi" : "pill pill-neutral";
            badgeMetodo.textContent = (movimiento.metodo_pago || "efectivo").toUpperCase();
            tdMetodo.appendChild(badgeMetodo);

            const tdFecha = document.createElement("td");
            tdFecha.dataset.label = "Fecha";
            tdFecha.textContent = new Date(movimiento.fecha).toLocaleDateString("es-MX", {
                day: "2-digit",
                month: "short",
                hour: "2-digit",
                minute: "2-digit",
            });

            const tdTipo = document.createElement("td");
            tdTipo.dataset.label = "Tipo";
            const badgeTipo = document.createElement("span");
            badgeTipo.className = movimiento.tipo === "ingreso" ? "pill pill-ok" : "pill pill-warn";
            badgeTipo.textContent = movimiento.tipo === "ingreso" ? "Ingreso" : "Gasto";
            tdTipo.appendChild(badgeTipo);

            const tdMonto = document.createElement("td");
            tdMonto.dataset.label = "Monto";
            tdMonto.className = movimiento.tipo === "ingreso" ? "amount-positive" : "amount-negative";
            tdMonto.textContent = `${movimiento.tipo === "ingreso" ? "+" : "-"}${formatearMoneda(movimiento.monto)}`;

            const celdaAcciones = document.createElement("td");
            celdaAcciones.dataset.label = "Acciones";
            celdaAcciones.className = "actions-cell";

            const botonEditar = document.createElement("button");
            botonEditar.textContent = "Editar";
            botonEditar.className = "btn-editar";
            botonEditar.addEventListener("click", () => {
                document.dispatchEvent(
                    new CustomEvent("editar-movimiento", { detail: movimiento })
                );
            });

            const botonEliminar = document.createElement("button");
            botonEliminar.textContent = "Eliminar";
            botonEliminar.className = "btn-eliminar";
            botonEliminar.addEventListener("click", () => {
                document.dispatchEvent(
                    new CustomEvent("eliminar-movimiento", { detail: movimiento })
                );
            });

            celdaAcciones.append(botonEditar, botonEliminar);
            fila.append(tdDesc, tdCat, tdMetodo, tdFecha, tdTipo, tdMonto, celdaAcciones);
            tabla.appendChild(fila);
        });
    } catch (error) {
        console.error("Error al cargar movimientos:", error);
    }
}
