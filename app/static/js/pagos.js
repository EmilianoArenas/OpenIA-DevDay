import { negocioActual } from "./negocios.js";
import { cargarResumen, cargarMovimientos } from "./dashboard.js";
import { cargarInventario, productosCache } from "./inventario.js";
import { formatearMoneda, mostrarToast, escaparHTML } from "./ui.js";

let pagoSeleccionado = null;
let carritoCodi = [];

export function inicializarPagos() {
    const formulario = document.getElementById("form-pago");
    const botonSimular = document.getElementById("btn-simular-pago");
    const botonSincronizar = document.getElementById("btn-sincronizar-pey");
    const botonCancelar = document.getElementById("btn-cancelar-pago-activo");
    const btnAgregarItem = document.getElementById("btn-agregar-item-codi");
    const radiosModo = document.querySelectorAll('input[name="tipo_cobro"]');

    if (!formulario) return;

    radiosModo.forEach(radio => {
        radio.addEventListener("change", actualizarVistaModoCobro);
    });

    if (btnAgregarItem) {
        btnAgregarItem.addEventListener("click", agregarSeleccionadoAlCarrito);
    }

    const btnCentavo = document.getElementById("btn-monto-centavo");
    if (btnCentavo) {
        btnCentavo.addEventListener("click", () => {
            const inputMonto = document.getElementById("monto-pago");
            const inputConcepto = document.getElementById("concepto-pago");
            if (inputMonto) inputMonto.value = "0.01";
            if (inputConcepto && !inputConcepto.value.trim()) {
                inputConcepto.value = "Prueba CoDi pey CuentaClara";
            }
        });
    }

    document.addEventListener("agregar-producto-codi", evento => {
        const prod = evento.detail;
        agregarProductoObjetoAlCarrito(prod, 1);
        mostrarToast(`"${prod.nombre}" agregado a solicitud CoDi`, "info");
    });

    formulario.addEventListener("submit", crearSolicitud);
    if (botonSimular) botonSimular.addEventListener("click", dispararWebhookSimulado);
    if (botonSincronizar) botonSincronizar.addEventListener("click", sincronizarEstadoRealPey);
    if (botonCancelar) botonCancelar.addEventListener("click", cancelarPagoActivo);

    cargarEstadoPey();
    cargarPagos();
}

async function cargarEstadoPey() {
    try {
        const resp = await fetch("/api/pey/estado");
        if (!resp.ok) return;
        const est = await resp.json();
        const badge = document.getElementById("badge-estado-pey");
        const sideText = document.getElementById("estado-pey-sidebar");
        if (badge) {
            badge.textContent = est.modo_efectivo === "pey"
                ? "🟢 Conectado en vivo a API pey.mx · 0% comisión"
                : "⚡ Adaptador Híbrido pey.mx + Simulador CoDi · 0% comisión";
        }
        if (sideText) {
            sideText.textContent = est.modo_efectivo === "pey"
                ? "pey.mx Live · CoDi activo"
                : "CoDi pey.mx · Modo Híbrido";
        }
    } catch (error) {
        console.error(error);
    }
}

function actualizarVistaModoCobro() {
    const seleccionado = document.querySelector('input[name="tipo_cobro"]:checked')?.value || "qr";
    const grupoCel = document.getElementById("grupo-celular-codi");
    const tabQr = document.getElementById("tab-modo-qr");
    const tabPush = document.getElementById("tab-modo-push");

    if (grupoCel) grupoCel.classList.toggle("hidden", seleccionado !== "push");
    if (tabQr) tabQr.classList.toggle("active", seleccionado === "qr");
    if (tabPush) tabPush.classList.toggle("active", seleccionado === "push");
}

function agregarSeleccionadoAlCarrito() {
    const sel = document.getElementById("selector-producto-pago");
    const inputCant = document.getElementById("cantidad-producto-pago");
    const prodId = Number(sel?.value || 0);
    const cant = Math.max(1, Number(inputCant?.value || 1));

    if (!prodId) return;
    const prod = productosCache.find(p => p.id === prodId);
    if (!prod) return;

    agregarProductoObjetoAlCarrito(prod, cant);
    sel.value = "";
    inputCant.value = "1";
}

