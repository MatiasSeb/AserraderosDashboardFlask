// Dashboard de la planta: consulta la API cada pocos segundos y redibuja.
// Todo el texto que viene de la base se pone con textContent, nunca como HTML.
(function () {
    "use strict";

    const config = JSON.parse(document.getElementById("config-plataforma").textContent);
    const css = getComputedStyle(document.documentElement);
    const color = (nombre) => css.getPropertyValue(nombre).trim();
    const COLOR_LINEA = color("--app-madera");
    const COLOR_UMBRAL = color("--app-falla");
    const COLOR_BARRA = color("--app-bosque");

    const ESTADOS = {
        operando: "Operando",
        detenida: "Detenida",
        mantencion: "Mantención",
        alarma: "En alarma",
        sin_datos: "Sin datos",
    };
    const SEVERIDAD_CLASE = { alta: "text-bg-danger", media: "text-bg-warning", baja: "text-bg-secondary" };

    const num = new Intl.NumberFormat("es-CL", { maximumFractionDigits: 1 });
    const hora = new Intl.DateTimeFormat("es-CL", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    const horaCorta = new Intl.DateTimeFormat("es-CL", { hour: "2-digit", minute: "2-digit" });
    const fechaHora = new Intl.DateTimeFormat("es-CL", { dateStyle: "short", timeStyle: "short" });

    const $ = (id) => document.getElementById(id);
    const selMaquina = $("sel-maquina");
    const selVariable = $("sel-variable");
    const selVentana = $("sel-ventana");
    const enVivo = $("en-vivo");

    let maquinaElegida = null;
    let graficoSerie = null;
    let graficoProduccion = null;
    const sparks = new Map();

    function el(tag, clase, texto) {
        const nodo = document.createElement(tag);
        if (clase) nodo.className = clase;
        if (texto !== undefined && texto !== null) nodo.textContent = texto;
        return nodo;
    }

    function hace(iso) {
        if (!iso) return "sin lecturas";
        const seg = Math.max(0, Math.round((Date.now() - new Date(iso)) / 1000));
        if (seg < 60) return `hace ${seg} s`;
        if (seg < 3600) return `hace ${Math.round(seg / 60)} min`;
        if (seg < 86400) return `hace ${Math.round(seg / 3600)} h`;
        return fechaHora.format(new Date(iso));
    }

    function estadoConexion(clase, texto) {
        enVivo.className = `en-vivo ${clase}`;
        enVivo.querySelector(".texto").textContent = texto;
    }

    async function pedir(url, params) {
        const q = params ? `?${new URLSearchParams(params)}` : "";
        const resp = await fetch(url + q, { headers: { Accept: "application/json" }, credentials: "same-origin" });
        if (resp.redirected || resp.status === 401) {
            window.location.reload();
            throw new Error("sesión expirada");
        }
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        return resp.json();
    }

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
        $("ultima-lectura").textContent = `Última lectura ${hace(datos.ultima_lectura)} · se actualiza cada ${config.intervalo_ms / 1000} s`;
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
                dato("Temp.", u.temperatura_c, "°C", config.umbrales.temperatura_c),
                dato("Vibración", u.vibracion_mm_s, "mm/s", config.umbrales.vibracion_mm_s),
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
        $("csv-serie").href = `${config.urls.serie}?${new URLSearchParams({ maquina_id: maquinaElegida, variable, minutos: selVentana.value, formato: "csv" })}`;
        const datos = await pedir(config.urls.serie, { maquina_id: maquinaElegida, variable, minutos: selVentana.value });
        const puntos = datos.puntos.map((p) => ({ x: new Date(p.t), y: p.v }));
        const formato = Number(selVentana.value) > 60 ? horaCorta : hora;
        const etiquetas = puntos.map((p) => formato.format(p.x));
        const valores = puntos.map((p) => p.y);
        const umbral = datos.umbral;

        const sets = [{ label: `${selVariable.selectedOptions[0].textContent.trim()}`, data: valores, borderColor: COLOR_LINEA, backgroundColor: COLOR_LINEA + "22", fill: true, borderWidth: 2, pointRadius: 0, tension: 0.25 }];
        if (umbral !== null && umbral !== undefined) {
            sets.push({ label: `Umbral (${umbral} ${unidad})`, data: valores.map(() => umbral), borderColor: COLOR_UMBRAL, borderDash: [6, 4], borderWidth: 1.5, pointRadius: 0, fill: false });
        }

        if (!graficoSerie) {
            graficoSerie = new Chart($("grafico-serie"), {
                type: "line",
                data: { labels: etiquetas, datasets: sets },
                options: {
                    responsive: true, maintainAspectRatio: false, animation: false,
                    interaction: { mode: "index", intersect: false },
                    plugins: { legend: { position: "bottom", labels: { boxWidth: 12 } } },
                    scales: { x: { ticks: { maxTicksLimit: 8, autoSkip: true } }, y: { title: { display: true, text: unidad } } },
                },
            });
        } else {
            graficoSerie.data.labels = etiquetas;
            graficoSerie.data.datasets = sets;
            graficoSerie.options.scales.y.title.text = unidad;
            graficoSerie.update();
        }
    }

    // --- Producción --------------------------------------------------------
    async function actualizarProduccion() {
        const datos = await pedir(config.urls.produccion, { horas: 24 });
        const etiquetas = datos.horas.map((h) => horaCorta.format(new Date(h.t)));
        const valores = datos.horas.map((h) => h.volumen_m3);
        if (!graficoProduccion) {
            graficoProduccion = new Chart($("grafico-produccion"), {
                type: "bar",
                data: { labels: etiquetas, datasets: [{ label: "Volumen (m³)", data: valores, backgroundColor: COLOR_BARRA, borderRadius: 4 }] },
                options: {
                    responsive: true, maintainAspectRatio: false, animation: false,
                    plugins: { legend: { display: false } },
                    scales: { y: { beginAtZero: true, title: { display: true, text: "m³" } } },
                },
            });
        } else {
            graficoProduccion.data.labels = etiquetas;
            graficoProduccion.data.datasets[0].data = valores;
            graficoProduccion.update();
        }
    }

    // --- Alarmas ------------------------------------------------------------
    // Cerrar pide una segunda confirmación en el mismo botón (sin diálogos del
    // navegador). Se recuerda qué alarma está confirmando para que el refresco
    // no la pierda.
    let confirmando = null;
    let confirmandoHasta = 0;

    function urlAccion(plantilla, id) {
        return plantilla.replace(/\/0\/(reconocer|cerrar)$/, `/${id}/$1`);
    }

    async function enviarAccion(plantilla, id) {
        const resp = await fetch(urlAccion(plantilla, id), {
            method: "POST",
            credentials: "same-origin",
            headers: { Accept: "application/json", "Content-Type": "application/json", "X-CSRFToken": config.csrf },
            body: "{}",
        });
        if (resp.redirected || resp.status === 401) {
            window.location.reload();
            return;
        }
        if (!resp.ok && resp.status !== 409) {
            const datos = await resp.json().catch(() => ({}));
            throw new Error(datos.error || `HTTP ${resp.status}`);
        }
    }

    function botonAccion(texto, clase, alHacer) {
        const b = el("button", `btn btn-sm ${clase}`, texto);
        b.type = "button";
        b.addEventListener("click", async () => {
            b.disabled = true;
            try {
                await alHacer();
            } catch (err) {
                console.error(err);
                b.disabled = false;
                b.textContent = "No se pudo, reintentar";
                return;
            }
            refrescar();
        });
        return b;
    }

    function filaAlarma(a) {
        const fila = el("div", "alarma");
        fila.append(el("span", `badge ${SEVERIDAD_CLASE[a.severidad] || "text-bg-secondary"}`, a.severidad));
        const texto = el("div", "flex-grow-1");
        texto.append(el("div", "fw-semibold", a.mensaje));
        texto.append(el("div", "small app-muted", `${a.maquina} · ${a.codigo} · ${hace(a.registrado_en)}`));
        if (a.reconocida) {
            texto.append(el("div", "small alarma-vista", `Vista por ${a.reconocida.por} · ${hace(a.reconocida.en)}`));
        }

        const acciones = el("div", "alarma-acciones");
        if (!a.reconocida) {
            acciones.append(botonAccion("Reconocer", "btn-outline-secondary", () => enviarAccion(config.urls.reconocer, a.id)));
        }
        const pidiendo = confirmando === a.id && Date.now() < confirmandoHasta;
        const cerrar = el("button", `btn btn-sm ${pidiendo ? "btn-danger" : "btn-outline-danger"}`, pidiendo ? "¿Cerrar? Sí" : "Cerrar");
        cerrar.type = "button";
        cerrar.addEventListener("click", async () => {
            if (!(confirmando === a.id && Date.now() < confirmandoHasta)) {
                confirmando = a.id;
                confirmandoHasta = Date.now() + 5000;
                cerrar.className = "btn btn-sm btn-danger";
                cerrar.textContent = "¿Cerrar? Sí";
                setTimeout(() => {
                    if (confirmando === a.id && Date.now() >= confirmandoHasta) {
                        confirmando = null;
                        cerrar.className = "btn btn-sm btn-outline-danger";
                        cerrar.textContent = "Cerrar";
                    }
                }, 5100);
                return;
            }
            confirmando = null;
            cerrar.disabled = true;
            try {
                await enviarAccion(config.urls.cerrar, a.id);
            } catch (err) {
                console.error(err);
                cerrar.disabled = false;
                cerrar.textContent = "No se pudo, reintentar";
                return;
            }
            refrescar();
        });
        acciones.append(cerrar);
        texto.append(acciones);
        fila.append(texto);
        return fila;
    }

    async function actualizarAlarmas() {
        const datos = await pedir(config.urls.alarmas, { abiertas: 1, limite: 8 });
        const cont = $("lista-alarmas");
        if (!datos.alarmas.length) {
            cont.replaceChildren(el("p", "app-muted mb-0", "No hay alarmas abiertas."));
            return;
        }
        cont.replaceChildren(...datos.alarmas.map(filaAlarma));
    }

    // --- Ciclo -------------------------------------------------------------
    let ocupado = false;
    async function ciclo() {
        if (ocupado || document.hidden) return;
        ocupado = true;
        try {
            const resumen = await pedir(config.urls.resumen);
            pintarKpis(resumen);
            pintarMaquinas(resumen.maquinas);
            await Promise.all([actualizarSerie(), actualizarProduccion(), actualizarAlarmas()]);
            estadoConexion("activo", `En vivo · ${hora.format(new Date())}`);
        } catch (err) {
            console.error(err);
            estadoConexion("error", "Sin conexión con la base, reintentando");
        } finally {
            ocupado = false;
        }
    }

    function refrescar() {
        ciclo();
    }

    selMaquina.addEventListener("change", () => elegirMaquina(selMaquina.value));
    selVariable.addEventListener("change", actualizarSerie);
    selVentana.addEventListener("change", actualizarSerie);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) ciclo(); });

    ciclo();
    setInterval(ciclo, config.intervalo_ms);
})();
