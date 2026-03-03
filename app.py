import os
import threading
import time, psutil
from flask import Flask, jsonify, render_template
from models.models import db, Metrica, Servidor, Alerta
from services.collector import collect_metrics
from datetime import datetime, timedelta


app = Flask(__name__)

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///monitoramento.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

# ----------------------------
# Criar banco ao iniciar
# ----------------------------
with app.app_context():
    db.create_all()

# ----------------------------
# Dashboard
# ----------------------------
@app.route("/")
def dashboard():
    return render_template("dashboard.html")

# ----------------------------
# Inicializar servidor (apenas 1 vez)
# ----------------------------

@app.route("/init-server")
def init_server():
    with app.app_context():
        if not Servidor.query.first():
            servidor = Servidor(
                nome="Servidor Local",
                fabricante="Local",
                cpu_nucleos=psutil.cpu_count(logical=False),
                ram=round(psutil.virtual_memory().total / (1024**3), 2),  # GB
                disco=round(psutil.disk_usage('/').total / (1024**3), 2),  # GB
                estado="ativo"
            )
            db.session.add(servidor)
            db.session.commit()
            return jsonify({"status": "Servidor criado"})
        
        return jsonify({"status": "Servidor já existe"})

'''@app.route("/reset-database")
def reset_database():
    with app.app_context():
        db.drop_all()
        db.create_all()
    return {"status": "Banco resetado com sucesso"}
'''


# ----------------------------
# Retornar última métrica
# ----------------------------
@app.route("/metrics/latest")
def metrics_latest():
    ultima = Metrica.query.order_by(Metrica.data_hora.desc()).first()

    if not ultima:
        return jsonify([])

    return jsonify([{
        "cpu": ultima.cpu_uso,
        "ram": ultima.ram_uso,
        "disco": ultima.disco_uso
    }])


@app.route("/metrics/history", defaults={"minutos": 60})
@app.route("/metrics/history/<int:minutos>")
def metrics_history(minutos):
    """
    Retorna histórico das métricas.
    - minutos: quantidade de minutos no passado para filtrar (padrão 60)
    """
    # Limite de tempo em UTC
    limite = datetime.utcnow() - timedelta(minutes=minutos)

    # Consulta filtrando pelo intervalo de tempo
    metricas = (
        Metrica.query
        .filter(Metrica.data_coleta >= limite)
        .order_by(Metrica.data_coleta.asc())
        .all()
    )

    # Estrutura de saída
    dados = [
        {
            "cpu": m.cpu_uso,
            "ram": m.ram_uso,
            "disco": m.disco_uso,
            "timestamp": m.data_coleta.isoformat()
        }
        for m in metricas
    ]

    return jsonify(dados)


@app.route("/alerts")
def get_alerts():
    alertas = Alerta.query.all()

    resultado = []
    for a in alertas:
        resultado.append({
            "id": a.id,
            "servidor_id": a.servidor_id,
            "tipo": a.tipo,
            "valor": a.valor,
            "limite": a.limite,
            "status": a.status
        })

    return jsonify(resultado)


@app.route("/alerts/active")
def get_alerts_active():
    alertas = Alerta.query.filter_by(status="ativo").all()

    resultado = []
    for a in alertas:
        resultado.append({
            "id": a.id,
            "servidor_id": a.servidor_id,
            "tipo": a.tipo,
            "valor": a.valor,
            "limite": a.limite,
            "status": a.status
        })

    return jsonify(resultado)


@app.route("/alerts/server/<int:servidor_id>")  
def get_alerts_by_server(servidor_id):
    alertas = Alerta.query.filter_by(servidor_id=servidor_id).all()

    resultado = []
    for a in alertas:
        resultado.append({
            "id": a.id,
            "tipo": a.tipo,
            "valor": a.valor,
            "limite": a.limite,
            "status": a.status
        })

    return jsonify(resultado)

# ----------------------------
# Thread de coleta automática
# ----------------------------
def background_collector():
    intervalo = 30

    while True:
        inicio = time.time()

        with app.app_context():
            collect_metrics()

        fim = time.time()
        tempo_execucao = fim - inicio
        tempo_restante = max(0, intervalo - tempo_execucao)

        time.sleep(tempo_restante)

# ----------------------------
# Inicialização
# ----------------------------
if __name__ == "__main__":
    if os.environ.get("WERKZEUG_RUN_MAIN") == "true":
        thread = threading.Thread(target=background_collector)
        thread.daemon = True
        thread.start()

    app.run(debug=True)