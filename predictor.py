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
import numpy as np
from datetime import datetime, timedelta

from models.models import db, Metrica, ServicoEstado, Previsao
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
        log.info(f"[HW DEBUG] valores={len(valores)} intervalo_h={intervalo_h}")
        from statsmodels.tsa.holtwinters import ExponentialSmoothing
        modelo = ExponentialSmoothing(
            valores,
            trend="add",
            seasonal=None,
            initialization_method="estimated",
        ).fit(optimized=True)

        passos_max = min(int(168 / intervalo_h), 500) if intervalo_h > 0 else 200
        previsao   = modelo.forecast(passos_max)

        horas_ate_critico = None
        for i, val in enumerate(previsao):
            if val >= threshold:
                horas_ate_critico = round((i + 1) * intervalo_h, 1)
                break

        slope_hw = float((previsao[-1] - previsao[0]) / (len(previsao) * intervalo_h)) if len(previsao) >= 2 and intervalo_h > 0 else 0.0
        return {"slope": round(slope_hw, 4), "horas_ate_critico": horas_ate_critico}
    except Exception as e:
        log.info(f"[HW ERRO] {e}")
        return None

#-----------------------
#   Modelo-3
#-----------------------
def _isolation_forest(valores, threshold):
    if len(valores) < 10:
        return None
    try:
        from sklearn.ensemble import IsolationForest
        import numpy as np

        X = np.array(valores).reshape(-1, 1)
        modelo = IsolationForest(contamination=0.1, random_state=42)
        modelo.fit(X)
        scores = modelo.decision_function(X)

        # Tendência dos scores de anomalia (negativos = mais anómalo)
        # Usamos regressão linear sobre os scores para ver se está a piorar
        tempos = np.arange(len(scores), dtype=float)
        coef   = np.polyfit(tempos, scores, 1)
        slope  = float(coef[0])  # negativo = anomalias a aumentar

        # Estima horas_ate_critico com base na tendência actual do valor
        valor_atual = valores[-1]
        horas_ate_critico = None
        if valor_atual < threshold and slope < 0:
            # Quantos passos até o score médio atingir o limiar de anomalia forte (-0.1)
            passos = abs((-0.1 - scores[-1]) / slope) if slope != 0 else None
            if passos and 0 < passos < 8760:
                intervalo_h = 2.0 / max(len(valores) - 1, 1)  # janela de 2h
                horas_ate_critico = round(passos * intervalo_h, 1)

        return {"slope": round(-slope, 4), "horas_ate_critico": horas_ate_critico}
    except Exception as e:
        log.debug(f"Isolation Forest falhou: {e}")
        return None


# ─────────────────────────────────────────────
#  Consenso — média dos dois modelos
# ─────────────────────────────────────────────
def _consenso(rl, hw, if_result=None):
    resultados = [m for m in [rl, hw, if_result] if m is not None]
    if not resultados:
        return {"slope": 0.0, "horas_ate_critico": None, "modelos_usados": 0}
    slopes = [r["slope"] for r in resultados]
    horas  = [r["horas_ate_critico"] for r in resultados if r["horas_ate_critico"] is not None]
    return {
        "slope":             round(sum(slopes) / len(slopes), 4),
        "horas_ate_critico": round(sum(horas) / len(horas), 1) if horas else None,
        "modelos_usados":    len(resultados),
    }


