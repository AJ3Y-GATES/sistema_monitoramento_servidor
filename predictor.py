"""
predictor.py — Previsão de Degradação de Componentes
══════════════════════════════════════════════════════════════════
Modelos:
  1. Regressão Linear  (numpy)       — tendência global de longo prazo
  2. Holt-Winters      (statsmodels) — tendência + sazonalidade a curto prazo

Consenso: média das duas previsões.
Se um dos modelos falhar (dados insuficientes), usa o outro sozinho.

Componentes: CPU, RAM, Disco
Serviços: frequência de falhas (stopped) — não usa modelos numéricos

Chamado pelo APScheduler a cada INTERVALO_MIN minutos.
Resultados guardados na tabela Previsao (substituição total por servidor).
══════════════════════════════════════════════════════════════════
"""

import logging
import uuid
import time
import numpy as np
from datetime import datetime, timedelta, timezone

from models.models import db, Metrica, ServicoEstado, Previsao, PrevisaoHistorico, PredictorJobRun
from services.log_helper import log_info, log_warning

log = logging.getLogger("predictor")

# ─────────────────────────────────────────────
#  Configuração
# ─────────────────────────────────────────────
INTERVALO_MIN   = 5
HISTORICO_MIN   = 120     # janela de dados (2 horas)
HISTORICO_SVC_H = 6       # janela para serviços

THRESHOLDS = {
    "cpu":   85.0,
    "ram":   85.0,
    "disco": 90.0,
}

HW_MIN_PONTOS  = 10   # mínimo de pontos para Holt-Winters
FALHAS_AVISO   = 2
FALHAS_CRITICO = 4
MIN_PONTOS_METRICA = 5
MAX_RUNS_HISTORICO = 50


# ─────────────────────────────────────────────
#  Modelo 1 — Regressão Linear
# ─────────────────────────────────────────────
def _regressao_linear(tempos, valores, threshold):
    try:
        coef = np.polyfit(tempos, valores, 1)
        slope, intercept = float(coef[0]), float(coef[1])
        horas_ate_critico = None
        if slope > 0 and valores[-1] < threshold:
            t_critico = (threshold - intercept) / slope
            horas_restantes = t_critico - tempos[-1]
            if 0 < horas_restantes < 8760:
                horas_ate_critico = round(horas_restantes, 1)
        return {"slope": round(slope, 4), "horas_ate_critico": horas_ate_critico}
    except Exception as e:
        log.debug(f"Regressão linear falhou: {e}")
        return None


# ─────────────────────────────────────────────
#  Modelo 2 — Holt-Winters
# ─────────────────────────────────────────────
def _holt_winters(valores, threshold, intervalo_h):
    if len(valores) < HW_MIN_PONTOS:
        return None
    try:
        from statsmodels.tsa.holtwinters import ExponentialSmoothing
        modelo = ExponentialSmoothing(
            valores,
            trend="add",
            seasonal=None,
            initialization_method="estimated",
        ).fit(optimized=True, disp=False)

        passos_max = int(168 / intervalo_h) if intervalo_h > 0 else 200
        previsao   = modelo.forecast(passos_max)

        horas_ate_critico = None
        for i, val in enumerate(previsao):
            if val >= threshold:
                horas_ate_critico = round((i + 1) * intervalo_h, 1)
                break

        slope_hw = float((previsao.iloc[-1] - previsao.iloc[0]) / (len(previsao) * intervalo_h)) if len(previsao) >= 2 and intervalo_h > 0 else 0.0
        return {"slope": round(slope_hw, 4), "horas_ate_critico": horas_ate_critico}
    except Exception as e:
        log.debug(f"Holt-Winters falhou: {e}")
        return None


# ─────────────────────────────────────────────
#  Consenso — média dos dois modelos
# ─────────────────────────────────────────────
def _consenso(rl, hw):
    resultados = [m for m in [rl, hw] if m is not None]
    if not resultados:
        return {"slope": 0.0, "horas_ate_critico": None, "modelos_usados": 0}
    slopes = [r["slope"] for r in resultados]
    horas  = [r["horas_ate_critico"] for r in resultados if r["horas_ate_critico"] is not None]
    return {
        "slope":             round(sum(slopes) / len(slopes), 4),
        "horas_ate_critico": round(sum(horas) / len(horas), 1) if horas else None,
        "modelos_usados":    len(resultados),
    }


def _agora_utc_naive():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _confianca(modelos_usados, n_pontos):
    # confiança simples e explicável: mais modelos + mais pontos => maior confiança
    base_modelo = 0.5 if modelos_usados == 1 else 0.8 if modelos_usados == 2 else 0.2
    bonus_pontos = min(0.2, max(0, n_pontos - MIN_PONTOS_METRICA) * 0.01)
    return round(min(1.0, base_modelo + bonus_pontos), 2)


