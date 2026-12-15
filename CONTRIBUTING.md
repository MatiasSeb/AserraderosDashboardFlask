# Cómo contribuir

1. Haz un fork y una rama desde `main`.
2. Levanta la app como dice el README y corre los tests:

   ```sh
   cd flask-app
   pip install -r requirements-dev.txt
   python -m pytest
   ```

3. Si cambias páginas, usa `templates/base.html`, las macros de `templates/utils/forms.html` y las variables de `static/css/app.css` en vez de estilos sueltos.
4. Si cambias el esquema de la app (`models/`), agrega una migración con `flask --app index db migrate -m "..."`. Las tablas del aserradero (`planta/models.py`) no llevan migraciones; actualiza `datafaker/plan.toml` si cambian sus columnas.
5. Anota en `CHANGELOG.md`, bajo *Sin publicar*, lo que cambie para quien usa la app.
6. Abre el PR contra `main`. El CI corre los tests en Python 3.11, 3.12 y 3.13, contra MySQL, llena la base con datafaker y construye la imagen Docker.
