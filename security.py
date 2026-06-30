from functools import wraps
from flask import session, request, redirect, url_for

PUBLIC_ENDPOINTS = {
    "auth.login",
    "auth.pedir_recuperacao",
    "auth.resetar_senha ",
    "agent.ingest_metrics",
    "agent.latest_agent ",
    "metrics.forecast ",
    "auth.logout",
    "listar_rotas",
    "static",
    "relatorio.relatorio_page",
    "relatorio.relatorio_dados"
}

def init_security(app):

    @app.before_request
    def verificar_login():

        endpoint = request.endpoint

        if endpoint is None:
            return

        if endpoint.startswith("static"):
            return

        if endpoint in PUBLIC_ENDPOINTS:
            return

        if "tecnico_id" not in session:
            return redirect(url_for("auth.login"))


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):

        if session.get("tecnico_nivel") != "admin":
            return redirect("/dashboard")

        return f(*args, **kwargs)

    return wrapper