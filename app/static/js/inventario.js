import { negocioActual } from "./negocios.js";
import { cargarResumen } from "./dashboard.js";
import { formatearMoneda, mostrarToast, navegarAVista, escaparHTML } from "./ui.js";

export let productosCache = [];

export function inicializarInventario() {
    const btnAbrir = document.getElementById("btn-abrir-form-producto");
    const btnCerrar = document.getElementById("btn-cerrar-form-producto");
    const panelForm = document.getElementById("panel-form-producto");
    const form = document.getElementById("form-producto");
    const inputBuscar = document.getElementById("buscar-inventario");
    const checkBajo = document.getElementById("filtro-stock-bajo");
    const btnAuditarIA = document.getElementById("btn-auditar-inventario-ia");

    if (btnAbrir && panelForm) {
        btnAbrir.addEventListener("click", () => {
            form.reset();
            document.getElementById("prod-id").value = "";
            document.getElementById("titulo-form-producto").textContent = "Registrar nuevo producto";
            document.getElementById("error-producto").textContent = "";
            panelForm.classList.remove("hidden");
        });
    }

    if (btnCerrar && panelForm) {
        btnCerrar.addEventListener("click", () => panelForm.classList.add("hidden"));
    }

    if (btnAuditarIA) {
        btnAuditarIA.addEventListener("click", () => {
            navegarAVista("asistente");
            document.dispatchEvent(new CustomEvent("ejecutar-piloto-ia"));
        });
    }

    if (inputBuscar) {
        inputBuscar.addEventListener("input", () => cargarInventario());
    }
    if (checkBajo) {
        checkBajo.addEventListener("change", () => cargarInventario());
    }

    if (form) {
        form.addEventListener("submit", guardarProducto);
    }

    cargarInventario();
}

export async function cargarInventario() {
    if (!negocioActual) return;

    const busqueda = document.getElementById("buscar-inventario")?.value.trim() || "";
    const soloBajo = document.getElementById("filtro-stock-bajo")?.checked || false;

    const params = new URLSearchParams();
    if (busqueda) params.set("q", busqueda);
    if (soloBajo) params.set("stock_bajo", "true");

    try {
        const resp = await fetch(`/api/negocios/${negocioActual.id}/productos?${params.toString()}`);
        if (!resp.ok) throw new Error("No se pudo cargar el inventario");
        const productos = await resp.json();

        if (!busqueda && !soloBajo) {
            productosCache = productos;
            poblarSelectoresProductos(productos);
        }

        renderizarTablaInventario(productos);
    } catch (error) {
        console.error("Error inventario:", error);
    }
}

function poblarSelectoresProductos(productos) {
    const selPago = document.getElementById("selector-producto-pago");
    const selOrden = document.getElementById("orden-producto");

    if (selPago) {
        selPago.innerHTML = '<option value="">-- Selecciona producto del inventario --</option>';
        productos.forEach(p => {
            const opt = document.createElement("option");
            opt.value = p.id;
            opt.textContent = `${p.nombre} (${formatearMoneda(p.precio_venta)} · Stock: ${p.stock_actual})`;
            selPago.appendChild(opt);
        });
    }

    if (selOrden) {
        selOrden.innerHTML = "";
        productos.forEach(p => {
            const opt = document.createElement("option");
            opt.value = p.id;
            opt.textContent = `${p.nombre} (Costo: ${formatearMoneda(p.costo_compra)} · Stock actual: ${p.stock_actual})`;
            selOrden.appendChild(opt);
        });
    }
}

