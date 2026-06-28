from flask import session, request, redirect, url_for

PUBLIC_ENDPOINTS = {
    "auth.login",
    "/logout",
    "auth.recuperar",
    "auth.reset_password",
    "agent.ingest_metrics",
    "agent.latest_agent ",
    "metrics.forecast ",
    "rotas"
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