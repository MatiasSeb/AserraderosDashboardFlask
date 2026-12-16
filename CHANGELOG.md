# Cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/); versiones con [SemVer](https://semver.org/lang/es/).

## [Sin publicar]

### Agregado
- Dashboard en vivo en `/plataforma`: KPIs, tarjeta por máquina, tendencia por variable con umbral, producción por hora y alarmas abiertas. Se refresca cada 5 s.
- API JSON de solo lectura: `/api/planta/resumen`, `/serie`, `/produccion` y `/alarmas`.
- Esquema del aserradero (`lineas`, `maquinas`, `lecturas`, `produccion`, `alarmas`) en una base aparte (`PLANTA_DATABASE_URL`) y comandos `flask planta init | url | contar | drop`.
- Plan de [flask-db-datafaker](https://pypi.org/project/flask-db-datafaker/) en `datafaker/plan.toml` y scripts `scripts/llenar_planta.sh` / `.ps1`, con `--stream` y `--si-vacia`.
- Docker: `Dockerfile` y `docker-compose.yml` con MySQL 8.4, la app y datafaker mandando lecturas.
- Tests con pytest y CI en GitHub Actions (Python 3.11 a 3.13, MySQL 8.4, llenado con datafaker e imagen Docker).
- Licencia MIT, plantillas de issues y PR, guía para contribuir y política de seguridad.
- Captura del dashboard en el README (`docs/img/plataforma.png`).

### Cambiado
- El plan de datafaker le da a cada máquina su propia señal (`group_by`) y pide flask-db-datafaker 1.2 o más nuevo, que además escribe las fechas en UTC y hace que el stream continúe los datos que ya hay.
- Diseño común para todas las páginas (`base.html` y `app.css`), sin jQuery ni Font Awesome.
- SQLite por defecto: la app arranca sin configurar nada y aplica las migraciones sola.
- `DATABASE_URL` reemplaza las variables `DB_*` (que siguen funcionando). PyMySQL reemplaza a mysqlclient.
- Puerto de conexión de hasta 5 dígitos.

### Arreglado
- Las mini curvas de las máquinas en `/plataforma` crecían sin fin y estiraban la página en cada refresco.
- La última lectura y la mini curva de cada máquina se toman por fecha y no por id, así no se confunden si llegan filas con fechas anteriores (como las que manda el stream de datafaker).
- La app no arrancaba: rutas con `await`, respuestas mal armadas, modelos con métodos inexistentes y conexión a MySQL al importar.
- Consultas armadas con f-strings (riesgo de inyección SQL).
- Errores de formularios que nunca se mostraban; ahora llegan como mensajes.
- No se puede borrar la propia cuenta ni dejar el sistema sin administradores.

### Quitado
- Flask-SocketIO, que no se usaba.
- Pipenv, la carpeta `dashboard/` de Streamlit vacía, `test.py` y los CSS y scripts viejos.