function agregarProductoObjetoAlCarrito(prod, cantidad) {
    const existente = carritoCodi.find(item => item.producto_id === prod.id);
    if (existente) {
        existente.cantidad += cantidad;
    } else {
        carritoCodi.push({
            producto_id: prod.id,
            nombre: prod.nombre,
            precio_venta: Number(prod.precio_venta),
            cantidad,
        });
    }
    sincronizarCarritoConFormulario();
}

function sincronizarCarritoConFormulario() {
    const lista = document.getElementById("lista-carrito-codi");
    const inputMonto = document.getElementById("monto-pago");
    const inputConcepto = document.getElementById("concepto-pago");

    if (!lista) return;
    lista.innerHTML = "";

    if (!carritoCodi.length) return;

    let total = 0;
    const partes = [];

    carritoCodi.forEach((item, idx) => {
        const sub = item.precio_venta * item.cantidad;
        total += sub;
        partes.push(`${item.cantidad}x ${item.nombre}`);

        const li = document.createElement("li");
        li.className = "cart-item-pill";
        li.innerHTML = `
            <span>${item.cantidad}x ${escaparHTML(item.nombre)} (${formatearMoneda(sub)})</span>
            <button type="button" class="cart-remove-btn" aria-label="Quitar">×</button>
        `;
        li.querySelector("button").addEventListener("click", () => {
            carritoCodi.splice(idx, 1);
            sincronizarCarritoConFormulario();
        });
        lista.appendChild(li);
    });

    if (inputMonto) inputMonto.value = total.toFixed(2);
    if (inputConcepto) inputConcepto.value = `Venta: ${partes.join(", ")}`.slice(0, 250);
}

function mostrarError(mensaje) {
    const elemento = document.getElementById("error-pago");
    if (elemento) elemento.textContent = mensaje;
}

async function crearSolicitud(event) {
    event.preventDefault();
    mostrarError("");

    if (!negocioActual) {
        mostrarError("No se encontró el negocio.");
        return;
    }

    const tipoCobro = document.querySelector('input[name="tipo_cobro"]:checked')?.value || "qr";
    const celularDestino = document.getElementById("celular-pago")?.value.trim() || "";
    const concepto = document.getElementById("concepto-pago").value.trim();
    const monto = document.getElementById("monto-pago").value;

    try {
        const respuesta = await fetch(`/api/negocios/${negocioActual.id}/pagos`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                concepto,
                monto,
                tipo_cobro: tipoCobro,
                celular_destino: celularDestino,
                items: carritoCodi.map(i => ({
                    producto_id: i.producto_id,
                    cantidad: i.cantidad,
                })),
            }),
        });

        const datos = await respuesta.json();
        if (!respuesta.ok) {
            throw new Error(datos.error || "No se pudo emitir la solicitud CoDi.");
        }

        pagoSeleccionado = datos.pago || datos;
        carritoCodi = [];
        sincronizarCarritoConFormulario();
        event.target.reset();
        actualizarVistaModoCobro();

        mostrarQR(pagoSeleccionado);
        mostrarToast(datos.mensaje || "Solicitud CoDi emitida", "success");
        await cargarPagos();
        await cargarResumen();
    } catch (error) {
        mostrarError(error.message);
    }
}

