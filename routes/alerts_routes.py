from flask import Blueprint, jsonify, render_template
from models.models import Alerta, Incidente, Servidor, db
from datetime import datetime, timezone

alerts_bp = Blueprint("alerts", __name__)


@alerts_bp.route("/dashboard/alerts")
def dashboard_alerts():
    return render_template("alertas.html")


def _formato_alerta(a, servidores_map):
    nome_servidor = servidores_map.get(a.servidor_id, f"Servidor {a.servidor_id}")
    tipo_base = a.tipo.split("::", 1)[0] if a.tipo else None
    servico_nome = a.tipo.split("::", 1)[1] if a.tipo and "::" in a.tipo else None
    return {
        "id":           a.id,
        "servidor_id":  a.servidor_id,
        "servidor":     nome_servidor,
        "tipo":         a.tipo,
        "tipo_base":    tipo_base,
        "servico_nome": servico_nome,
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


@alerts_bp.route("/alerts/resolve/<int:alerta_id>", methods=["POST"])
def resolver_alerta(alerta_id):
    try:
        alerta = db.session.get(Alerta, alerta_id)
        if not alerta:
            return jsonify({"erro": "Alerta não encontrado"}), 404

        if alerta.status == "resolvido":
            return jsonify({
                "mensagem":  "Alerta já estava resolvido",
                "alerta_id": alerta.id,
                "tipo":      alerta.tipo,
                "valor":     alerta.valor,
            }), 200

        agora = datetime.now(timezone.utc).replace(tzinfo=None)
        alerta.status = "resolvido"

        
        inc = (
            Incidente.query
            .filter_by(
                servidor_id=alerta.servidor_id,
                tipo_falha=f"degradacao_{alerta.tipo}",
                estado="aberto",
            )
            .first()
        )
        if inc:
            inc.estado = "resolvido"
            inc.data_resolucao = agora
            if inc.data_detecao:
                duracao = int((agora - inc.data_detecao).total_seconds() / 60)
                inc.duracao_min = duracao
                inc.mttr_min = duracao
            inc.observacao = f"Alerta #{alerta_id} resolvido automaticamente"

        db.session.commit()
        return jsonify({
            "mensagem":  "Alerta resolvido",
            "alerta_id": alerta.id,
            "tipo":      alerta.tipo,
            "valor":     alerta.valor,
        }), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"erro": f"Falha ao resolver alerta: {e}"}), 500
