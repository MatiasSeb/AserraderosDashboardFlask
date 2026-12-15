from config.extensions import db

DEFAULT_SETTINGS = {
    "active_conn": "None",
    "chosen_table": "None",
    "first_admin_registered": "False",
    "is_streaming": "False",
}


class GlobalSettings(db.Model):
    __tablename__ = "global_settings"

    setting_id = db.Column(db.Integer, primary_key=True, index=True)
    setting_name = db.Column(db.String(50), unique=True, nullable=False)
    setting_value = db.Column(db.String(15), nullable=False)

    @staticmethod
    def initialize_settings():
        """Crea los ajustes que falten, sin tocar los que ya existen."""
        existing = {s.setting_name for s in GlobalSettings.query.all()}
        for name, value in DEFAULT_SETTINGS.items():
            if name not in existing:
                db.session.add(GlobalSettings(setting_name=name, setting_value=value))
        db.session.commit()

    @staticmethod
    def get(name):
        setting = GlobalSettings.query.filter_by(setting_name=name).first()
        return setting.setting_value if setting else DEFAULT_SETTINGS.get(name)

    @staticmethod
    def set(name, value):
        setting = GlobalSettings.query.filter_by(setting_name=name).first()
        if setting is None:
            setting = GlobalSettings(setting_name=name, setting_value=str(value))
            db.session.add(setting)
        else:
            setting.setting_value = str(value)
        db.session.commit()

    @staticmethod
    def is_first_register_made():
        return GlobalSettings.get("first_admin_registered") == "True"

    @staticmethod
    def update_first_admin_registered():
        from models.userModels import ADMIN_ROLE, Role, User

        admin_role = Role.by_name(ADMIN_ROLE)
        has_admin = admin_role is not None and User.query.filter_by(role_id=admin_role.id).first() is not None
        GlobalSettings.set("first_admin_registered", "True" if has_admin else "False")
        return has_admin