# ─────────────────────────────────────────────
#  Previsão por componente (CPU / RAM / Disco)
# ─────────────────────────────────────────────
def _prever_metrica(servidor_id, campo):
    limite   = _agora_utc_naive() - timedelta(minutes=HISTORICO_MIN)
    attr_map = {"cpu": "cpu_uso", "ram": "ram_uso", "disco": "disco_uso"}

    registos = (
        Metrica.query
        .filter(Metrica.servidor_id == servidor_id, Metrica.data_coleta >= limite)
        .order_by(Metrica.data_coleta.asc())
        .all()
    )

    valores = [getattr(r, attr_map[campo]) for r in registos if getattr(r, attr_map[campo]) is not None]
    threshold   = THRESHOLDS[campo]
    if len(valores) < MIN_PONTOS_METRICA:
        mensagem = f"Dados insuficientes para prever {campo.upper()} (pontos={len(valores)}/{MIN_PONTOS_METRICA})"
        return {
            "previsao": {
                "componente":        campo,
                "detalhe":           f"{campo} [INSUF]",
                "valor_atual":       round(valores[-1], 2) if valores else None,
                "tendencia_hora":    0.0,
                "horas_ate_critico": None,
                "nivel_risco":       "normal",
                "mensagem":          mensagem,
            },
            "explicabilidade": {
                "threshold":      threshold,
                "modelos_usados": 0,
                "confianca":      0.2,
                "status_previsao": "insuficiente",
            },
        }

    t0          = registos[0].data_coleta
    tempos      = [(r.data_coleta - t0).total_seconds() / 3600.0 for r in registos if getattr(r, attr_map[campo]) is not None]
    intervalo_h = tempos[-1] / max(len(tempos) - 1, 1)
    valor_atual = round(valores[-1], 2)

    rl = _regressao_linear(tempos, valores, threshold)
    hw = _holt_winters(valores, threshold, intervalo_h)
    c  = _consenso(rl, hw)

    slope             = c["slope"]
    horas_ate_critico = c["horas_ate_critico"]
    modelos           = c["modelos_usados"]
    confianca         = _confianca(modelos, len(valores))

    if valor_atual >= threshold:
        nivel_risco = "critico"
        mensagem    = f"{campo.upper()} em estado crítico ({valor_atual}%)"
    elif horas_ate_critico is not None and horas_ate_critico < 24:
        nivel_risco = "critico"
        mensagem    = f"{campo.upper()} atinge {threshold}% em ~{horas_ate_critico}h"
    elif horas_ate_critico is not None and horas_ate_critico < 72:
        nivel_risco = "aviso"
        mensagem    = f"{campo.upper()} pode atingir {threshold}% em ~{horas_ate_critico}h"
    elif slope > 1.0:
        nivel_risco = "aviso"
        mensagem    = f"{campo.upper()} em crescimento (+{slope:.1f}%/h)"
    else:
        nivel_risco = "normal"
        mensagem    = f"{campo.upper()} estável ({valor_atual}%)"

    label   = "RL+HW" if modelos == 2 else ("RL" if rl else "HW")
    detalhe = f"{campo} [{label}]"

    return {
        "previsao": {
            "componente":        campo,
            "detalhe":           detalhe,
            "valor_atual":       valor_atual,
            "tendencia_hora":    slope,
            "horas_ate_critico": horas_ate_critico,
            "nivel_risco":       nivel_risco,
            "mensagem":          mensagem,
        },
        "explicabilidade": {
            "threshold":       threshold,
            "modelos_usados":  modelos,
            "confianca":       confianca,
            "status_previsao": "ok",
        },
    }


# ─────────────────────────────────────────────
#  Serviços — frequência de falhas
# ─────────────────────────────────────────────
def _prever_servicos(servidor_id):
    limite = _agora_utc_naive() - timedelta(hours=HISTORICO_SVC_H)
    registos = (
        ServicoEstado.query
        .filter(ServicoEstado.servidor_id == servidor_id, ServicoEstado.registado_em >= limite)
        .order_by(ServicoEstado.registado_em.asc())
        .all()
    )
    if not registos:
        return []

    from collections import defaultdict
    por_servico = defaultdict(list)
    for r in registos:
        por_servico[r.nome].append(r.estado)

    resultado = []
    for nome, estados in por_servico.items():
        total         = len(estados)
        n_stopped     = estados.count("stopped")
        ultimo_estado = estados[-1]
        taxa_falha    = round((n_stopped / total) * 100, 1) if total else 0.0

        if n_stopped >= FALHAS_CRITICO or ultimo_estado == "stopped":
            nivel_risco = "critico"
            mensagem    = f"Serviço {nome} parado" if ultimo_estado == "stopped" else f"Serviço {nome} parou {n_stopped}x nas últimas {HISTORICO_SVC_H}h"
        elif n_stopped >= FALHAS_AVISO:
            nivel_risco = "aviso"
            mensagem    = f"Serviço {nome} parou {n_stopped}x nas últimas {HISTORICO_SVC_H}h — instável"
        else:
            nivel_risco = "normal"
            mensagem    = f"Serviço {nome} estável"

        resultado.append({
            "previsao": {
                "componente":        "servico",
                "detalhe":           nome,
                "valor_atual":       taxa_falha,
                "tendencia_hora":    None,
                "horas_ate_critico": None,
                "nivel_risco":       nivel_risco,
                "mensagem":          mensagem,
            },
            "explicabilidade": {
                "threshold":       None,
                "modelos_usados":  0,
                "confianca":       1.0 if total >= 3 else 0.6,
                "status_previsao": "ok" if total >= 1 else "insuficiente",
            },
        })

    return resultado


