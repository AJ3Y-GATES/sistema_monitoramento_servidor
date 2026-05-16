"""
routes/historico_routes.py
══════════════════════════════════════════════════════
Endpoints do módulo Histórico & MTTR

  GET  /dashboard/historico           → página HTML
  GET  /api/historico/incidentes      → tabela de incidentes (JSON)
  GET  /api/historico/mttr            → MTTR médio + uptime por servidor (JSON)
  GET  /api/historico/logs            → últimas entradas de SystemLog (JSON)
  GET  /api/historico/exportar/csv    → download CSV dos incidentes
══════════════════════════════════════════════════════
"""

import csv
import io
import logging
from datetime import datetime, timedelta

from flask import Blueprint, jsonify, render_template, request, Response
from models.models import db, Incidente, Servidor, SystemLog, ManutencaoPreventiva

log = logging.getLogger(__name__)

historico_bp = Blueprint("historico", __name__)


# ── Helpers ─────────────────────────────────────────────────────
def _servidores_map():
    return {s.id: s.nome for s in Servidor.query.all()}


def _fmt_incidente(inc, sm):
    return {
        "id":                  inc.id,
        "servidor":            sm.get(inc.servidor_id, f"Servidor {inc.servidor_id}"),
        "servidor_id":         inc.servidor_id,
        "servicos_afetados":   inc.servicos_afetados,
        "data_inicio":         inc.data_inicio.isoformat()    if inc.data_inicio    else None,
        "data_detecao":        inc.data_detecao.isoformat()   if inc.data_detecao   else None,
        "data_resolucao":      inc.data_resolucao.isoformat() if inc.data_resolucao else None,
        "duracao_min":         inc.duracao_min,
        "mttr_min":            inc.mttr_min,
        "tipo_falha":          inc.tipo_falha,
        "causa_raiz":          inc.causa_raiz,
        "impacto":             inc.impacto,
        "risco":               inc.risco,
        "tecnico_responsavel": inc.tecnico_responsavel,
        "acoes_corretivas":    inc.acoes_corretivas,
        "estado":              inc.estado,
    }


# ── Página HTML ──────────────────────────────────────────────────
@historico_bp.route("/dashboard/historico")
def pagina_historico():
    return render_template("historico.html")


# ── API: Incidentes ──────────────────────────────────────────────
@historico_bp.route("/api/historico/incidentes")
def get_incidentes():
    """
    Parâmetros opcionais:
      dias=30          → janela de tempo (padrão: 30 dias)
      servidor_id=1    → filtrar por servidor
      estado=aberto    → filtrar por estado (aberto / resolvido)
    """
    try:
        dias        = request.args.get("dias", 30, type=int)
        servidor_id = request.args.get("servidor_id", type=int)
        estado      = request.args.get("estado")

        limite = datetime.utcnow() - timedelta(days=dias)
        q = Incidente.query.filter(Incidente.data_inicio >= limite)

        if servidor_id:
            q = q.filter_by(servidor_id=servidor_id)
        if estado:
            q = q.filter_by(estado=estado)

        incidentes = q.order_by(Incidente.data_inicio.desc()).all()
        sm = _servidores_map()

        return jsonify([_fmt_incidente(i, sm) for i in incidentes]), 200

    except Exception as e:
        log.error(f"Erro em /api/historico/incidentes: {e}")
        return jsonify({"erro": str(e)}), 500


# ── API: MTTR & Uptime ───────────────────────────────────────────
@historico_bp.route("/api/historico/mttr")
def get_mttr():
    """
    Devolve MTTR médio global e por servidor, e uptime estimado.
    Parâmetro opcional: dias=30
    """
    try:
        dias   = request.args.get("dias", 30, type=int)
        limite = datetime.utcnow() - timedelta(days=dias)

        incidentes = (
            Incidente.query
            .filter(Incidente.data_inicio >= limite)
            .all()
        )
        sm = _servidores_map()

        # MTTR global
        valores_mttr = [i.mttr_min for i in incidentes if i.mttr_min]
        mttr_global  = round(sum(valores_mttr) / len(valores_mttr), 1) if valores_mttr else 0

        # Downtime total em minutos
        downtime_total = sum(i.duracao_min or 0 for i in incidentes)
        periodo_min    = dias * 24 * 60
        uptime_pct     = round(100 - (downtime_total / periodo_min * 100), 3) if periodo_min else 100.0

        # Por servidor
        por_servidor = {}
        for inc in incidentes:
            sid = inc.servidor_id
            if sid not in por_servidor:
                por_servidor[sid] = {
                    "servidor":   sm.get(sid, f"Servidor {sid}"),
                    "incidentes": 0,
                    "downtime_min": 0,
                    "mttrs": [],
                }
            por_servidor[sid]["incidentes"]   += 1
            por_servidor[sid]["downtime_min"] += inc.duracao_min or 0
            if inc.mttr_min:
                por_servidor[sid]["mttrs"].append(inc.mttr_min)

        resumo_servidores = []
        for sid, d in por_servidor.items():
            mttr_svc = round(sum(d["mttrs"]) / len(d["mttrs"]), 1) if d["mttrs"] else 0
            uptime_svc = round(100 - (d["downtime_min"] / periodo_min * 100), 3)
            resumo_servidores.append({
                "servidor_id":  sid,
                "servidor":     d["servidor"],
                "incidentes":   d["incidentes"],
                "downtime_min": d["downtime_min"],
                "mttr_min":     mttr_svc,
                "uptime_pct":   uptime_svc,
            })

        return jsonify({
            "periodo_dias":       dias,
            "total_incidentes":   len(incidentes),
            "mttr_global_min":    mttr_global,
            "uptime_global_pct":  uptime_pct,
            "downtime_total_min": downtime_total,
            "por_servidor":       resumo_servidores,
        }), 200

    except Exception as e:
        log.error(f"Erro em /api/historico/mttr: {e}")
        return jsonify({"erro": str(e)}), 500