export function mostrarQR(pago) {
    const resultado = document.getElementById("resultado-qr");
    const imagen = document.getElementById("imagen-qr");
    const referencia = document.getElementById("referencia-pago");
    const extId = document.getElementById("external-id-pago");
    const etiqueta = document.getElementById("etiqueta-modalidad-qr");
    const btnSimular = document.getElementById("btn-simular-pago");
    const btnCancelar = document.getElementById("btn-cancelar-pago-activo");

    if (!resultado || !negocioActual) return;

    pagoSeleccionado = pago;
    resultado.classList.remove("hidden");

    referencia.textContent = `Ref: ${pago.referencia} · Monto: ${formatearMoneda(pago.monto)}`;
    if (extId) extId.textContent = pago.external_id || "";
    if (etiqueta) {
        etiqueta.textContent = pago.tipo_cobro === "push"
            ? `📱 CoDi PUSH (${pago.celular_destino || ""})`
            : "▣ CoDi QR Dinámico";
    }

    imagen.src = `/api/negocios/${negocioActual.id}/pagos/${pago.id}/qr?t=${Date.now()}`;

    const pendiente = pago.estado === "pendiente";
    const btnSincronizar = document.getElementById("btn-sincronizar-pey");
    if (btnSincronizar) btnSincronizar.classList.toggle("hidden", !(pendiente && pago.modo === "pey"));
    if (btnSimular) btnSimular.classList.toggle("hidden", !pendiente);
    if (btnCancelar) btnCancelar.classList.toggle("hidden", !pendiente);
}

async function sincronizarEstadoRealPey() {
    if (!negocioActual || !pagoSeleccionado) return;
    const btn = document.getElementById("btn-sincronizar-pey");
    if (btn) btn.disabled = true;

    try {
        const resp = await fetch(
            `/api/negocios/${negocioActual.id}/pagos/${pagoSeleccionado.id}/sincronizar-pey`,
            { method: "POST" }
        );
        const datos = await resp.json();
        if (!resp.ok) throw new Error(datos.error || "No se pudo consultar pey.mx");

        if (datos.pagado) {
            mostrarToast(datos.mensaje || "Pago confirmado en pey.mx", "success");
            pagoSeleccionado = null;
            document.getElementById("resultado-qr").classList.add("hidden");
            await cargarPagos();
            await cargarResumen();
            await cargarMovimientos();
            await cargarInventario();
        } else {
            mostrarToast(datos.mensaje || "Aún pendiente en el banco", "info");
        }
    } catch (error) {
        mostrarToast(error.message, "error");
    } finally {
        if (btn) btn.disabled = false;
    }
}

export async function dispararWebhookPorReferencia(referencia) {
    const resp = await fetch("/api/webhooks/pey", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            eventType: "codi.payment.completed",
            data: {
                reference: referencia,
                status: "APPROVED",
            },
        }),
    });
    const datos = await resp.json();
    if (!resp.ok) {
        throw new Error(datos.error || "Error al procesar el Webhook CoDi");
    }

    await cargarPagos();
    await cargarResumen();
    await cargarMovimientos();
    await cargarInventario();

    if (datos.alertas_stock && datos.alertas_stock.length > 0) {
        mostrarToast(
            `SPEI Liquidado (${datos.tracking_code}). ⚠️ ${datos.alertas_stock.length} producto(s) entraron en stock crítico.`,
            "warn"
        );
    } else {
        mostrarToast(`Webhook SPEI conciliado (${datos.tracking_code})`, "success");
    }
    return datos;
}

async function dispararWebhookSimulado() {
    if (!negocioActual || !pagoSeleccionado) {
        mostrarError("Primero selecciona o genera una solicitud CoDi pendiente.");
        return;
    }

    try {
        await dispararWebhookPorReferencia(pagoSeleccionado.referencia);
        pagoSeleccionado = null;
        document.getElementById("resultado-qr").classList.add("hidden");
    } catch (error) {
        mostrarError(error.message);
    }
}

async function cancelarPagoActivo() {
    if (!negocioActual || !pagoSeleccionado) return;
    try {
        const resp = await fetch(
            `/api/negocios/${negocioActual.id}/pagos/${pagoSeleccionado.id}/cancelar`,
            { method: "POST" }
        );
        const datos = await resp.json();
        if (!resp.ok) throw new Error(datos.error || "No se pudo cancelar");

        document.getElementById("resultado-qr").classList.add("hidden");
        pagoSeleccionado = null;
        await cargarPagos();
        await cargarResumen();
        mostrarToast("Solicitud CoDi cancelada", "info");
    } catch (error) {
        mostrarError(error.message);
    }
}

