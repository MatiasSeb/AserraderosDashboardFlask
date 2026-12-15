# Seguridad

Si encuentras un problema de seguridad, no abras un issue público. Repórtalo en privado desde la pestaña **Security** del repo (**Report a vulnerability**) con los pasos para repetirlo.

Solo se mantiene la rama `main`.

## Al instalarla

- Define `SECRET_KEY` con una clave larga y aleatoria; sin ella, las sesiones se pierden en cada reinicio.
- Cambia las claves por defecto de MySQL en `docker-compose.yml` (`MYSQL_PASSWORD`, `MYSQL_ROOT_PASSWORD`) si la vas a exponer fuera de tu equipo.
- Las contraseñas de las conexiones guardadas no se almacenan: se piden cada vez.
