from flask import Flask
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

def create_app():
    app = Flask(__name__)
    app.config.from_object("config.Config")

    db.init_app(app)


    from .routes.metrics_routes import metrics_bp
    from .routes.alerts_routes import alerts_bp

    app.register_blueprint(metrics_bp)
    app.register_blueprint(alerts_bp)

    return app