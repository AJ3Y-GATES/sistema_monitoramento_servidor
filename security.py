from functools import wraps
from models.models import Tecnico
from flask import session, request, redirect, url_for, abort

PUBLIC_ENDPOINTS = {
    "auth.login",
    "auth.resetar_senha ",
    "auth.pedir_recuperacao",
    "agent.ingest_metrics",
    "agent.latest_agent ",
    "metrics.forecast ",
    "auth.logout",
    "listar_rotas",
    "static",
}

def init_security(app):

    @app.before_request
    def verificar_login():

        endpoint = request.endpoint or ""

        if endpoint.startswith("static"):
            return

        if endpoint in PUBLIC_ENDPOINTS:
            return

        tecnico_id = session.get("tecnico_id")

        if not tecnico_id:
            return redirect(url_for("auth.login"))

        # Verifica se o utilizador ainda existe
        tecnico = Tecnico.query.get(tecnico_id)

        if tecnico is None:
            session.clear()
            return redirect(url_for("auth.login"))


def admin_required(f):

    @wraps(f)
    def decorated(*args, **kwargs):
        
        tecnico = Tecnico.query.get(session.get("tecnico_id"))

        if tecnico is None:
            session.clear()
            return redirect(url_for("auth.login"))

        if tecnico.nivel != "admin":
            abort(403)

        return f(*args, **kwargs)

    return decorated