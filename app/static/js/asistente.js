import { negocioActual } from "./negocios.js";
import { cargarResumen, cargarMovimientos } from "./dashboard.js";
import { cargarInventario } from "./inventario.js";
import { cargarPagos, dispararWebhookPorReferencia } from "./pagos.js";
import { cargarProveedoresYOrdenes } from "./proveedores.js";
import {
    formatearMoneda,
    mostrarToast,
    navegarAVista,
    renderizarMarkdownLigero,
    escaparHTML,
} from "./ui.js";

const historialConversacion = [];

export function inicializarAsistente() {
    const form = document.getElementById("form-asistente");
    const input = document.getElementById("input-asistente");
    const btnPiloto = document.getElementById("btn-piloto-autonomo");
    const btnAtajoSidebar = document.getElementById("btn-atajo-autonomo");
    const btnAlertaDash = document.getElementById("btn-alerta-autonomo");
    const btnVoz = document.getElementById("btn-voz-asistente");

    if (btnVoz && input) {
        inicializarDictadoVoz(btnVoz, input);
    }

    if (form) {
        form.addEventListener("submit", async event => {
            event.preventDefault();
            const texto = input.value.trim();
            if (!texto) return;
            input.value = "";
            await enviarInstruccionAgentes(texto);
        });
    }

    document.querySelectorAll(".prompt-chip").forEach(chip => {
        chip.addEventListener("click", () => {
            const prompt = chip.dataset.prompt;
            if (prompt) enviarInstruccionAgentes(prompt);
        });
    });

    if (btnPiloto) {
        btnPiloto.addEventListener("click", ejecutarPilotoAutonomo);
    }
    if (btnAtajoSidebar) {
        btnAtajoSidebar.addEventListener("click", () => {
            navegarAVista("asistente");
            ejecutarPilotoAutonomo();
        });
    }
    if (btnAlertaDash) {
        btnAlertaDash.addEventListener("click", () => {
            navegarAVista("asistente");
            ejecutarPilotoAutonomo();
        });
    }

    document.addEventListener("ejecutar-piloto-ia", () => {
        ejecutarPilotoAutonomo();
    });

    cargarEstadoAgentes();
}

function inicializarDictadoVoz(boton, input) {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
        boton.addEventListener("click", () => {
            mostrarToast("Usa Chrome o Edge para dictado por voz en español", "info");
        });
        return;
    }

    const reconocimiento = new SpeechRec();
    reconocimiento.lang = "es-MX";
    reconocimiento.interimResults = false;
    reconocimiento.maxAlternatives = 1;
    let escuchando = false;

    boton.addEventListener("click", () => {
        if (escuchando) {
            reconocimiento.stop();
            return;
        }
        try {
            reconocimiento.start();
        } catch (e) {
            console.error(e);
        }
    });

    reconocimiento.addEventListener("start", () => {
        escuchando = true;
        boton.classList.add("listening");
        mostrarToast("🎙️ Escuchando instrucción para tus agentes...", "info");
    });

    reconocimiento.addEventListener("end", () => {
        escuchando = false;
        boton.classList.remove("listening");
    });

    reconocimiento.addEventListener("result", async event => {
        const texto = event.results?.[0]?.[0]?.transcript?.trim() || "";
        if (texto) {
            input.value = texto;
            await enviarInstruccionAgentes(texto);
            input.value = "";
        }
    });

    reconocimiento.addEventListener("error", () => {
        escuchando = false;
        boton.classList.remove("listening");
        mostrarToast("No se detectó audio o faltó permiso del micrófono", "warn");
    });
}

async function cargarEstadoAgentes() {
    try {
        const resp = await fetch("/api/asistente/estado");
        if (!resp.ok) return;
        const data = await resp.json();
        const subMotor = document.getElementById("sub-motor-ia");
        if (subMotor) {
            subMotor.textContent = data.gemini_activo
                ? `Gemini (${data.modelo})`
                : "Motor Multi-Agente Activo";
        }
    } catch (error) {
        console.error(error);
    }
}

function agregarBurbujaUsuario(texto) {
    const contenedor = document.getElementById("asistente-mensajes");
    const div = document.createElement("div");
    div.className = "ai-msg ai-msg-user";
    div.innerHTML = `
        <div class="ai-msg-header">👤 Vendedor</div>
        <div class="ai-msg-body">${escaparHTML(texto)}</div>
    `;
    contenedor.appendChild(div);
    contenedor.scrollTop = contenedor.scrollHeight;
}

function agregarIndicadorPensando() {
    const contenedor = document.getElementById("asistente-mensajes");
    const div = document.createElement("div");
    div.className = "ai-msg ai-msg-assistant ai-thinking";
    div.innerHTML = `
        <div class="ai-msg-header">🧠 Orquestador Central</div>
        <div class="ai-msg-body">Coordinando agentes de Inventario, CoDi (pey) y Proveedores...</div>
    `;
    contenedor.appendChild(div);
    contenedor.scrollTop = contenedor.scrollHeight;
    return div;
}

