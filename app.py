from flask import Flask, render_template, jsonify
from models.models import db, Metrica, Servidor
from services.collector import collect_metrics
from datetime import datetime
from models.models import Servidor

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///monitoramento.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

# ----------------------------
# Rotas básicas
# ----------------------------
@app.route("/")
def index():
    return render_template("dashboard.html")


@app.route("/collect")
def collect():
    collect_metrics()
    return jsonify({"status": "coleta executada com sucesso"})

@app.route("/metrics/latest")
def metrics_latest():
    # Pega última métrica de cada servidor
    metricas = Metrica.query.order_by(Metrica.data_hora.desc()).limit(10).all()
    data = []
    for m in metricas:
        data.append({
            "servidor": m.servidor_id,
            "cpu": m.cpu_uso,
            "ram": m.ram_uso,
            "disco": m.disco_uso,
            "dhcp": 50  # placeholder, depois pega do Health Check DHCP
        })
    return jsonify(data)



@app.route("/init-server")
def init_server():
    servidor = Servidor(
        nome="Servidor Local",
        fabricante="Máquina Local",
        cpu_nucleos=4,
        ram=8,
        disco=500,
        estado="ativo"
    )
    db.session.add(servidor)
    db.session.commit()
    return jsonify({"status": "servidor criado"})

# ----------------------------
# Roda coleta de métricas automática
# ----------------------------
def run_collector():
    with app.app_context():
        collect_metrics()

if __name__ == "__main__":
    app.run(debug=True)