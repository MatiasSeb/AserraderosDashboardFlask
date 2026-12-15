// Comportamiento común: mostrar contraseña y llenar modales de editar/borrar.
(function () {
    "use strict";

    document.addEventListener("click", function (ev) {
        const boton = ev.target.closest("[data-toggle-pwd]");
        if (!boton) return;
        const input = boton.parentElement.querySelector("input");
        const mostrar = input.type === "password";
        input.type = mostrar ? "text" : "password";
        boton.setAttribute("aria-pressed", String(mostrar));
        boton.setAttribute("aria-label", mostrar ? "Ocultar contraseña" : "Mostrar contraseña");
        boton.querySelector("i").className = mostrar ? "bi bi-eye-slash" : "bi bi-eye";
    });

    // Un botón que abre un modal puede traer:
    //   data-form-action="/ruta"      -> action del <form> del modal
    //   data-fill='{"campo": "valor"}' -> valores de los campos por name,
    //                                     y textos con data-fill-text="campo"
    document.addEventListener("show.bs.modal", function (ev) {
        const origen = ev.relatedTarget;
        if (!origen) return;
        const modal = ev.target;
        const form = modal.querySelector("form");
        if (form && origen.dataset.formAction) form.action = origen.dataset.formAction;
        if (!origen.dataset.fill) return;
        const datos = JSON.parse(origen.dataset.fill);
        Object.entries(datos).forEach(function ([nombre, valor]) {
            modal.querySelectorAll(`[name="${nombre}"]`).forEach(function (campo) { campo.value = valor; });
            modal.querySelectorAll(`[data-fill-text="${nombre}"]`).forEach(function (nodo) { nodo.textContent = valor; });
        });
    });
})();
