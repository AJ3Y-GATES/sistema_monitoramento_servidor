import logging
from flask import Blueprint, jsonify
from models.models import Metrica, Previsao, PrevisaoHistorico, PredictorJobRun
from datetime import datetime, timedelta, timezone
from routes.agent_routes import agent_cache as ingest_metrics

log = logging.getLogger(__name__)

metrics_bp = Blueprint("metrics", __name__, url_prefix="/metrics")


def _explicabilidade_atual():
    # Último registo histórico por (servidor, componente, detalhe)
    rows = (
        PrevisaoHistorico.query
        .order_by(PrevisaoHistorico.id.desc())
        .all()
    )
    mapa = {}
    for h in rows:
        chave = (h.servidor_id, h.componente, h.detalhe)
        if chave in mapa:
            continue
        mapa[chave] = {
            "run_id":         h.run_id,
            "status_previsao": h.status_previsao,
            "threshold":      h.threshold,
            "modelos_usados": h.modelos_usados,
            "confianca":      h.confianca,
        }
    return mapa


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

    exp_map = _explicabilidade_atual()
    resultado = {}
    for p in previsoes:
        sid = str(p.servidor_id)
        exp = exp_map.get((p.servidor_id, p.componente, p.detalhe), {})
        resultado.setdefault(sid, []).append({
            "componente":        p.componente,
            "detalhe":           p.detalhe,
            "valor_atual":       p.valor_atual,
            "tendencia_hora":    p.tendencia_hora,
            "horas_ate_critico": p.horas_ate_critico,
            "nivel_risco":       p.nivel_risco,
            "mensagem":          p.mensagem,
            "calculado_em":      p.calculado_em.isoformat(),
            "status_previsao":   exp.get("status_previsao", "ok"),
            "explicabilidade": {
                "run_id":         exp.get("run_id"),
                "slope":          p.tendencia_hora,
                "threshold":      exp.get("threshold"),
                "modelos_usados": exp.get("modelos_usados"),
                "confianca":      exp.get("confianca"),
            },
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

    exp_map = _explicabilidade_atual()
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
            "status_previsao":   exp_map.get((p.servidor_id, p.componente, p.detalhe), {}).get("status_previsao", "ok"),
            "explicabilidade": {
                "run_id":         exp_map.get((p.servidor_id, p.componente, p.detalhe), {}).get("run_id"),
                "slope":          p.tendencia_hora,
                "threshold":      exp_map.get((p.servidor_id, p.componente, p.detalhe), {}).get("threshold"),
                "modelos_usados": exp_map.get((p.servidor_id, p.componente, p.detalhe), {}).get("modelos_usados"),
                "confianca":      exp_map.get((p.servidor_id, p.componente, p.detalhe), {}).get("confianca"),
            },
        }
        for p in previsoes
    ]

    return jsonify(dados), 200


@metrics_bp.route("/forecast/job-health")
def forecast_job_health():
    """Saúde da última execução do preditor."""
    run = PredictorJobRun.query.order_by(PredictorJobRun.id.desc()).first()
    if not run:
        return jsonify({"aviso": "Sem execuções do preditor ainda."}), 204
    return jsonify({
        "run_id":                 run.run_id,
        "status":                 run.status,
        "started_em":             run.started_em.isoformat() if run.started_em else None,
        "finished_em":            run.finished_em.isoformat() if run.finished_em else None,
        "duracao_ms":             run.duracao_ms,
        "servidores_processados": run.servidores_processados,
        "previsoes_geradas":      run.previsoes_geradas,
        "excecao":                run.excecao,
    }), 200

