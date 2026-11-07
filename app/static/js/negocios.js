
// Negocio seleccionado actualmente
export let negocioActual = null;

/**
 * Obtiene los negocios disponibles desde Flask*/
export async function cargarNegocios() {
    try {
        const respuesta = await fetch("/api/negocios");

        if (!respuesta.ok) {
            throw new Error("No se pudieron obtener los negocios");
        }

        const negocios = await respuesta.json();

        if (!Array.isArray(negocios) || negocios.length === 0) {
            negocioActual = null;
            mostrarSinNegocios();
            return;
        }

        negocioActual = negocios[0];

        mostrarNombreNegocio(negocioActual.nombre);

        // Devolvemos el negocio para que otros módulos puedan utilizarlo.
        return negocioActual;

    } catch (error) {
        console.error("Error al cargar negocios:", error);
        mostrarErrorNegocios();
    }
}

/**
 * Actualiza el nombre del negocio en el encabezado.*/
function mostrarNombreNegocio(nombre) {
    const elemento = document.getElementById("nombre-negocio");

    if (elemento) {
        elemento.textContent = nombre;
    }
}

/*Muestra un mensaje cuando todavía no hay negocios*/
function mostrarSinNegocios() {
    mostrarNombreNegocio("Sin negocios registrados");
}

/* Informa si ocurrió un error al consultar los negocios.*/
function mostrarErrorNegocios() {
    mostrarNombreNegocio("Error al cargar negocio");
}
