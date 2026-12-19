import os

from flask import Flask
from flask_sqlalchemy import SQLAlchemy


db = SQLAlchemy()


def create_app(config=None):
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.update(
        SQLALCHEMY_DATABASE_URI=os.environ.get("DATABASE_URL", "sqlite:///todo.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SECRET_KEY=os.environ.get("SECRET_KEY", "development-only-change-me"),
    )
    if config:
        app.config.update(config)

    db.init_app(app)

    with app.app_context():
        from . import models
        db.create_all()
        models.migrate_legacy_todo(db)

        from .routes import main_bp, tasks_bp, projects_bp, settings_bp
        app.register_blueprint(main_bp)
        app.register_blueprint(tasks_bp)
        app.register_blueprint(projects_bp)
        app.register_blueprint(settings_bp)

    return app