# ─────────────────────────────────────────────
#  Entrada principal — scheduler
# ─────────────────────────────────────────────
def calcular_previsoes(app):
    """
    Uso no app.py:
        scheduler.add_job(lambda: calcular_previsoes(app), "interval", minutes=INTERVALO_MIN)
    """
    with app.app_context():
        run_id = f"pred-{_agora_utc_naive().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8]}"
        t0 = time.perf_counter()
        job = PredictorJobRun(run_id=run_id, status="running", started_em=_agora_utc_naive())
        db.session.add(job)
        db.session.commit()
        try:
            limite = _agora_utc_naive() - timedelta(minutes=INTERVALO_MIN * 2)
            servidor_ids = [
                row[0] for row in
                db.session.query(Metrica.servidor_id)
                .filter(Metrica.data_coleta >= limite)
                .distinct().all()
            ]

            if not servidor_ids:
                job.status = "success"
                job.finished_em = _agora_utc_naive()
                job.duracao_ms = int((time.perf_counter() - t0) * 1000)
                db.session.commit()
                return

            total_previsoes = 0
            for sid in servidor_ids:
                novas = []
                historico = []
                for campo in ("cpu", "ram", "disco"):
                    pacote = _prever_metrica(sid, campo)
                    if pacote:
                        dados = pacote["previsao"]
                        exp = pacote["explicabilidade"]
                        novas.append(Previsao(servidor_id=sid, **dados))
                        historico.append(PrevisaoHistorico(
                            run_id=run_id,
                            servidor_id=sid,
                            componente=dados["componente"],
                            detalhe=dados["detalhe"],
                            valor_atual=dados["valor_atual"],
                            tendencia_hora=dados["tendencia_hora"],
                            horas_ate_critico=dados["horas_ate_critico"],
                            nivel_risco=dados["nivel_risco"],
                            mensagem=dados["mensagem"],
                            threshold=exp["threshold"],
                            modelos_usados=exp["modelos_usados"],
                            confianca=exp["confianca"],
                            status_previsao=exp["status_previsao"],
                            calculado_em=_agora_utc_naive(),
                        ))
                for pacote in _prever_servicos(sid):
                    dados = pacote["previsao"]
                    exp = pacote["explicabilidade"]
                    novas.append(Previsao(servidor_id=sid, **dados))
                    historico.append(PrevisaoHistorico(
                        run_id=run_id,
                        servidor_id=sid,
                        componente=dados["componente"],
                        detalhe=dados["detalhe"],
                        valor_atual=dados["valor_atual"],
                        tendencia_hora=dados["tendencia_hora"],
                        horas_ate_critico=dados["horas_ate_critico"],
                        nivel_risco=dados["nivel_risco"],
                        mensagem=dados["mensagem"],
                        threshold=exp["threshold"],
                        modelos_usados=exp["modelos_usados"],
                        confianca=exp["confianca"],
                        status_previsao=exp["status_previsao"],
                        calculado_em=_agora_utc_naive(),
                    ))

                if novas:
                    Previsao.query.filter_by(servidor_id=sid).delete()
                    db.session.bulk_save_objects(novas)
                    db.session.bulk_save_objects(historico)
                    db.session.commit()
                    total_previsoes += len(novas)
                    log.info(f"Previsões actualizadas — servidor {sid} ({len(novas)} registos)")
                    criticos = [p for p in novas if p.nivel_risco == "critico"]
                    if criticos:
                        log_warning("predictor", f"Previsao critica — servidor {sid}: " + ", ".join(p.componente for p in criticos))
                    else:
                        log_info("predictor", f"Previsoes actualizadas — servidor {sid} ({len(novas)} registos)")

            # Mantém histórico curto por execuções
            run_ids = [r[0] for r in db.session.query(PrevisaoHistorico.run_id).distinct().order_by(PrevisaoHistorico.run_id.desc()).all()]
            antigos = run_ids[MAX_RUNS_HISTORICO:]
            if antigos:
                PrevisaoHistorico.query.filter(PrevisaoHistorico.run_id.in_(antigos)).delete(synchronize_session=False)

            job.status = "success"
            job.finished_em = _agora_utc_naive()
            job.duracao_ms = int((time.perf_counter() - t0) * 1000)
            job.servidores_processados = len(servidor_ids)
            job.previsoes_geradas = total_previsoes
            db.session.commit()

        except Exception as e:
            db.session.rollback()
            job = db.session.get(PredictorJobRun, job.id)
            if job:
                job.status = "failed"
                job.finished_em = _agora_utc_naive()
                job.duracao_ms = int((time.perf_counter() - t0) * 1000)
                job.excecao = str(e)[:500]
                db.session.commit()
            log.error(f"Erro ao calcular previsões: {e}", exc_info=True)
