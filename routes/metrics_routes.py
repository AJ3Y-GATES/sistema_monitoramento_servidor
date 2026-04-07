import logging
from flask import Blueprint, jsonify
from models.models import Metrica, Previsao
from datetime import datetime, timedelta, timezone
from routes.agent_routes import agent_cache as ingest_metrics

log = logging.getLogger(__name__)

metrics_bp = Blueprint("metrics", __name__, url_prefix="/metrics")


# ----------------------------
# Última métrica — todos os servidores
# ----------------------------
@metrics_bp.route("/latest")
def latest():
    """Retorna as últimas métricas de todos os servidores (cache em RAM)."""
    if not ingest_metrics:
        return jsonify({"aviso": "Nenhuma métrica disponível ainda."}), 204
    return jsonify(list(ingest_metrics.values())), 200


# ----------------------------
# Última métrica — servidor específico
# ----------------------------
@metrics_bp.route("/latest/<int:servidor_id>")
def latest_por_servidor(servidor_id):
    """Retorna a última métrica de um servidor específico."""
    dados = ingest_metrics.get(servidor_id)
    if not dados:
        return jsonify({"aviso": "Sem métricas para este servidor."}), 204
    return jsonify(dados), 200


# ----------------------------
# Serviços — todos os servidores
# ----------------------------
@metrics_bp.route("/services")
def services_status():
    """Retorna o estado dos serviços Windows de todos os servidores."""
    if not ingest_metrics:
        return jsonify({"aviso": "Nenhuma métrica disponível ainda."}), 204

    resultado = {
        servidor_id: dados.get("servicos", [])
        for servidor_id, dados in ingest_metrics.items()
    }
    return jsonify(resultado), 200


# ----------------------------
# Serviços — servidor específico
# ----------------------------
@metrics_bp.route("/services/<int:servidor_id>")
def services_por_servidor(servidor_id):
    """Retorna o estado dos serviços Windows de um servidor específico."""
    dados = ingest_metrics.get(servidor_id)
    if not dados:
        return jsonify({"aviso": "Sem dados para este servidor."}), 204
    return jsonify(dados.get("servicos", [])), 200


# ----------------------------
# Histórico
# ----------------------------
@metrics_bp.route("/history", defaults={"minutos": 60})
@metrics_bp.route("/history/<int:minutos>")
def metrics_history(minutos):
    """Retorna histórico das métricas. Máximo: 7 dias (10080 min)."""
    try:
        if minutos <= 0 or minutos > 10080:
            return jsonify({"erro": "Intervalo inválido. Use entre 1 e 10080 minutos."}), 400

        limite = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=minutos)

        metricas = (
            Metrica.query
            .filter(Metrica.data_coleta >= limite)
            .order_by(Metrica.data_coleta.asc())
            .all()
        )

        dados = [
            {
                "cpu":       m.cpu_uso,
                "ram":       m.ram_uso,
                "disco":     m.disco_uso,
                "timestamp": m.data_coleta.isoformat()
            }
            for m in metricas
        ]

        return jsonify(dados), 200

    except Exception as e:
        log.error(f"Erro em /metrics/history: {e}")
        return jsonify({"erro": str(e)}), 500


# ----------------------------
# Previsões — todos os servidores
# ----------------------------
@metrics_bp.route("/forecast")
def forecast():
    """Devolve as previsões de degradação mais recentes de todos os servidores."""
    previsoes = Previsao.query.order_by(Previsao.servidor_id, Previsao.componente).all()

    if not previsoes:
        return jsonify({"aviso": "Nenhuma previsão disponível ainda."}), 204

    resultado = {}
    for p in previsoes:
        sid = str(p.servidor_id)
        resultado.setdefault(sid, []).append({
            "componente":        p.componente,
            "detalhe":           p.detalhe,
            "valor_atual":       p.valor_atual,
            "tendencia_hora":    p.tendencia_hora,
            "horas_ate_critico": p.horas_ate_critico,
            "nivel_risco":       p.nivel_risco,
            "mensagem":          p.mensagem,
            "calculado_em":      p.calculado_em.isoformat(),
        })

    return jsonify(resultado), 200


# ----------------------------
# Previsões — servidor específico
# ----------------------------
@metrics_bp.route("/forecast/<int:servidor_id>")
def forecast_por_servidor(servidor_id):
    """Devolve as previsões de degradação mais recentes de um servidor específico."""
    previsoes = (
        Previsao.query
        .filter_by(servidor_id=servidor_id)
        .order_by(Previsao.componente)
        .all()
    )

    if not previsoes:
        return jsonify({"aviso": "Nenhuma previsão disponível para este servidor."}), 204

    dados = [
        {
            "componente":        p.componente,
            "detalhe":           p.detalhe,
            "valor_atual":       p.valor_atual,
            "tendencia_hora":    p.tendencia_hora,
            "horas_ate_critico": p.horas_ate_critico,
            "nivel_risco":       p.nivel_risco,
            "mensagem":          p.mensagem,
            "calculado_em":      p.calculado_em.isoformat(),
        }
        for p in previsoes
    ]

    return jsonify(dados), 200