export async function cargarPagos() {
    if (!negocioActual) return;
    const tabla = document.getElementById("tabla-pagos");
    if (!tabla) return;

    try {
        const respuesta = await fetch(`/api/negocios/${negocioActual.id}/pagos`);
        const datos = await respuesta.json();
        if (!respuesta.ok) {
            throw new Error(datos.error || "No se pudieron cargar los pagos.");
        }

        const pagos = datos.pagos || datos;
        tabla.innerHTML = "";

        if (!pagos.length) {
            tabla.innerHTML = `
                <tr>
                    <td colspan="6" class="empty-message">Todavía no hay transacciones CoDi registradas.</td>
                </tr>
            `;
            return;
        }

        pagos.forEach(pago => {
            const fila = document.createElement("tr");
            const esProveedor = pago.direccion === "pago_proveedor";

            const claseEstado =
                pago.estado === "confirmado" ? "pill-ok"
                : pago.estado === "pendiente" ? "pill-warn"
                : "pill-neutral";

            fila.innerHTML = `
                <td data-label="Concepto">
                    <div>
                        <strong>${escaparHTML(pago.concepto)}</strong>
                        <div class="cell-sub">${esProveedor ? "🚚 Pago B2B a Proveedor" : "🛍️ Cobro a Cliente"}</div>
                    </div>
                </td>
                <td data-label="Canal">
                    <div>
                        <span class="pill pill-codi">${(pago.tipo_cobro || "qr").toUpperCase()}</span>
                        ${pago.celular_destino ? `<div class="cell-sub mono-text">${escaparHTML(pago.celular_destino)}</div>` : ""}
                    </div>
                </td>
                <td data-label="Monto" class="${esProveedor ? "amount-negative" : "amount-positive"}">
                    ${esProveedor ? "-" : "+"}${formatearMoneda(pago.monto)}
                </td>
                <td data-label="Referencia">
                    <div>
                        <div class="mono-text">${escaparHTML(pago.referencia)}</div>
                        ${pago.tracking_code ? `<div class="cell-sub mono-text">SPEI: ${escaparHTML(pago.tracking_code)}</div>` : ""}
                    </div>
                </td>
                <td data-label="Estado">
                    <span class="pill ${claseEstado}">${escaparHTML(pago.estado)}</span>
                </td>
                <td data-label="Acciones" class="actions-cell"></td>
            `;

            const tdAcciones = fila.querySelector(".actions-cell");

            const btnQR = document.createElement("button");
            btnQR.type = "button";
            btnQR.className = "btn-chip";
            btnQR.textContent = "Ver QR";
            btnQR.addEventListener("click", () => mostrarQR(pago));
            tdAcciones.appendChild(btnQR);

            if (pago.estado === "pendiente") {
                if (pago.modo === "pey") {
                    const btnSync = document.createElement("button");
                    btnSync.type = "button";
                    btnSync.className = "btn-chip btn-chip-ok";
                    btnSync.textContent = "🔄 Verificar pey";
                    btnSync.addEventListener("click", async () => {
                        pagoSeleccionado = pago;
                        await sincronizarEstadoRealPey();
                    });
                    tdAcciones.appendChild(btnSync);
                }

                const btnLiquidar = document.createElement("button");
                btnLiquidar.type = "button";
                btnLiquidar.className = "btn-chip btn-chip-codi";
                btnLiquidar.textContent = "⚡ Webhook SPEI";
                btnLiquidar.addEventListener("click", () => dispararWebhookPorReferencia(pago.referencia));
                tdAcciones.appendChild(btnLiquidar);
            }

            tabla.appendChild(fila);
        });
    } catch (error) {
        console.error("Error al cargar pagos:", error);
    }
}