function agregarRespuestaAgentes(resultado) {
    const contenedor = document.getElementById("asistente-mensajes");
    const div = document.createElement("div");
    div.className = "ai-msg ai-msg-assistant";

    const badgesAgentes = [...new Set((resultado.trazas || []).map(t => `${t.icono} ${t.agente}`))]
        .map(nombre => `<span class="pill pill-ai">${escaparHTML(nombre)}</span>`)
        .join(" ");

    div.innerHTML = `
        <div class="ai-msg-header">
            <span>✦ Respuesta de la Red</span>
            <div class="ai-msg-pills">${badgesAgentes}</div>
        </div>
        <div class="ai-msg-body">${renderizarMarkdownLigero(resultado.respuesta || "")}</div>
        <div class="ai-msg-actions"></div>
    `;

    const zonaAcciones = div.querySelector(".ai-msg-actions");
    (resultado.acciones || []).forEach(acc => {
        if (acc.tipo === "cobro_codi") {
            const card = document.createElement("div");
            card.className = "inline-action-card";
            card.innerHTML = `
                <img src="${escaparHTML(acc.qr_url)}" alt="QR CoDi" class="inline-qr-thumb">
                <div>
                    <strong>Solicitud CoDi ${escaparHTML(acc.tipo_cobro.toUpperCase())}: ${escaparHTML(acc.referencia)}</strong>
                    <div class="cell-sub">Monto: ${formatearMoneda(acc.monto)} · 0% comisión vía pey</div>
                    <button type="button" class="btn-chip btn-chip-codi mt-6">⚡ Simular Webhook SPEI ahora</button>
                </div>
            `;
            card.querySelector("button").addEventListener("click", async e => {
                e.target.disabled = true;
                try {
                    await dispararWebhookPorReferencia(acc.referencia);
                    e.target.textContent = "✓ Liquidado en SPEI";
                } catch (err) {
                    e.target.disabled = false;
                    mostrarToast(err.message, "error");
                }
            });
            zonaAcciones.appendChild(card);
        } else if (acc.tipo === "orden_proveedor") {
            const card = document.createElement("div");
            card.className = "inline-action-card";
            card.innerHTML = `
                <div>
                    <strong>🚚 Orden ${escaparHTML(acc.folio)} → ${escaparHTML(acc.proveedor)}</strong>
                    <div class="cell-sub">Total: ${formatearMoneda(acc.total)} · Mensaje B2B enviado</div>
                    <button type="button" class="btn-chip mt-6">Ir a Proveedores B2B →</button>
                </div>
            `;
            card.querySelector("button").addEventListener("click", () => navegarAVista("proveedores"));
            zonaAcciones.appendChild(card);
        }
    });

    contenedor.appendChild(div);
    contenedor.scrollTop = contenedor.scrollHeight;
}

function actualizarTrazasYNodos(trazas) {
    const panel = document.getElementById("panel-trazas-agentes");
    const nodos = document.querySelectorAll(".agent-node-card");

    const agentesActivos = new Set((trazas || []).map(t => t.agente));
    nodos.forEach(nodo => {
        nodo.classList.toggle("node-active", agentesActivos.has(nodo.dataset.agent));
    });

    if (!panel) return;
    panel.innerHTML = "";

    if (!trazas || !trazas.length) {
        panel.innerHTML = '<p class="trace-empty">Sin herramientas invocadas en este turno.</p>';
        return;
    }

    trazas.forEach(t => {
        const item = document.createElement("div");
        item.className = "trace-step";
        item.innerHTML = `
            <div class="trace-step-top">
                <strong>${escaparHTML(t.icono)} ${escaparHTML(t.agente)}</strong>
                <code class="md-code">${escaparHTML(t.accion)}</code>
            </div>
            <p>${escaparHTML(t.detalle)}</p>
        `;
        panel.appendChild(item);
    });
}

async function refrescarEstadoGlobal() {
    await Promise.all([
        cargarResumen(),
        cargarMovimientos(),
        cargarInventario(),
        cargarPagos(),
        cargarProveedoresYOrdenes(),
    ]);
}

async function enviarInstruccionAgentes(mensaje) {
    if (!negocioActual) return;

    agregarBurbujaUsuario(mensaje);
    const pensando = agregarIndicadorPensando();
    const btnEnviar = document.getElementById("btn-enviar-asistente");
    if (btnEnviar) btnEnviar.disabled = true;

    try {
        const resp = await fetch(`/api/negocios/${negocioActual.id}/asistente/chat`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                mensaje,
                historial: historialConversacion,
            }),
        });
        const resultado = await resp.json();
        pensando.remove();

        if (!resp.ok) {
            throw new Error(resultado.error || "Error al ejecutar la red de agentes");
        }

        historialConversacion.push({ rol: "vendedor", contenido: mensaje });
        historialConversacion.push({ rol: "asistente", contenido: resultado.respuesta });

        agregarRespuestaAgentes(resultado);
        actualizarTrazasYNodos(resultado.trazas);
        await refrescarEstadoGlobal();
    } catch (error) {
        pensando.remove();
        mostrarToast(error.message, "error");
    } finally {
        if (btnEnviar) btnEnviar.disabled = false;
    }
}

export async function ejecutarPilotoAutonomo() {
    if (!negocioActual) return;

    agregarBurbujaUsuario("🚀 Ejecutar Piloto Automático: auditar inventario, contactar proveedores y preparar pagos CoDi.");
    const pensando = agregarIndicadorPensando();
    const btnPiloto = document.getElementById("btn-piloto-autonomo");
    if (btnPiloto) btnPiloto.disabled = true;

    try {
        const resp = await fetch(`/api/negocios/${negocioActual.id}/asistente/autonomo`, {
            method: "POST",
        });
        const resultado = await resp.json();
        pensando.remove();

        if (!resp.ok) {
            throw new Error(resultado.error || "No se pudo completar la rutina autónoma");
        }

        agregarRespuestaAgentes(resultado);
        actualizarTrazasYNodos(resultado.trazas);
        await refrescarEstadoGlobal();
        mostrarToast("Piloto Automático completado por la Red de Agentes", "success");
    } catch (error) {
        pensando.remove();
        mostrarToast(error.message, "error");
    } finally {
        if (btnPiloto) btnPiloto.disabled = false;
    }
}
