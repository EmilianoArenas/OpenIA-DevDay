export let negocioActual = null;

export async function cargarNegocios() {
    try {
        const respuesta = await fetch("/api/negocios");
        if (!respuesta.ok) {
            throw new Error("No se pudieron obtener los negocios");
        }

        const negocios = await respuesta.json();
        if (!Array.isArray(negocios) || negocios.length === 0) {
            negocioActual = null;
            mostrarNombreNegocio("Sin negocios registrados", "");
            return null;
        }

        negocioActual = negocios[0];
        mostrarNombreNegocio(negocioActual.nombre, negocioActual.descripcion || "CoDi SPEI activo");
        return negocioActual;
    } catch (error) {
        console.error("Error al cargar negocios:", error);
        mostrarNombreNegocio("Error al cargar negocio", "");
        return null;
    }
}

function mostrarNombreNegocio(nombre, subtitulo) {
    const elNombre = document.getElementById("nombre-negocio");
    const elAvatar = document.querySelector(".business-avatar");
    const elMeta = document.getElementById("clabe-negocio");

    if (elNombre) elNombre.textContent = nombre;
    if (elAvatar && nombre) elAvatar.textContent = nombre.trim().charAt(0).toUpperCase();
    if (elMeta && subtitulo) elMeta.textContent = subtitulo;
}