function renderizarTablaInventario(productos) {
    const tabla = document.getElementById("tabla-inventario");
    if (!tabla) return;

    tabla.innerHTML = "";

    if (!productos.length) {
        tabla.innerHTML = `
            <tr>
                <td colspan="7" class="empty-message">No se encontraron productos con ese criterio.</td>
            </tr>
        `;
        return;
    }

    productos.forEach(prod => {
        const tr = document.createElement("tr");
        if (prod.stock_bajo) tr.classList.add("row-low-stock");

        tr.innerHTML = `
            <td data-label="Producto">
                <div>
                    <strong>${escaparHTML(prod.nombre)}</strong>
                    <div class="cell-sub mono-text">${escaparHTML(prod.sku)} · ${escaparHTML(prod.unidad)}</div>
                </div>
            </td>
            <td data-label="Categoría">${escaparHTML(prod.categoria)}</td>
            <td data-label="Proveedor">${escaparHTML(prod.proveedor_nombre || "Sin asignar")}</td>
            <td data-label="Precios">
                <div>
                    <div>Venta: <strong>${formatearMoneda(prod.precio_venta)}</strong></div>
                    <div class="cell-sub">Costo: ${formatearMoneda(prod.costo_compra)} (Margen ${formatearMoneda(prod.margen_unitario)})</div>
                </div>
            </td>
            <td data-label="Existencias">
                <div>
                    <div class="stock-counter">
                        <button type="button" class="btn-qty" data-delta="-1" title="Restar 1">−</button>
                        <span class="stock-num">${prod.stock_actual}</span>
                        <button type="button" class="btn-qty" data-delta="1" title="Sumar 1">+</button>
                    </div>
                    <div class="cell-sub">Mínimo: ${prod.stock_minimo}</div>
                </div>
            </td>
            <td data-label="Estado">
                <span class="pill ${prod.stock_bajo ? "pill-danger" : "pill-ok"}">
                    ${prod.stock_bajo ? "⚠️ Crítico" : "✓ Óptimo"}
                </span>
            </td>
            <td data-label="Acciones" class="actions-cell">
                <button type="button" class="btn-chip btn-chip-codi" data-action="cobrar">◈ Cobrar CoDi</button>
                <button type="button" class="btn-chip" data-action="editar">Editar</button>
                <button type="button" class="btn-chip btn-chip-danger" data-action="eliminar">×</button>
            </td>
        `;

        tr.querySelectorAll(".btn-qty").forEach(btn => {
            btn.addEventListener("click", () => ajustarStockRapido(prod.id, Number(btn.dataset.delta)));
        });

        tr.querySelector('[data-action="cobrar"]').addEventListener("click", () => {
            navegarAVista("pagos");
            document.dispatchEvent(new CustomEvent("agregar-producto-codi", { detail: prod }));
        });

        tr.querySelector('[data-action="editar"]').addEventListener("click", () => abrirEdicionProducto(prod));
        tr.querySelector('[data-action="eliminar"]').addEventListener("click", () => eliminarProducto(prod));

        tabla.appendChild(tr);
    });
}

async function ajustarStockRapido(productoId, delta) {
    if (!negocioActual) return;
    try {
        const resp = await fetch(`/api/negocios/${negocioActual.id}/productos/${productoId}/ajustar-stock`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ delta }),
        });
        if (!resp.ok) throw new Error("No se pudo ajustar el stock");
        await cargarInventario();
        await cargarResumen();
    } catch (error) {
        mostrarToast(error.message, "error");
    }
}

function abrirEdicionProducto(prod) {
    const panel = document.getElementById("panel-form-producto");
    document.getElementById("prod-id").value = prod.id;
    document.getElementById("prod-nombre").value = prod.nombre;
    document.getElementById("prod-sku").value = prod.sku;
    document.getElementById("prod-categoria").value = prod.categoria;
    document.getElementById("prod-unidad").value = prod.unidad;
    document.getElementById("prod-costo").value = prod.costo_compra;
    document.getElementById("prod-precio").value = prod.precio_venta;
    document.getElementById("prod-stock").value = prod.stock_actual;
    document.getElementById("prod-minimo").value = prod.stock_minimo;
    document.getElementById("prod-proveedor").value = prod.proveedor_id || "";
    document.getElementById("titulo-form-producto").textContent = `Editar: ${prod.nombre}`;
    panel.classList.remove("hidden");
}

async function guardarProducto(event) {
    event.preventDefault();
    if (!negocioActual) return;

    const prodId = document.getElementById("prod-id").value;
    const errorEl = document.getElementById("error-producto");
    errorEl.textContent = "";

    const payload = {
        nombre: document.getElementById("prod-nombre").value.trim(),
        sku: document.getElementById("prod-sku").value.trim(),
        categoria: document.getElementById("prod-categoria").value.trim(),
        unidad: document.getElementById("prod-unidad").value,
        costo_compra: document.getElementById("prod-costo").value,
        precio_venta: document.getElementById("prod-precio").value,
        stock_actual: document.getElementById("prod-stock").value,
        stock_minimo: document.getElementById("prod-minimo").value,
        proveedor_id: document.getElementById("prod-proveedor").value || null,
    };

    const editando = Boolean(prodId);
    const url = editando
        ? `/api/negocios/${negocioActual.id}/productos/${prodId}`
        : `/api/negocios/${negocioActual.id}/productos`;

    try {
        const resp = await fetch(url, {
            method: editando ? "PUT" : "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "Error al guardar producto");

        document.getElementById("panel-form-producto").classList.add("hidden");
        await cargarInventario();
        await cargarResumen();
        mostrarToast(editando ? "Producto actualizado" : "Producto agregado al inventario", "success");
    } catch (error) {
        errorEl.textContent = error.message;
    }
}

async function eliminarProducto(prod) {
    if (!negocioActual) return;
    if (!confirm(`¿Eliminar "${prod.nombre}" del catálogo?`)) return;

    try {
        const resp = await fetch(`/api/negocios/${negocioActual.id}/productos/${prod.id}`, {
            method: "DELETE",
        });
        if (!resp.ok) throw new Error("No se pudo eliminar el producto");
        await cargarInventario();
        await cargarResumen();
        mostrarToast("Producto eliminado del catálogo", "info");
    } catch (error) {
        mostrarToast(error.message, "error");
    }
}
