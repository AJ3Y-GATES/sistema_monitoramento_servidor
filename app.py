import os
import logging
import time

import psutil
from flask import Flask, jsonify, render_template
from apscheduler.schedulers.background import BackgroundScheduler

from models.models import db, Servidor, Alerta, Metrica
from datetime import datetime, timezone

from routes.metrics_routes  import metrics_bp
from routes.alerts_routes   import alerts_bp
from routes.tech_routes     import tech_bp
from routes.reports_routes  import bp_relatorio
from routes.agent_routes    import agent_bp
from routes.historico_routes import historico_bp
from routes.config_routes import config_bp


from services.incident_engine import verificar_agente_silencioso
from predictor import calcular_previsoes, INTERVALO_MIN
from hardware_predictor import calcular_saude_hardware, INTERVALO_MIN as HW_INTERVALO_MIN


# ─────────────────────────────────────────────
#  Logging
# ─────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
log = logging.getLogger(__name__)


# ─────────────────────────────────────────────
#  Configuração
# ─────────────────────────────────────────────
app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"]        = "sqlite:///monitoramento.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SECRET_KEY"]                     = "dev-secret-key-2026"


# ─────────────────────────────────────────────
#  Blueprints
# ─────────────────────────────────────────────
app.register_blueprint(metrics_bp)
app.register_blueprint(alerts_bp)
app.register_blueprint(tech_bp)
app.register_blueprint(bp_relatorio)
app.register_blueprint(agent_bp)
app.register_blueprint(historico_bp)
app.register_blueprint(config_bp)


# ─────────────────────────────────────────────
#  Banco de dados
# ─────────────────────────────────────────────
db.init_app(app)

with app.app_context():
    db.create_all()
    log.info("Banco de dados inicializado.")


# ─────────────────────────────────────────────
#  Rotas HTML
# ─────────────────────────────────────────────
@app.route("/")
def dashboard():
    return render_template("dashboard.html")

@app.route("/dashboard/configuracoes")
def configuracoes():
    return render_template("configuracoes.html")


# ─────────────────────────────────────────────
#  Inicializar servidor (apenas 1 vez)
# ─────────────────────────────────────────────
@app.route("/init-server")
def init_server():
    try:
        with app.app_context():
            if not Servidor.query.first():
                servidor = Servidor(
                    nome        = "Servidor Local",
                    fabricante  = "Local",
                    cpu_nucleos = psutil.cpu_count(logical=False),
                    ram         = round(psutil.virtual_memory().total / (1024 ** 3), 2),
                    disco       = round(psutil.disk_usage("/").total  / (1024 ** 3), 2),
                    estado      = "ativo",
                )
                db.session.add(servidor)
                db.session.commit()
                log.info("Servidor local criado.")
                return jsonify({"status": "Servidor criado"}), 201
            return jsonify({"status": "Servidor já existe"}), 200
    except Exception as e:
        log.error(f"Erro ao inicializar servidor: {e}")
        return jsonify({"erro": str(e)}), 500


# ─────────────────────────────────────────────
#  Reset do banco
# ─────────────────────────────────────────────
@app.route("/reset-database")
def reset_database():
    try:
        db.drop_all()
        db.create_all()
        log.warning("Banco de dados resetado.")
        return jsonify({"status": "Banco resetado com sucesso"}), 200
    except Exception as e:
        log.error(f"Erro ao resetar banco: {e}")
        return jsonify({"erro": str(e)}), 500


# ─────────────────────────────────────────────
#  Health check
# ─────────────────────────────────────────────
@app.route("/health")
def health_check():
    try:
        servidor_ok = Servidor.query.first() is not None
        return jsonify({
            "status":    "ok",
            "banco":     "ok" if servidor_ok else "sem servidor",
            "uptime":    round(time.time() - START_TIME, 1),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }), 200
    except Exception as e:
        log.error(f"Erro no health check: {e}")
        return jsonify({"status": "erro", "detalhe": str(e)}), 500


# ─────────────────────────────────────────────
#  Erros globais
# ─────────────────────────────────────────────
@app.errorhandler(404)
def nao_encontrado(e):
    return jsonify({"erro": "Rota não encontrada"}), 404

@app.errorhandler(500)
def erro_interno(e):
    log.error(f"Erro interno: {e}")
    return jsonify({"erro": "Erro interno do servidor"}), 500


# ─────────────────────────────────────────────
#  Jobs agendados
# ─────────────────────────────────────────────
def _job_agente_silencioso():
    """Verifica a cada minuto se algum agente deixou de enviar dados."""
    import routes.agent_routes as _ar
    with app.app_context():
        for sid, dados in list(_ar.agent_cache.items()):
            try:
                ultimo = datetime.fromisoformat(dados["timestamp"].replace("Z", ""))
                verificar_agente_silencioso(sid, ultimo)
            except Exception as e:
                log.error(f"Erro ao verificar silêncio do agente {sid}: {e}")


def _job_predictor():
    """Calcula previsões de degradação a cada INTERVALO_MIN minutos."""
    calcular_previsoes(app)
      

# ─────────────────────────────────────────────
#  Scheduler (APScheduler — background)
# ─────────────────────────────────────────────
def iniciar_scheduler():
    scheduler = BackgroundScheduler(daemon=True)

    scheduler.add_job(
        func            = _job_agente_silencioso,
        trigger         = "interval",
        minutes         = 1,
        id              = "agente_silencioso",
        replace_existing = True,
        misfire_grace_time = 30,
    )

    scheduler.add_job(
        func            = _job_predictor,
        trigger         = "interval",
        minutes         = INTERVALO_MIN,
        id              = "predictor",
        replace_existing = True,
        misfire_grace_time = 60,
    )
    scheduler.add_job(
        func            = lambda: calcular_saude_hardware(app),
        trigger         = "interval",
        minutes         = HW_INTERVALO_MIN,
        id              = "hardware_predictor",
        replace_existing = True,
        misfire_grace_time = 60,
    )

    scheduler.start()
    log.info(f"Scheduler iniciado — agente_silencioso: 1min | predictor: {INTERVALO_MIN}min | hardware: {HW_INTERVALO_MIN}min")

    import atexit
    atexit.register(scheduler.shutdown)


# ─────────────────────────────────────────────
#  Inicialização
# ─────────────────────────────────────────────
START_TIME = time.time()

if __name__ == "__main__":
    
    if os.environ.get("WERKZEUG_RUN_MAIN") == "true":
        iniciar_scheduler()

    app.run(debug=True)
