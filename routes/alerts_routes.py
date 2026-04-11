from flask import Blueprint, jsonify, render_template
from models.models import Alerta, Servidor, db
from datetime import datetime
from services.incident_engine import fechar_por_alerta

alerts_bp = Blueprint("alerts", __name__)


@alerts_bp.route("/dashboard/alerts")
def dashboard_alerts():
    return render_template("alertas.html")


def _formato_alerta(a, servidores_map):
    nome_servidor = servidores_map.get(a.servidor_id, f"Servidor {a.servidor_id}")
    return {
        "id":           a.id,
        "servidor_id":  a.servidor_id,
        "servidor":     nome_servidor,
        "tipo":         a.tipo,
        "valor":        a.valor,
        "limite":       a.limite,
        "status":       a.status,
        "data_alerta":  a.data_alerta.isoformat() if a.data_alerta else None,
    }


def _servidores_map():
    
    return {s.id: s.nome for s in Servidor.query.all()}


@alerts_bp.route("/alerts")
def get_alerts():
    alertas = Alerta.query.order_by(Alerta.data_alerta.desc()).all()
    sm = _servidores_map()
    return jsonify([_formato_alerta(a, sm) for a in alertas])


@alerts_bp.route("/alerts/active")
def get_alerts_active():
    alertas = (
        Alerta.query
        .filter_by(status="ativo")
        .order_by(Alerta.data_alerta.desc())
        .all()
    )
    sm = _servidores_map()
    return jsonify([_formato_alerta(a, sm) for a in alertas])


@alerts_bp.route("/alerts/server/<int:servidor_id>")
def get_alerts_by_server(servidor_id):
    alertas = (
        Alerta.query
        .filter_by(servidor_id=servidor_id)
        .order_by(Alerta.data_alerta.desc())
        .all()
    )
    sm = _servidores_map()
    return jsonify([_formato_alerta(a, sm) for a in alertas])


@alerts_bp.route("/alerts/resolve/<int:alerta_id>", methods=["GET", "POST"])
def resolver_alerta(alerta_id):
    alerta = Alerta.query.get(alerta_id)
    if not alerta:
        return jsonify({"erro": "Alerta não encontrado"}), 404
    alerta.status = "resolvido"
    db.session.commit()
    fechar_por_alerta(alerta_id)
    return jsonify({
        "mensagem":  "Alerta resolvido",
        "alerta_id": alerta.id,
        "tipo":      alerta.tipo,
        "valor":     alerta.valor,
    })
