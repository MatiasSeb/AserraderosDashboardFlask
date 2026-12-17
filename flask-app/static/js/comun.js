// Piezas que comparten el dashboard (/plataforma) y el detalle de máquina.
// Todo el texto que viene de la base se pone con textContent, nunca como HTML.
(function () {
    "use strict";

    const css = getComputedStyle(document.documentElement);
    const color = (nombre) => css.getPropertyValue(nombre).trim();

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
    const diaCorto = new Intl.DateTimeFormat("es-CL", { day: "2-digit", month: "2-digit" });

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

    function pct(valor) {
        return valor === null || valor === undefined ? "–" : `${Math.round(valor * 100)} %`;
    }

    // Clase de color para un OEE: ≥ 85 % de clase mundial, ≥ 60 % aceptable.
    function claseOee(valor) {
        if (valor === null || valor === undefined) return "oee-sin";
        if (valor >= 0.85) return "oee-bueno";
        if (valor >= 0.6) return "oee-medio";
        return "oee-bajo";
    }

    function etiquetaTurno(t) {
        return `${t.nombre} · ${diaCorto.format(new Date(t.inicio))}${t.en_curso ? " (en curso)" : ""}`;
    }

    function estadoConexion(clase, texto) {
        const enVivo = document.getElementById("en-vivo");
        enVivo.className = `en-vivo ${clase}`;
        enVivo.querySelector(".texto").textContent = texto;
    }

    async function pedir(url, params) {
        const q = params && Object.keys(params).length ? `?${new URLSearchParams(params)}` : "";
        const resp = await fetch(url + q, { headers: { Accept: "application/json" }, credentials: "same-origin" });
        if (resp.redirected || resp.status === 401) {
            window.location.reload();
            throw new Error("sesión expirada");
        }
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        return resp.json();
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

    async function enviarAccion(plantilla, id, csrf) {
        const resp = await fetch(urlAccion(plantilla, id), {
            method: "POST",
            credentials: "same-origin",
            headers: { Accept: "application/json", "Content-Type": "application/json", "X-CSRFToken": csrf },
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

    function botonAccion(texto, clase, alHacer, refrescar) {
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

    // opciones: { urls: {reconocer, cerrar}, csrf, refrescar, urlMaquina(a) opcional }
    function filaAlarma(a, opciones) {
        const fila = el("div", "alarma");
        fila.append(el("span", `badge ${SEVERIDAD_CLASE[a.severidad] || "text-bg-secondary"}`, a.severidad));
        const texto = el("div", "flex-grow-1");
        texto.append(el("div", "fw-semibold", a.mensaje));
        const meta = el("div", "small app-muted");
        if (opciones.urlMaquina && a.maquina_id !== undefined) {
            const enlace = el("a", "link-secondary", a.maquina);
            enlace.href = opciones.urlMaquina(a.maquina_id);
            meta.append(enlace);
        } else {
            meta.append(a.maquina);
        }
        meta.append(` · ${a.codigo} · ${hace(a.registrado_en)}`);
        texto.append(meta);
        if (a.cerrada) {
            texto.append(el("div", "small app-muted", `Cerrada por ${a.cerrada.por} · ${hace(a.cerrada.en)}`));
        } else if (a.resuelta) {
            texto.append(el("div", "small app-muted", "Resuelta"));
        } else if (a.reconocida) {
            texto.append(el("div", "small alarma-vista", `Vista por ${a.reconocida.por} · ${hace(a.reconocida.en)}`));
        }
        if (a.resuelta) {
            fila.append(texto);
            return fila;
        }

        const acciones = el("div", "alarma-acciones");
        if (!a.reconocida) {
            acciones.append(botonAccion("Reconocer", "btn-outline-secondary",
                () => enviarAccion(opciones.urls.reconocer, a.id, opciones.csrf), opciones.refrescar));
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
                await enviarAccion(opciones.urls.cerrar, a.id, opciones.csrf);
            } catch (err) {
                console.error(err);
                cerrar.disabled = false;
                cerrar.textContent = "No se pudo, reintentar";
                return;
            }
            opciones.refrescar();
        });
        acciones.append(cerrar);
        texto.append(acciones);
        fila.append(texto);
        return fila;
    }

    // --- Gráficos -------------------------------------------------------------
    // Crea o actualiza (si ya existe) la línea de una variable con su umbral.
    function graficoSerie(grafico, canvas, datos, { etiqueta, unidad, minutos }) {
        const puntos = datos.puntos.map((p) => ({ x: new Date(p.t), y: p.v }));
        const formato = minutos > 60 ? horaCorta : hora;
        const etiquetas = puntos.map((p) => formato.format(p.x));
        const valores = puntos.map((p) => p.y);
        const COLOR_LINEA = color("--app-madera");
        const sets = [{ label: etiqueta, data: valores, borderColor: COLOR_LINEA, backgroundColor: COLOR_LINEA + "22", fill: true, borderWidth: 2, pointRadius: 0, tension: 0.25 }];
        if (datos.umbral !== null && datos.umbral !== undefined) {
            sets.push({ label: `Umbral (${datos.umbral} ${unidad})`, data: valores.map(() => datos.umbral), borderColor: color("--app-falla"), borderDash: [6, 4], borderWidth: 1.5, pointRadius: 0, fill: false });
        }
        if (grafico) {
            grafico.data.labels = etiquetas;
            grafico.data.datasets = sets;
            grafico.options.scales.y.title.text = unidad;
            grafico.update();
            return grafico;
        }
        return new Chart(canvas, {
            type: "line",
            data: { labels: etiquetas, datasets: sets },
            options: {
                responsive: true, maintainAspectRatio: false, animation: false,
                interaction: { mode: "index", intersect: false },
                plugins: { legend: { position: "bottom", labels: { boxWidth: 12 } } },
                scales: { x: { ticks: { maxTicksLimit: 8, autoSkip: true } }, y: { title: { display: true, text: unidad } } },
            },
        });
    }

    function graficoProduccion(grafico, canvas, datos) {
        const etiquetas = datos.horas.map((h) => horaCorta.format(new Date(h.t)));
        const valores = datos.horas.map((h) => h.volumen_m3);
        if (grafico) {
            grafico.data.labels = etiquetas;
            grafico.data.datasets[0].data = valores;
            grafico.update();
            return grafico;
        }
        return new Chart(canvas, {
            type: "bar",
            data: { labels: etiquetas, datasets: [{ label: "Volumen (m³)", data: valores, backgroundColor: color("--app-bosque"), borderRadius: 4 }] },
            options: {
                responsive: true, maintainAspectRatio: false, animation: false,
                plugins: { legend: { display: false } },
                scales: { y: { beginAtZero: true, title: { display: true, text: "m³" } } },
            },
        });
    }

    // Celda de OEE: porcentaje con color y el desglose en el título.
    function celdaOee(ind) {
        const td = el("td", `text-end oee ${claseOee(ind.oee)}`, pct(ind.oee));
        td.title = `Disponibilidad ${pct(ind.disponibilidad)} · Rendimiento ${pct(ind.rendimiento)} · Calidad ${pct(ind.calidad)}`;
        return td;
    }

    // --- Ciclo de refresco con eventos en vivo -------------------------------
    // Con SSE la página pide datos solo cuando el servidor avisa un cambio, más
    // una pasada lenta de respaldo. Si el servidor no da cupo (503) o el
    // navegador no soporta EventSource, consulta cada intervaloMs y vuelve a
    // intentar los eventos en un rato.
    // opciones: { urlEventos, intervaloMs, dibujar: async () => {}, alCambiarModo: (modo) => {} }
    function cicloEnVivo(opciones) {
        const RESPALDO_MS = 30000;
        const REINTENTO_SSE_MS = 60000;
        let reloj = null;
        let ocupado = false;
        let pendiente = false;
        let modo = "polling";

        async function ciclo() {
            if (document.hidden) return;
            if (ocupado) {
                // Llegó un cambio mientras se dibujaba: se repite al terminar.
                pendiente = true;
                return;
            }
            ocupado = true;
            try {
                await opciones.dibujar(modo);
                estadoConexion("activo", `${modo === "push" ? "En vivo" : "Actualizado"} · ${hora.format(new Date())}`);
            } catch (err) {
                console.error(err);
                estadoConexion("error", "Sin conexión con la base, reintentando");
            } finally {
                ocupado = false;
                if (pendiente) {
                    pendiente = false;
                    ciclo();
                }
            }
        }

        function consultarCada(ms) {
            clearInterval(reloj);
            reloj = setInterval(ciclo, ms);
        }

        function escuchar() {
            if (!window.EventSource || !opciones.urlEventos) return;
            const fuente = new EventSource(opciones.urlEventos);
            fuente.addEventListener("open", () => {
                modo = "push";
                consultarCada(RESPALDO_MS);
            });
            fuente.addEventListener("cambio", () => ciclo());
            fuente.addEventListener("error", () => {
                // Mientras reconecta (readyState CONNECTING) se consulta como antes.
                modo = "polling";
                consultarCada(opciones.intervaloMs);
                if (fuente.readyState === EventSource.CLOSED) {
                    setTimeout(escuchar, REINTENTO_SSE_MS);
                }
            });
        }

        document.addEventListener("visibilitychange", () => { if (!document.hidden) ciclo(); });
        ciclo();
        consultarCada(opciones.intervaloMs);
        escuchar();
        return { refrescar: ciclo, modo: () => modo };
    }

    window.Planta = {
        COLOR_LINEA: color("--app-madera"),
        COLOR_UMBRAL: color("--app-falla"),
        COLOR_BARRA: color("--app-bosque"),
        ESTADOS, SEVERIDAD_CLASE,
        num, hora, horaCorta, fechaHora,
        el, hace, pct, claseOee, etiquetaTurno, pedir, filaAlarma, cicloEnVivo,
        graficoSerie, graficoProduccion, celdaOee,
    };
})();
