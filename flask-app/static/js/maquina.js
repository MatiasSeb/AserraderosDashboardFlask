// Detalle de una máquina: todas sus variables, alarmas, OEE por turno y producción.
// Las piezas comunes (alarmas, gráficos, ciclo en vivo) están en comun.js.
(function () {
    "use strict";

    const config = JSON.parse(document.getElementById("config-maquina").textContent);
    const { ESTADOS, num, hace, el, pedir, pct, filaAlarma, cicloEnVivo, etiquetaTurno, celdaOee } = window.Planta;
    const $ = (id) => document.getElementById(id);
    const selVentana = $("sel-ventana");
    const graficos = new Map();
    let graficoBarras = null;
    let vivo = null;

    function pintarMaquina(m, modo) {
        const estado = m.ultima ? m.ultima.estado : "sin_datos";
        const badge = $("estado-maquina");
        badge.className = `estado ms-2 estado-${estado}`;
        badge.textContent = ESTADOS[estado] || estado;
        const refresco = modo === "push" ? "se actualiza al llegar datos" : `se actualiza cada ${config.intervalo_ms / 1000} s`;
        $("ultima-lectura").textContent = `última lectura ${hace(m.ultima && m.ultima.registrado_en)} · ${refresco}`;
        document.querySelectorAll("[data-valor]").forEach((nodo) => {
            const clave = nodo.dataset.valor;
            const valor = m.ultima ? m.ultima[clave] : null;
            const umbral = m.umbrales[clave];
            nodo.textContent = valor === null || valor === undefined ? "–" : num.format(valor);
            nodo.classList.toggle("alto", umbral !== undefined && valor > umbral);
            document.querySelector(`[data-umbral="${clave}"]`).textContent = umbral !== undefined ? `umbral ${num.format(umbral)}` : "\u00a0";
        });
    }

    async function actualizarVariables() {
        const minutos = Number(selVentana.value);
        await Promise.all([...document.querySelectorAll("[data-grafico]")].map(async (canvas) => {
            const variable = canvas.dataset.grafico;
            const params = { maquina_id: config.maquina_id, variable, minutos };
            document.querySelector(`[data-csv="${variable}"]`).href = `${config.urls.serie}?${new URLSearchParams({ ...params, formato: "csv" })}`;
            const datos = await pedir(config.urls.serie, params);
            graficos.set(variable, window.Planta.graficoSerie(graficos.get(variable), canvas, datos, {
                etiqueta: canvas.dataset.etiqueta, unidad: canvas.dataset.unidad, minutos,
            }));
        }));
    }

    async function actualizarAlarmas() {
        const [abiertas, todas] = await Promise.all([
            pedir(config.urls.alarmas, { abiertas: 1, limite: 20, maquina_id: config.maquina_id }),
            pedir(config.urls.alarmas, { abiertas: 0, limite: 8, maquina_id: config.maquina_id }),
        ]);
        const ids = new Set(abiertas.alarmas.map((a) => a.id));
        const lista = [...abiertas.alarmas, ...todas.alarmas.filter((a) => !ids.has(a.id)).slice(0, 5)];
        const cont = $("lista-alarmas");
        if (!lista.length) {
            cont.replaceChildren(el("p", "app-muted mb-0", "Esta máquina no tiene alarmas."));
            return;
        }
        const opciones = { urls: config.urls, csrf: config.csrf, refrescar: () => vivo.refrescar() };
        cont.replaceChildren(...lista.map((a) => filaAlarma(a, opciones)));
    }

    let oeePedido = 0;
    async function actualizarOee() {
        if (Date.now() - oeePedido < 60000) return;
        oeePedido = Date.now();
        const datos = await pedir(config.urls.oee, { turnos: 6, maquina_id: config.maquina_id });
        const filas = [...datos.turnos].reverse().map((t) => {
            const m = t.maquinas[0];
            const tr = el("tr");
            tr.append(
                el("td", null, etiquetaTurno(t)),
                el("td", "text-end", pct(m.disponibilidad)),
                el("td", "text-end", pct(m.rendimiento)),
                el("td", "text-end", pct(m.calidad)),
                celdaOee(m),
                el("td", "text-end", `${num.format(m.volumen_m3)} m³`),
            );
            return tr;
        });
        $("oee-cuerpo").replaceChildren(...filas);
        const m = datos.turnos.length ? datos.turnos[0].maquinas[0] : null;
        if (m && m.capacidad_m3_h !== null) {
            $("capacidad").textContent = `capacidad ${num.format(m.capacidad_m3_h)} m³/h (${m.capacidad_origen})`;
        }
    }

    async function actualizarProduccion() {
        const datos = await pedir(config.urls.produccion, { horas: 24, maquina_id: config.maquina_id });
        graficoBarras = window.Planta.graficoProduccion(graficoBarras, $("grafico-produccion"), datos);
    }

    async function dibujar(modo) {
        const m = await pedir(config.urls.maquina);
        pintarMaquina(m, modo);
        await Promise.all([actualizarVariables(), actualizarAlarmas(), actualizarOee(), actualizarProduccion()]);
    }

    selVentana.addEventListener("change", actualizarVariables);
    vivo = cicloEnVivo({ urlEventos: config.urls.eventos, intervaloMs: config.intervalo_ms, dibujar });
})();
