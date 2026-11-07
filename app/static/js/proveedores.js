import { negocioActual } from "./negocios.js";
import { cargarResumen, cargarMovimientos } from "./dashboard.js";
import { cargarInventario } from "./inventario.js";
import { cargarPagos } from "./pagos.js";
import { formatearMoneda, mostrarToast, escaparHTML } from "./ui.js";

let proveedoresLista = [];
let proveedorActivo = null;

export function inicializarProveedores() {
    const btnAbrirProv = document.getElementById("btn-abrir-form-proveedor");
    const btnCerrarProv = document.getElementById("btn-cerrar-form-proveedor");
    const panelProv = document.getElementById("panel-form-proveedor");
    const formProv = document.getElementById("form-proveedor");

    const btnAbrirOrden = document.getElementById("btn-abrir-form-orden");
    const btnCerrarOrden = document.getElementById("btn-cerrar-form-orden");
    const panelOrden = document.getElementById("panel-form-orden");
    const formOrden = document.getElementById("form-orden");

    const formMsg = document.getElementById("form-mensaje-proveedor");
    const btnSimularResp = document.getElementById("btn-simular-respuesta-prov");

    if (btnAbrirProv && panelProv) {
        btnAbrirProv.addEventListener("click", () => panelProv.classList.toggle("hidden"));
    }
    if (btnCerrarProv && panelProv) {
        btnCerrarProv.addEventListener("click", () => panelProv.classList.add("hidden"));
    }
    if (formProv) {
        formProv.addEventListener("submit", crearProveedor);
    }

    if (btnAbrirOrden && panelOrden) {
        btnAbrirOrden.addEventListener("click", () => panelOrden.classList.toggle("hidden"));
    }
    if (btnCerrarOrden && panelOrden) {
        btnCerrarOrden.addEventListener("click", () => panelOrden.classList.add("hidden"));
    }
    if (formOrden) {
        formOrden.addEventListener("submit", crearOrdenCompra);
    }

    if (formMsg) {
        formMsg.addEventListener("submit", enviarMensajeChat);
    }
    if (btnSimularResp) {
        btnSimularResp.addEventListener("click", simularRespuestaProveedor);
    }

    cargarProveedoresYOrdenes();
}

export async function cargarProveedoresYOrdenes() {
    if (!negocioActual) return;
    await Promise.all([cargarProveedores(), cargarOrdenes()]);
}

async function cargarProveedores() {
    try {
        const resp = await fetch(`/api/negocios/${negocioActual.id}/proveedores`);
        if (!resp.ok) return;
        proveedoresLista = await resp.json();

        poblarSelectoresProveedores(proveedoresLista);
        renderizarTarjetasProveedores(proveedoresLista);

        if (!proveedorActivo && proveedoresLista.length > 0) {
            seleccionarProveedor(proveedoresLista[0]);
        } else if (proveedorActivo) {
            const actualizado = proveedoresLista.find(p => p.id === proveedorActivo.id);
            if (actualizado) seleccionarProveedor(actualizado);
        }
    } catch (error) {
        console.error("Error cargando proveedores:", error);
    }
}

function poblarSelectoresProveedores(proveedores) {
    const selProd = document.getElementById("prod-proveedor");
    const selOrden = document.getElementById("orden-proveedor");

    if (selProd) {
        const valPrev = selProd.value;
        selProd.innerHTML = '<option value="">-- Sin proveedor asignado --</option>';
        proveedores.forEach(p => {
            const opt = document.createElement("option");
            opt.value = p.id;
            opt.textContent = `${p.nombre} (CoDi: ${p.telefono_codi})`;
            selProd.appendChild(opt);
        });
        selProd.value = valPrev;
    }

    if (selOrden) {
        selOrden.innerHTML = "";
        proveedores.forEach(p => {
            const opt = document.createElement("option");
            opt.value = p.id;
            opt.textContent = `${p.nombre} · Entrega ${p.tiempo_entrega_horas}h`;
            selOrden.appendChild(opt);
        });
    }
}

