from functools import wraps
from models.models import Tecnico
from flask import session, request, redirect, url_for, render_template, abort

PUBLIC_ENDPOINTS = {
    "agent.ingest_metrics",
    "agent.latest_agent ",
    "metrics.forecast ",
    "listar_rotas",
    "static",
}

def init_security(app):

    @app.before_request
    def verificar_login():

        endpoint = request.endpoint or ""

        if endpoint.startswith("static"):
            return
        
        if endpoint.startswith("auth"):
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
            return render_template("errors_only_admin.html")

        return f(*args, **kwargs)

    return decorated