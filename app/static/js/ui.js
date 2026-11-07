export function formatearMoneda(cantidad) {
    return new Intl.NumberFormat("es-MX", {
        style: "currency",
        currency: "MXN",
    }).format(Number(cantidad || 0));
}

export function mostrarToast(mensaje, tipo = "success") {
    const contenedor = document.getElementById("toast-container");
    if (!contenedor) return;

    const toast = document.createElement("div");
    toast.className = `toast toast-${tipo}`;
    toast.textContent = mensaje;
    contenedor.appendChild(toast);

    setTimeout(() => {
        toast.classList.add("toast-hide");
        setTimeout(() => toast.remove(), 260);
    }, 3800);
}

export function abrirMenuMovil() {
    const sidebar = document.getElementById("app-sidebar");
    const overlay = document.getElementById("sidebar-overlay");
    if (sidebar) sidebar.classList.add("sidebar-open");
    if (overlay) overlay.classList.remove("hidden");
    document.body.classList.add("no-scroll");
}

export function cerrarMenuMovil() {
    const sidebar = document.getElementById("app-sidebar");
    const overlay = document.getElementById("sidebar-overlay");
    if (sidebar) sidebar.classList.remove("sidebar-open");
    if (overlay) overlay.classList.add("hidden");
    document.body.classList.remove("no-scroll");
}

export function navegarAVista(vistaSeleccionada) {
    const enlaces = document.querySelectorAll(".nav-link");
    const vistas = document.querySelectorAll(".page-view");

    vistas.forEach(vista => vista.classList.add("hidden"));
    const destino = document.getElementById(`vista-${vistaSeleccionada}`);
    if (destino) {
        destino.classList.remove("hidden");
    }

    enlaces.forEach(enlace => {
        enlace.classList.toggle("active", enlace.dataset.view === vistaSeleccionada);
    });

    cerrarMenuMovil();
    window.scrollTo({ top: 0, behavior: "smooth" });
}

export function escaparHTML(texto) {
    const div = document.createElement("div");
    div.textContent = String(texto ?? "");
    return div.innerHTML;
}

export function renderizarMarkdownLigero(texto) {
    const seguro = escaparHTML(texto);
    return seguro
        .replace(/^### (.+)$/gm, '<h4 class="md-h3">$1</h4>')
        .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
        .replace(/\*(.+?)\*/g, "<em>$1</em>")
        .replace(/`([^`]+)`/g, '<code class="md-code">$1</code>')
        .replace(/^\s*-\s+(.+)$/gm, '<div class="md-li">• $1</div>')
        .replace(/\n/g, "<br>");
}