function renderizarTarjetasProveedores(proveedores) {
    const stack = document.getElementById("lista-proveedores-cards");
    if (!stack) return;
    stack.innerHTML = "";

    if (!proveedores.length) {
        stack.innerHTML = '<p class="empty-message">Aún no hay proveedores registrados.</p>';
        return;
    }

    proveedores.forEach(prov => {
        const card = document.createElement("div");
        card.className = `supplier-card ${proveedorActivo?.id === prov.id ? "active" : ""}`;
        card.innerHTML = `
            <div class="supplier-card-top">
                <strong>${escaparHTML(prov.nombre)}</strong>
                <span class="pill pill-codi">★ ${escaparHTML(prov.calificacion)}</span>
            </div>
            <div class="cell-sub">${escaparHTML(prov.categoria)} · Contacto: ${escaparHTML(prov.contacto_nombre || " Directo")}</div>
            <div class="supplier-meta">
                <span>📱 CoDi: <code>${escaparHTML(prov.telefono_codi)}</code></span>
                <span>⏱ ${prov.tiempo_entrega_horas}h</span>
            </div>
        `;
        card.addEventListener("click", () => seleccionarProveedor(prov));
        stack.appendChild(card);
    });
}

async function seleccionarProveedor(prov) {
    proveedorActivo = prov;
    renderizarTarjetasProveedores(proveedoresLista);

    const titulo = document.getElementById("chat-proveedor-titulo");
    const sub = document.getElementById("chat-proveedor-sub");
    if (titulo) titulo.textContent = prov.nombre;
    if (sub) {
        sub.textContent = `${prov.contacto_nombre ? prov.contacto_nombre + " · " : ""}CoDi Push: ${prov.telefono_codi} · Entrega ${prov.tiempo_entrega_horas}h`;
    }

    await cargarMensajesProveedor(prov.id);
}

async function cargarMensajesProveedor(proveedorId) {
    const caja = document.getElementById("chat-mensajes-lista");
    if (!caja || !negocioActual) return;

    try {
        const resp = await fetch(`/api/negocios/${negocioActual.id}/proveedores/${proveedorId}/mensajes`);
        if (!resp.ok) return;
        const mensajes = await resp.json();

        caja.innerHTML = "";
        if (!mensajes.length) {
            caja.innerHTML = '<p class="empty-message">Inicia la conversación o emite una orden de compra.</p>';
            return;
        }

        mensajes.forEach(m => {
            const burbuja = document.createElement("div");
            const claseRemitente =
                m.remitente === "proveedor" ? "msg-supplier"
                : m.remitente === "agente" ? "msg-agent"
                : "msg-seller";

            const etiqueta =
                m.remitente === "proveedor" ? "🚚 Proveedor"
                : m.remitente === "agente" ? "✦ Agente de Proveedores IA"
                : "👤 Vendedor";

            burbuja.className = `b2b-msg ${claseRemitente}`;
            burbuja.innerHTML = `
                <div class="b2b-msg-meta">
                    <strong>${etiqueta}</strong>
                    <span>${new Date(m.fecha).toLocaleTimeString("es-MX", { hour: "2-digit", minute: "2-digit" })}</span>
                </div>
                <p>${escaparHTML(m.contenido)}</p>
            `;
            caja.appendChild(burbuja);
        });

        caja.scrollTop = caja.scrollHeight;
    } catch (error) {
        console.error(error);
    }
}

async function enviarMensajeChat(event) {
    event.preventDefault();
    if (!negocioActual || !proveedorActivo) return;

    const input = document.getElementById("input-mensaje-proveedor");
    const contenido = input.value.trim();
    if (!contenido) return;

    try {
        const resp = await fetch(
            `/api/negocios/${negocioActual.id}/proveedores/${proveedorActivo.id}/mensajes`,
            {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ contenido }),
            }
        );
        if (!resp.ok) throw new Error("No se pudo enviar el mensaje");
        input.value = "";
        await cargarMensajesProveedor(proveedorActivo.id);
    } catch (error) {
        mostrarToast(error.message, "error");
    }
}