# ── API: Logs do sistema ─────────────────────────────────────────
@historico_bp.route("/api/historico/logs")
def get_logs():
    """Retorna as últimas N entradas do SystemLog."""
    try:
        n    = request.args.get("n", 50, type=int)
        logs = (
            SystemLog.query
            .order_by(SystemLog.data_hora.desc())
            .limit(n)
            .all()
        )
        return jsonify([
            {
                "data_hora": l.data_hora.isoformat(),
                "nivel":     l.nivel,
                "origem":    l.origem,
                "mensagem":  l.mensagem,
            }
            for l in reversed(logs)   # ordem cronológica no terminal
        ]), 200

    except Exception as e:
        log.error(f"Erro em /api/historico/logs: {e}")
        return jsonify({"erro": str(e)}), 500


# ── API: Exportar CSV ────────────────────────────────────────────
@historico_bp.route("/api/historico/exportar/csv")
def exportar_csv():
    """Gera e descarrega CSV dos incidentes (abre no Excel)."""
    try:
        dias   = request.args.get("dias", 30, type=int)
        limite = datetime.utcnow() - timedelta(days=dias)

        incidentes = (
            Incidente.query
            .filter(Incidente.data_inicio >= limite)
            .order_by(Incidente.data_inicio.desc())
            .all()
        )
        sm = _servidores_map()

        output = io.StringIO()
        writer = csv.writer(output, delimiter=";")

        # Cabeçalho
        writer.writerow([
            "ID", "Servidor", "Tipo Falha", "Causa Raiz",
            "Data Início", "Data Resolução", "Duração (min)", "MTTR (min)",
            "Impacto", "Risco", "Técnico", "Estado"
        ])

        for i in incidentes:
            writer.writerow([
                i.id,
                sm.get(i.servidor_id, f"Servidor {i.servidor_id}"),
                i.tipo_falha or "",
                i.causa_raiz or "",
                i.data_inicio.strftime("%d/%m/%Y %H:%M")    if i.data_inicio    else "",
                i.data_resolucao.strftime("%d/%m/%Y %H:%M") if i.data_resolucao else "",
                i.duracao_min or 0,
                i.mttr_min    or 0,
                i.impacto     or "",
                i.risco       or "",
                i.tecnico_responsavel or "",
                i.estado or "",
            ])

        filename = f"incidentes_ippls_{datetime.now().strftime('%Y%m%d')}.csv"
        return Response(
            "\ufeff" + output.getvalue(),   # BOM UTF-8 para Excel reconhecer acentos
            mimetype="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )

    except Exception as e:
        log.error(f"Erro ao exportar CSV: {e}")
        return jsonify({"erro": str(e)}), 500


# ── API: Manutencoes preventivas ─────────────────────────────────
@historico_bp.route("/api/historico/manutencoes")
def get_manutencoes():
    """Lista rotinas de manutencao preventiva."""
    try:
        estado  = request.args.get("estado", "")
        dias    = request.args.get("dias", 30, type=int)
        limite  = datetime.utcnow() - timedelta(days=dias)

        q = ManutencaoPreventiva.query.filter(
            ManutencaoPreventiva.criada_em >= limite
        )
        if estado:
            q = q.filter_by(estado=estado)

        manutencoes = q.order_by(
            ManutencaoPreventiva.prioridade.asc(),
            ManutencaoPreventiva.prazo.asc()
        ).all()

        sm = _servidores_map()
        return jsonify([{
            "id":               m.id,
            "servidor":         sm.get(m.servidor_id, f"Servidor {m.servidor_id}"),
            "componente":       m.componente,
            "descricao":        m.descricao,
            "acao_sugerida":    m.acao_sugerida,
            "prioridade":       m.prioridade,
            "estado":           m.estado,
            "horas_ate_critico": m.horas_ate_critico,
            "valor_previsto":   m.valor_previsto,
            "criada_em":        m.criada_em.isoformat(),
            "prazo":            m.prazo.isoformat() if m.prazo else None,
            "concluida_em":     m.concluida_em.isoformat() if m.concluida_em else None,
            "observacao":       m.observacao,
        } for m in manutencoes]), 200

    except Exception as e:
        log.error(f"Erro em /api/historico/manutencoes: {e}")
        return jsonify({"erro": str(e)}), 500


@historico_bp.route("/api/historico/manutencoes/<int:mid>/estado", methods=["POST"])
def atualizar_estado_manutencao(mid):
    """Actualiza o estado de uma rotina (em_curso, concluida, cancelada)."""
    try:
        m = db.session.get(ManutencaoPreventiva, mid)
        if not m:
            return jsonify({"erro": "Rotina nao encontrada"}), 404

        data   = request.get_json() or {}
        estado = data.get("estado", "")

        if estado not in ("pendente", "em_curso", "concluida", "cancelada"):
            return jsonify({"erro": "Estado invalido"}), 400

        m.estado = estado
        if estado == "concluida":
            m.concluida_em = datetime.utcnow()
        if data.get("observacao"):
            m.observacao = data["observacao"][:500]

        db.session.commit()

        from services.log_helper import log_info
        log_info("manutencao", f"Rotina #{mid} marcada como {estado}")

        return jsonify({"msg": f"Estado actualizado para {estado}"}), 200

    except Exception as e:
        db.session.rollback()
        log.error(f"Erro ao actualizar rotina {mid}: {e}")
        return jsonify({"erro": str(e)}), 500

