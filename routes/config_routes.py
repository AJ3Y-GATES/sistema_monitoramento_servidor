from flask import Blueprint, request, jsonify, render_template
from models.models import db, ConfiguracaoSistema

config_bp = Blueprint("config", __name__)

_ALGORITMOS_VALIDOS = {"isolation_forest", "regressao_linear", "media_movel"}


def _get_ou_criar_config(servidor_id):
    cfg = ConfiguracaoSistema.query.filter_by(servidor_id=servidor_id).first()
    if not cfg:
        cfg = ConfiguracaoSistema(servidor_id=servidor_id)
        db.session.add(cfg)
        db.session.flush()
    return cfg


@config_bp.route("/dashboard/configuracoes")
def pagina_configuracoes():
    return render_template("configuracoes.html")


@config_bp.route("/api/configuracoes", methods=["GET"])
def get_configuracoes():
    servidor_id = request.args.get("servidor_id", 1, type=int)
    cfg = ConfiguracaoSistema.query.filter_by(servidor_id=servidor_id).first()

    defaults = {
        "cpu_threshold":       90.0,
        "ram_threshold":       85.0,
        "disco_threshold":     85.0,
        "algoritmo_principal": "isolation_forest",
    }

    if not cfg:
        return jsonify(defaults)

    return jsonify({
        "cpu_threshold":       cfg.cpu_overload_pct,
        "ram_threshold":       cfg.ram_saturation_pct,
        "disco_threshold":     cfg.disco_threshold,
        "algoritmo_principal": cfg.algoritmo_principal,
    })


@config_bp.route("/api/configuracoes/thresholds", methods=["POST"])
def save_thresholds():
    data        = request.json or {}
    servidor_id = data.get("servidor_id", 1)
    erros       = []

    campos = {
        "cpu_threshold":   ("CPU",         0, 100),
        "ram_threshold":   ("RAM",         0, 100),
        "disco_threshold": ("Disco",       0, 100),
    }

    valores = {}
    for chave, (nome, minv, maxv) in campos.items():
        val = data.get(chave)
        if val is None:
            erros.append(f"{nome}: campo obrigatorio.")
            continue
        try:
            val = float(val)
        except (ValueError, TypeError):
            erros.append(f"{nome}: valor invalido.")
            continue
        if not (minv <= val <= maxv):
            erros.append(f"{nome}: deve estar entre {minv} e {maxv}.")
            continue
        valores[chave] = val

    if erros:
        return jsonify({"erro": " | ".join(erros)}), 400

    try:
        cfg = _get_ou_criar_config(servidor_id)
        cfg.cpu_overload_pct   = valores["cpu_threshold"]
        cfg.ram_saturation_pct = valores["ram_threshold"]
        cfg.disco_threshold    = valores["disco_threshold"]
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"erro": "Erro ao guardar no banco de dados."}), 500

    return jsonify({"msg": "Thresholds gravados com sucesso."})


@config_bp.route("/api/configuracoes/ia", methods=["POST"])
def save_ia():
    data        = request.json or {}
    servidor_id = data.get("servidor_id", 1)

    algoritmo = data.get("algoritmo_principal", "")
    if algoritmo not in _ALGORITMOS_VALIDOS:
        return jsonify({"erro": "Algoritmo invalido."}), 400

    try:
        cfg = _get_ou_criar_config(servidor_id)
        cfg.algoritmo_principal = algoritmo
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"erro": "Erro ao guardar no banco de dados."}), 500

    return jsonify({"msg": "Algoritmo actualizado com sucesso."})