async function simularRespuestaProveedor() {
    if (!negocioActual || !proveedorActivo) {
        mostrarToast("Selecciona primero un proveedor", "warn");
        return;
    }

    const btn = document.getElementById("btn-simular-respuesta-prov");
    if (btn) btn.disabled = true;

    try {
        const resp = await fetch(
            `/api/negocios/${negocioActual.id}/proveedores/${proveedorActivo.id}/simular-respuesta`,
            { method: "POST" }
        );
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "Error al simular respuesta");

        await cargarMensajesProveedor(proveedorActivo.id);
        await cargarOrdenes();
        mostrarToast(`${proveedorActivo.nombre} respondió en el canal B2B`, "info");
    } catch (error) {
        mostrarToast(error.message, "error");
    } finally {
        if (btn) btn.disabled = false;
    }
}

async function crearProveedor(event) {
    event.preventDefault();
    if (!negocioActual) return;
    const errorEl = document.getElementById("error-proveedor");
    errorEl.textContent = "";

    const payload = {
        nombre: document.getElementById("prov-nombre").value.trim(),
        contacto_nombre: document.getElementById("prov-contacto").value.trim(),
        telefono_codi: document.getElementById("prov-telefono").value.trim(),
        categoria: document.getElementById("prov-categoria").value.trim(),
        clabe: document.getElementById("prov-clabe").value.trim(),
        tiempo_entrega_horas: document.getElementById("prov-horas").value,
        notas: document.getElementById("prov-notas").value.trim(),
    };

    try {
        const resp = await fetch(`/api/negocios/${negocioActual.id}/proveedores`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "Error al crear proveedor");

        event.target.reset();
        document.getElementById("panel-form-proveedor").classList.add("hidden");
        await cargarProveedores();
        seleccionarProveedor(data.proveedor);
        mostrarToast("Proveedor registrado con CoDi activo", "success");
    } catch (error) {
        errorEl.textContent = error.message;
    }
}

async function crearOrdenCompra(event) {
    event.preventDefault();
    if (!negocioActual) return;
    const errorEl = document.getElementById("error-orden");
    errorEl.textContent = "";

    const proveedorId = Number(document.getElementById("orden-proveedor").value);
    const productoId = Number(document.getElementById("orden-producto").value);
    const cantidad = Number(document.getElementById("orden-cantidad").value);
    const notas = document.getElementById("orden-notas").value.trim();

    try {
        const resp = await fetch(`/api/negocios/${negocioActual.id}/ordenes`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                proveedor_id: proveedorId,
                items: [{ producto_id: productoId, cantidad }],
                notas,
            }),
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "No se pudo crear la orden");

        event.target.reset();
        document.getElementById("panel-form-orden").classList.add("hidden");
        await cargarOrdenes();
        await cargarResumen();
        if (proveedorActivo && proveedorActivo.id === proveedorId) {
            await cargarMensajesProveedor(proveedorId);
        }
        mostrarToast(`Orden ${data.orden.folio} enviada al proveedor`, "success");
    } catch (error) {
        errorEl.textContent = error.message;
    }
}