# ─────────────────────────────────────────────
#  Previsão por componente (CPU / RAM / Disco)
# ─────────────────────────────────────────────
def _prever_metrica(servidor_id, campo):
    limite   = datetime.utcnow() - timedelta(minutes=HISTORICO_MIN)
    attr_map = {"cpu": "cpu_uso", "ram": "ram_uso", "disco": "disco_uso"}

    registos = (
        Metrica.query
        .filter(Metrica.servidor_id == servidor_id, Metrica.data_coleta >= limite)
        .order_by(Metrica.data_coleta.asc())
        .all()
    )

    valores = [getattr(r, attr_map[campo]) for r in registos if getattr(r, attr_map[campo]) is not None]
    if len(valores) < 5:
        return None

    t0          = registos[0].data_coleta
    tempos      = [(r.data_coleta - t0).total_seconds() / 3600.0 for r in registos if getattr(r, attr_map[campo]) is not None]
    intervalo_h = tempos[-1] / max(len(tempos) - 1, 1)
    threshold   = THRESHOLDS[campo]
    valor_atual = round(valores[-1], 2)

    rl = _regressao_linear(tempos, valores, threshold)
    hw = _holt_winters(valores, threshold, intervalo_h)

    # Isolation Forest — só corre se configurado
    from models.models import ConfiguracaoSistema
    cfg_sistema = ConfiguracaoSistema.query.filter_by(servidor_id=servidor_id).first()
    algoritmo   = cfg_sistema.algoritmo_principal if cfg_sistema else "isolation_forest"

    if_result = _isolation_forest(valores, threshold) if algoritmo == "isolation_forest" else None
    c = _consenso(rl, hw, if_result)
    log.info(f"[DEBUG] {campo} — valores={len(valores)} rl={rl is not None} hw={hw is not None} if={if_result is not None}")

    slope             = c["slope"]
    horas_ate_critico = c["horas_ate_critico"]
    modelos           = c["modelos_usados"]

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

    # substitui a linha do label
    if if_result:
        label = "RL+HW+IF" if modelos == 3 else "IF"
    elif modelos == 2:
        label = "RL+HW"
    elif rl:
        label = "RL"
    else:
        label = "HW"
    detalhe = f"{campo} [{label}]"

    return {
        "componente":        campo,
        "detalhe":           detalhe,
        "valor_atual":       valor_atual,
        "tendencia_hora":    slope,
        "horas_ate_critico": horas_ate_critico,
        "nivel_risco":       nivel_risco,
        "mensagem":          mensagem,
    }


# ─────────────────────────────────────────────
#  Serviços — frequência de falhas
# ─────────────────────────────────────────────
def _prever_servicos(servidor_id):
    limite = datetime.utcnow() - timedelta(hours=HISTORICO_SVC_H)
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
            "componente":        "servico",
            "detalhe":           nome,
            "valor_atual":       taxa_falha,
            "tendencia_hora":    None,
            "horas_ate_critico": None,
            "nivel_risco":       nivel_risco,
            "mensagem":          mensagem,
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
        try:
            limite = datetime.utcnow() - timedelta(minutes=INTERVALO_MIN * 2)
            servidor_ids = [
                row[0] for row in
                db.session.query(Metrica.servidor_id)
                .filter(Metrica.data_coleta >= limite)
                .distinct().all()
            ]

            if not servidor_ids:
                return

            for sid in servidor_ids:
                novas = []
                for campo in ("cpu", "ram", "disco"):
                    dados = _prever_metrica(sid, campo)
                    if dados:
                        novas.append(Previsao(servidor_id=sid, **dados))
                for dados in _prever_servicos(sid):
                    novas.append(Previsao(servidor_id=sid, **dados))

                if novas:
                    Previsao.query.filter_by(servidor_id=sid).delete()
                    db.session.bulk_save_objects(novas)
                    db.session.commit()
                    log.info(f"Previsões actualizadas — servidor {sid} ({len(novas)} registos)")

                    # Gera rotinas de manutencao preventiva
                    from services.manutencao_engine import gerar_manutencoes
                    gerar_manutencoes(sid)
                    criticos = [p for p in novas if p.nivel_risco == "critico"]
                    if criticos:
                        log_warning("predictor", f"Previsao critica — servidor {sid}: " + ", ".join(p.componente for p in criticos))
                    else:
                        log_info("predictor", f"Previsoes actualizadas — servidor {sid} ({len(novas)} registos)")

        except Exception as e:
            db.session.rollback()
            log.error(f"Erro ao calcular previsões: {e}", exc_info=True)
