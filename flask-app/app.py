import os

from dotenv import load_dotenv
from flask import Flask
from flask_bcrypt import Bcrypt
from flask_migrate import Migrate, upgrade
from flask_socketio import SocketIO

from config.extensions import db, login_manager
from config.settings import database_url, secret_key

bcrypt = Bcrypt()
socketio = SocketIO()
migrate = Migrate()

MIGRATIONS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "migrations")


def create_app(test_config=None):
    """Crea la app. `test_config` reemplaza la configuración (tests)."""
    load_dotenv()
    app = Flask(__name__)

    app.config.from_mapping(
        SECRET_KEY=secret_key(),
        SQLALCHEMY_DATABASE_URI=database_url(app.instance_path),
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
        AUTO_MIGRATE=os.getenv("AUTO_MIGRATE", "1") != "0",
    )
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    bcrypt.init_app(app)
    login_manager.init_app(app)
    socketio.init_app(app)
    import models  # noqa: F401  registra los modelos para las migraciones
    migrate.init_app(app, db, directory=MIGRATIONS_DIR)

    login_manager.session_protection = "strong"
    login_manager.login_view = "userRoutes.login"
    login_manager.login_message = "Inicia sesión para continuar."
    login_manager.login_message_category = "warning"

    from routes.databaseRoute import databaseRoutes
    from routes.userRoute import userRoutes

    app.register_blueprint(userRoutes)
    app.register_blueprint(databaseRoutes)

    if app.config["AUTO_MIGRATE"]:
        with app.app_context():
            upgrade(directory=MIGRATIONS_DIR)
            seed_defaults()

    return app


def seed_defaults():
    """Roles y ajustes que la app necesita para funcionar."""
    from models.settingModels import GlobalSettings
    from models.userModels import Role

    Role.seed()
    GlobalSettings.initialize_settings()