async function cargarOrdenes() {
    const tabla = document.getElementById("tabla-ordenes");
    if (!tabla || !negocioActual) return;

    try {
        const resp = await fetch(`/api/negocios/${negocioActual.id}/ordenes`);
        if (!resp.ok) return;
        const ordenes = await resp.json();

        tabla.innerHTML = "";
        if (!ordenes.length) {
            tabla.innerHTML = '<tr><td colspan="6" class="empty-message">Sin órdenes de compra registradas.</td></tr>';
            return;
        }

        ordenes.forEach(orden => {
            const tr = document.createElement("tr");
            const detalleItems = (orden.items || [])
                .map(i => `${i.cantidad}x ${i.nombre}`)
                .join(", ");

            const claseEstado =
                orden.estado === "recibida" ? "pill-ok"
                : orden.estado === "pagada" ? "pill-codi"
                : orden.estado === "confirmada" ? "pill-info"
                : "pill-warn";

            tr.innerHTML = `
                <td data-label="Folio">
                    <div>
                        <strong class="mono-text">${escaparHTML(orden.folio)}</strong>
                        ${orden.creada_por_agente ? '<div><span class="pill pill-ai">✦ Red IA</span></div>' : ""}
                    </div>
                </td>
                <td data-label="Proveedor">
                    <div>
                        <strong>${escaparHTML(orden.proveedor_nombre || "")}</strong>
                        <div class="cell-sub mono-text">CoDi: ${escaparHTML(orden.telefono_codi || "")}</div>
                    </div>
                </td>
                <td data-label="Detalle">
                    <div>
                        <div>${escaparHTML(detalleItems)}</div>
                        ${orden.notas ? `<div class="cell-sub">${escaparHTML(orden.notas)}</div>` : ""}
                    </div>
                </td>
                <td data-label="Total"><strong>${formatearMoneda(orden.total)}</strong></td>
                <td data-label="Estado"><span class="pill ${claseEstado}">${escaparHTML(orden.estado)}</span></td>
                <td data-label="Operaciones" class="actions-cell"></td>
            `;

            const acciones = tr.querySelector(".actions-cell");

            if (["borrador", "enviada", "confirmada"].includes(orden.estado)) {
                const btnPagar = document.createElement("button");
                btnPagar.type = "button";
                btnPagar.className = "btn-chip btn-chip-codi";
                btnPagar.textContent = "💳 Pagar con CoDi";
                btnPagar.addEventListener("click", () => liquidarOrdenConCodi(orden));
                acciones.appendChild(btnPagar);
            }

            if (["confirmada", "pagada", "enviada"].includes(orden.estado)) {
                const btnRecibir = document.createElement("button");
                btnRecibir.type = "button";
                btnRecibir.className = "btn-chip btn-chip-ok";
                btnRecibir.textContent = "📥 Recibir (+Stock)";
                btnRecibir.addEventListener("click", () => recibirOrdenMercancia(orden));
                acciones.appendChild(btnRecibir);
            }

            if (orden.estado === "recibida") {
                acciones.innerHTML = '<span class="cell-sub">✓ En inventario</span>';
            }

            tabla.appendChild(tr);
        });
    } catch (error) {
        console.error(error);
    }
}

async function liquidarOrdenConCodi(orden) {
    if (!negocioActual) return;
    try {
        const resp = await fetch(`/api/negocios/${negocioActual.id}/ordenes/${orden.id}/pagar-codi`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ liquidar_ahora: true }),
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "Error al liquidar orden con CoDi");

        await cargarOrdenes();
        await cargarPagos();
        await cargarResumen();
        await cargarMovimientos();
        if (proveedorActivo && proveedorActivo.id === orden.proveedor_id) {
            await cargarMensajesProveedor(orden.proveedor_id);
        }
        mostrarToast(data.mensaje || "Orden pagada vía CoDi", "success");
    } catch (error) {
        mostrarToast(error.message, "error");
    }
}

async function recibirOrdenMercancia(orden) {
    if (!negocioActual) return;
    try {
        const resp = await fetch(`/api/negocios/${negocioActual.id}/ordenes/${orden.id}/recibir`, {
            method: "POST",
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "Error al recibir mercancía");

        await cargarOrdenes();
        await cargarInventario();
        await cargarResumen();
        if (proveedorActivo && proveedorActivo.id === orden.proveedor_id) {
            await cargarMensajesProveedor(orden.proveedor_id);
        }
        mostrarToast(`Mercancía de ${orden.folio} sumada al inventario`, "success");
    } catch (error) {
        mostrarToast(error.message, "error");
    }
}
