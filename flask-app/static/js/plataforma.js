// Dashboard de la planta. Escucha /api/planta/eventos (SSE) y redibuja cuando
// cambia algo; si no hay eventos en vivo, consulta la API cada pocos segundos.
// Las piezas comunes (alarmas, gráficos, ciclo en vivo) están en comun.js.
(function () {
    "use strict";

    const config = JSON.parse(document.getElementById("config-plataforma").textContent);
    const {
        COLOR_LINEA, ESTADOS, num, hace, el, pedir, filaAlarma, cicloEnVivo, etiquetaTurno, celdaOee,
    } = window.Planta;

    const $ = (id) => document.getElementById(id);
    const selMaquina = $("sel-maquina");
    const selVariable = $("sel-variable");
    const selVentana = $("sel-ventana");

    const selLinea = $("sel-linea");
    // La línea elegida queda en la URL (?linea=ID) para que sobreviva al recargar.
    let lineaElegida = new URLSearchParams(window.location.search).get("linea") || "";
    if (selLinea) {
        if (![...selLinea.options].some((o) => o.value === lineaElegida)) lineaElegida = "";
        selLinea.value = lineaElegida;
    } else {
        lineaElegida = "";
    }
    const filtroLinea = () => (lineaElegida ? { linea_id: lineaElegida } : {});
    const urlMaquina = (id) => config.urls.maquina.replace(/\/0$/, `/${id}`);
    let maquinaElegida = null;
    let modo = "polling";
    let grafico = null;
    let graficoBarras = null;
    const sparks = new Map();
    let vivo = null;

    // --- KPIs y máquinas -------------------------------------------------
    function pintarKpis(datos) {
        const k = datos.kpis;
        const set = (clave, valor) => {
            document.querySelector(`[data-kpi="${clave}"]`).textContent = valor;
        };
        set("operando", `${k.maquinas_operando} / ${k.maquinas_total}`);
        set("operando-sub", "según su última lectura");
        set("volumen", `${num.format(k.volumen_24h_m3)} m³`);
        set("volumen-sub", `${num.format(k.troncos_24h)} troncos`);
        set("rechazo", k.rechazo_24h_pct === null ? "–" : `${num.format(k.rechazo_24h_pct)} %`);
        set("alarmas", String(k.alarmas_abiertas));
        const refresco = modo === "push" ? "se actualiza al llegar datos" : `se actualiza cada ${config.intervalo_ms / 1000} s`;
        $("ultima-lectura").textContent = `Última lectura ${hace(datos.ultima_lectura)} · ${refresco}`;
    }

    function dato(etiqueta, valor, unidad, umbral) {
        const celda = el("div");
        celda.append(etiqueta);
        const b = el("b", umbral !== undefined && valor > umbral ? "alto" : "", `${num.format(valor)} ${unidad}`);
        celda.append(b);
        return celda;
    }

    function tarjetaMaquina(m) {
        const col = el("div", "col-sm-6 col-lg-4 col-xxl-3");
        const boton = el("button", "app-card maquina");
        boton.type = "button";
        boton.dataset.id = m.id;
        boton.setAttribute("aria-pressed", String(m.id === maquinaElegida));
        if (m.id === maquinaElegida) boton.classList.add("seleccionada");

        const cabeza = el("div", "d-flex justify-content-between align-items-start gap-2");
        const titulo = el("div");
        titulo.append(el("div", "maquina-nombre", m.nombre));
        titulo.append(el("div", "small app-muted", `${m.linea} · ${m.tipo}`));
        const estado = m.ultima ? m.ultima.estado : "sin_datos";
        cabeza.append(titulo, el("span", `estado estado-${estado}`, ESTADOS[estado] || estado));
        boton.append(cabeza);

        if (m.ultima) {
            const u = m.ultima;
            const grid = el("div", "maquina-datos");
            grid.append(
                dato("RPM", u.rpm, ""),
                dato("Temp.", u.temperatura_c, "°C", m.umbrales.temperatura_c),
                dato("Vibración", u.vibracion_mm_s, "mm/s", m.umbrales.vibracion_mm_s),
            );
            boton.append(grid);
            // Chart.js con responsive necesita un contenedor propio de alto fijo;
            // si el canvas cuelga directo de la tarjeta, la agranda en cada redibujo.
            const caja = el("div", "maquina-spark");
            const canvas = el("canvas");
            canvas.setAttribute("aria-hidden", "true");
            caja.append(canvas);
            boton.append(caja);
            boton.append(el("div", "small app-muted mt-1", hace(u.registrado_en)));
            requestAnimationFrame(() => dibujarSpark(m.id, canvas, m.spark));
        } else {
            boton.append(el("p", "small app-muted mt-2 mb-0", "Sin lecturas todavía"));
        }
        if (!m.activa) boton.append(el("span", "badge text-bg-light border mt-2", "Fuera de servicio"));

        boton.addEventListener("click", () => elegirMaquina(m.id));
        col.append(boton);
        return col;
    }

    function dibujarSpark(id, canvas, valores) {
        const previo = sparks.get(id);
        if (previo) previo.destroy();
        sparks.set(id, new Chart(canvas, {
            type: "line",
            data: { labels: valores.map((_, i) => i), datasets: [{ data: valores, borderColor: COLOR_LINEA, borderWidth: 1.5, pointRadius: 0, tension: 0.3 }] },
            options: {
                responsive: true, maintainAspectRatio: false, animation: false,
                plugins: { legend: { display: false }, tooltip: { enabled: false } },
                scales: { x: { display: false }, y: { display: false } },
                events: [],
            },
        }));
    }

    function pintarMaquinas(maquinas) {
        const cont = $("maquinas");
        sparks.forEach((g) => g.destroy());
        sparks.clear();
        cont.replaceChildren(...maquinas.map(tarjetaMaquina));

        const actual = selMaquina.value;
        selMaquina.replaceChildren(...maquinas.map((m) => {
            const op = el("option", null, `${m.nombre} · ${m.linea}`);
            op.value = m.id;
            return op;
        }));
        // Si la máquina elegida quedó fuera del filtro de línea, se elige otra.
        if (maquinaElegida !== null && !maquinas.some((m) => m.id === maquinaElegida)) maquinaElegida = null;
        if (maquinaElegida === null && maquinas.length) maquinaElegida = maquinas.find((m) => m.ultima)?.id ?? maquinas[0].id;
        selMaquina.value = String(maquinaElegida ?? actual);
    }

    function elegirMaquina(id) {
        maquinaElegida = Number(id);
        selMaquina.value = String(maquinaElegida);
        document.querySelectorAll(".maquina").forEach((b) => {
            const sel = Number(b.dataset.id) === maquinaElegida;
            b.classList.toggle("seleccionada", sel);
            b.setAttribute("aria-pressed", String(sel));
        });
        actualizarSerie();
    }

    // --- Tendencia --------------------------------------------------------
    async function actualizarSerie() {
        if (maquinaElegida === null) return;
        const variable = selVariable.value;
        const unidad = selVariable.selectedOptions[0].dataset.unidad;
        const minutos = Number(selVentana.value);
        $("csv-serie").href = `${config.urls.serie}?${new URLSearchParams({ maquina_id: maquinaElegida, variable, minutos, formato: "csv" })}`;
        $("ver-detalle").href = urlMaquina(maquinaElegida);
        const datos = await pedir(config.urls.serie, { maquina_id: maquinaElegida, variable, minutos });
        grafico = window.Planta.graficoSerie(grafico, $("grafico-serie"), datos, {
            etiqueta: selVariable.selectedOptions[0].textContent.trim(), unidad, minutos,
        });
    }

    // --- Producción --------------------------------------------------------
    async function actualizarProduccion() {
        const params = { horas: 24, ...filtroLinea() };
        $("csv-produccion").href = `${config.urls.produccion}?${new URLSearchParams({ ...params, formato: "csv" })}`;
        const datos = await pedir(config.urls.produccion, params);
        graficoBarras = window.Planta.graficoProduccion(graficoBarras, $("grafico-produccion"), datos);
    }

    // --- OEE por turno ------------------------------------------------------
    // Pesa más que el resto, así que se pide como mucho una vez por minuto.
    let oeePedido = 0;
    let oeeLinea = null;
    async function actualizarOee() {
        if (Date.now() - oeePedido < 60000 && oeeLinea === lineaElegida) return;
        oeePedido = Date.now();
        oeeLinea = lineaElegida;
        const datos = await pedir(config.urls.oee, { turnos: 3, ...filtroLinea() });
        const cabeza = $("oee-cabeza");
        cabeza.replaceChildren(el("th", null, "Máquina"), ...datos.turnos.map((t) => el("th", "text-end", etiquetaTurno(t))));
        const filas = [];
        const planta = el("tr", "oee-planta");
        planta.append(el("td", "fw-semibold", lineaElegida ? "Toda la línea" : "Toda la planta"), ...datos.turnos.map((t) => celdaOee(t.planta)));
        filas.push(planta);
        const maquinas = datos.turnos.length ? datos.turnos[0].maquinas : [];
        maquinas.forEach((m, i) => {
            const tr = el("tr");
            const td = el("td");
            const a = el("a", null, m.nombre);
            a.href = urlMaquina(m.id);
            td.append(a, el("span", "small app-muted ms-2", m.linea));
            tr.append(td, ...datos.turnos.map((t) => celdaOee(t.maquinas[i])));
            filas.push(tr);
        });
        $("oee-cuerpo").replaceChildren(...filas);
    }

    // --- Alarmas ------------------------------------------------------------
    async function actualizarAlarmas() {
        const datos = await pedir(config.urls.alarmas, { abiertas: 1, limite: 6, ...filtroLinea() });
        const cont = $("lista-alarmas");
        if (!datos.alarmas.length) {
            cont.replaceChildren(el("p", "app-muted mb-0", "No hay alarmas abiertas."));
            return;
        }
        const opciones = { urls: config.urls, csrf: config.csrf, refrescar: () => vivo.refrescar(), urlMaquina };
        cont.replaceChildren(...datos.alarmas.map((a) => filaAlarma(a, opciones)));
    }

    // --- Ciclo -------------------------------------------------------------
    async function dibujar(modoActual) {
        modo = modoActual;
        const resumen = await pedir(config.urls.resumen, filtroLinea());
        pintarKpis(resumen);
        pintarMaquinas(resumen.maquinas);
        await Promise.all([actualizarSerie(), actualizarProduccion(), actualizarAlarmas(), actualizarOee()]);
    }

    selMaquina.addEventListener("change", () => elegirMaquina(selMaquina.value));
    selVariable.addEventListener("change", actualizarSerie);
    selVentana.addEventListener("change", actualizarSerie);
    if (selLinea) {
        selLinea.addEventListener("change", () => {
            lineaElegida = selLinea.value;
            const url = new URL(window.location.href);
            if (lineaElegida) url.searchParams.set("linea", lineaElegida);
            else url.searchParams.delete("linea");
            history.replaceState(null, "", url);
            vivo.refrescar();
        });
    }

    vivo = cicloEnVivo({ urlEventos: config.urls.eventos, intervaloMs: config.intervalo_ms, dibujar });
})();
