"""
hardware_predictor.py — Previsão de Degradação Física do Hardware
══════════════════════════════════════════════════════════════════
Analisa saúde física dos componentes com base em dados históricos
recolhidos pelo agente via WMI e S.M.A.R.T.

Componentes monitorados:
  1. Disco  — sectores defeituosos, failure_predicted, power_on_hours
  2. RAM    — erros ECC corrigidos e não corrigidos
  3. CPU    — throttling térmico persistente
  4. Eventos — erros de hardware no System Log do Windows

Resultados guardados na tabela Previsao com componente = "hardware_*".
Chamado pelo APScheduler junto com o predictor.py de saturação de uso.
══════════════════════════════════════════════════════════════════
"""

import json
import logging
import numpy as np
from datetime import datetime, timedelta, timezone
from collections import defaultdict

from models.models import db, HardwareSnapshot, Previsao

log = logging.getLogger("hardware_predictor")

# ─────────────────────────────────────────────
#  Configuração
# ─────────────────────────────────────────────
INTERVALO_MIN  = 15       # frequência de execução (mais lento que o predictor de uso)
HISTORICO_H    = 48       # janela de análise (48 horas)

# Disco — limiares S.M.A.R.T.
SMART_REALLOCATED_AVISO   = 5     # sectores remapeados → aviso
SMART_REALLOCATED_CRITICO = 50    # sectores remapeados → crítico
SMART_PENDING_AVISO       = 1     # sectores pendentes → aviso
SMART_UNCORRECTABLE_CRITICO = 1   # sectores irrecuperáveis → sempre crítico
SMART_HOURS_AVISO         = 30000 # horas de uso → aviso (~3.4 anos contínuos)
SMART_HOURS_CRITICO       = 50000 # horas de uso → crítico (~5.7 anos contínuos)

# CPU — throttling
CPU_THROTTLE_AVISO   = 15.0   # % abaixo da freq. máxima → aviso
CPU_THROTTLE_CRITICO = 30.0   # % abaixo da freq. máxima → crítico
CPU_THROTTLE_AMOSTRAS = 3     # nº de snapshots consecutivos com throttling para confirmar

# RAM ECC
ECC_CORRIGIDOS_AVISO   = 10   # erros ECC corrigidos acumulados → aviso
ECC_CORRIGIDOS_CRITICO = 100  # erros ECC corrigidos acumulados → crítico

# Event Logs
EVENT_AVISO   = 3    # erros de hardware em 24h → aviso
EVENT_CRITICO = 10   # erros de hardware em 24h → crítico


# ─────────────────────────────────────────────
#  Helper — guardar / fechar Previsao
# ─────────────────────────────────────────────
def _upsert_previsao(servidor_id, componente, detalhe, valor_atual,
                     nivel_risco, mensagem, horas_ate_critico=None, tendencia=None):
    """Substitui previsão existente do mesmo componente+detalhe ou cria nova."""
    existente = Previsao.query.filter_by(
        servidor_id=servidor_id,
        componente=componente,
        detalhe=detalhe,
    ).first()

    dados = dict(
        valor_atual        = valor_atual,
        tendencia_hora     = tendencia,
        horas_ate_critico  = horas_ate_critico,
        nivel_risco        = nivel_risco,
        mensagem           = mensagem,
        calculado_em       = datetime.now(timezone.utc).replace(tzinfo=None),
    )

    if existente:
        for k, v in dados.items():
            setattr(existente, k, v)
    else:
        db.session.add(Previsao(
            servidor_id=servidor_id,
            componente=componente,
            detalhe=detalhe,
            **dados,
        ))


# ─────────────────────────────────────────────
#  Regressão linear simples (tendência de crescimento)
# ─────────────────────────────────────────────
def _tendencia(valores: list) -> tuple[float, float | None]:
    """
    Devolve (slope_por_snapshot, horas_ate_N) onde N é o ponto em que
    o valor atinge o dobro do último — proxy de degradação acelerada.
    """
    if len(valores) < 3:
        return 0.0, None
    try:
        x = list(range(len(valores)))
        coef = np.polyfit(x, valores, 1)
        slope = float(coef[0])
        return slope, None
    except Exception:
        return 0.0, None


# ─────────────────────────────────────────────
#  1. Disco — S.M.A.R.T.
# ─────────────────────────────────────────────
def _analisar_disco(servidor_id: int, snapshots: list):
    """
    Analisa histórico S.M.A.R.T. por dispositivo.
    Detecta:
      - failure_predicted = True
      - crescimento de reallocated/pending/uncorrectable sectors
      - power_on_hours elevado
    """
    # Agrupa snapshots por dispositivo
    por_device = defaultdict(list)
    for snap in snapshots:
        try:
            discos = json.loads(snap.smart_json or "[]")
        except Exception:
            continue
        for d in discos:
            device = d.get("device", "desconhecido")
            por_device[device].append(d)

    for device, historico in por_device.items():
        ultimo = historico[-1]
        modelo = ultimo.get("modelo", device)
        detalhe = f"disco:{device}"

        # ── failure_predicted directo ─────────────────────────
        if ultimo.get("failure_predicted"):
            _upsert_previsao(
                servidor_id    = servidor_id,
                componente     = "hardware_disco",
                detalhe        = detalhe,
                valor_atual    = 100.0,
                nivel_risco    = "critico",
                mensagem       = f"S.M.A.R.T. prevê falha iminente no disco {modelo} ({device})",
                horas_ate_critico = 24.0,
            )
            continue

        # ── Sectores irrecuperáveis ───────────────────────────
        uncorr = ultimo.get("uncorrectable", 0) or 0
        if uncorr >= SMART_UNCORRECTABLE_CRITICO:
            _upsert_previsao(
                servidor_id = servidor_id,
                componente  = "hardware_disco",
                detalhe     = detalhe,
                valor_atual = float(uncorr),
                nivel_risco = "critico",
                mensagem    = f"Disco {modelo}: {uncorr} sector(es) irrecuperável(eis) — falha iminente",
                horas_ate_critico = 48.0,
            )
            continue

        # ── Sectores remapeados (tendência) ──────────────────
        realloc_hist = [s.get("reallocated_sectors") for s in historico if s.get("reallocated_sectors") is not None]
        realloc_atual = ultimo.get("reallocated_sectors", 0) or 0
        slope, _ = _tendencia(realloc_hist) if len(realloc_hist) >= 3 else (0.0, None)

        if realloc_atual >= SMART_REALLOCATED_CRITICO or (realloc_atual >= SMART_REALLOCATED_AVISO and slope > 0):
            nivel   = "critico" if realloc_atual >= SMART_REALLOCATED_CRITICO else "aviso"
            _upsert_previsao(
                servidor_id = servidor_id,
                componente  = "hardware_disco",
                detalhe     = detalhe,
                valor_atual = float(realloc_atual),
                nivel_risco = nivel,
                mensagem    = f"Disco {modelo}: {realloc_atual} sectores remapeados (slope={slope:+.2f}/snapshot)",
                tendencia   = round(slope, 3),
            )
            continue

        # ── Sectores pendentes ────────────────────────────────
        pending = ultimo.get("pending_sectors", 0) or 0
        if pending >= SMART_PENDING_AVISO:
            _upsert_previsao(
                servidor_id = servidor_id,
                componente  = "hardware_disco",
                detalhe     = detalhe,
                valor_atual = float(pending),
                nivel_risco = "aviso",
                mensagem    = f"Disco {modelo}: {pending} sector(es) pendente(s) de remapeamento",
            )
            continue

        # ── Power-on hours ────────────────────────────────────
        horas = ultimo.get("power_on_hours", 0) or 0
        if horas >= SMART_HOURS_CRITICO:
            _upsert_previsao(
                servidor_id = servidor_id,
                componente  = "hardware_disco",
                detalhe     = detalhe,
                valor_atual = float(horas),
                nivel_risco = "critico",
                mensagem    = f"Disco {modelo}: {horas:,}h de uso — vida útil excedida",
            )
        elif horas >= SMART_HOURS_AVISO:
            _upsert_previsao(
                servidor_id = servidor_id,
                componente  = "hardware_disco",
                detalhe     = detalhe,
                valor_atual = float(horas),
                nivel_risco = "aviso",
                mensagem    = f"Disco {modelo}: {horas:,}h de uso — considera substituição preventiva",
            )
        else:
            _upsert_previsao(
                servidor_id = servidor_id,
                componente  = "hardware_disco",
                detalhe     = detalhe,
                valor_atual = float(horas),
                nivel_risco = "normal",
                mensagem    = f"Disco {modelo}: S.M.A.R.T. saudável ({horas:,}h de uso)",
            )


# ─────────────────────────────────────────────
#  2. RAM ECC
# ─────────────────────────────────────────────
def _analisar_ecc(servidor_id: int, snapshots: list):
    ultimo = snapshots[-1]

    if not ultimo.ecc_suportado:
        # Sem ECC — não há nada a analisar
        return

    nao_corr = ultimo.ecc_erros_nao_corrigidos or 0
    corr      = ultimo.ecc_erros_corrigidos     or 0

    # Tendência de erros corrigidos ao longo do histórico
    hist_corr = [s.ecc_erros_corrigidos or 0 for s in snapshots]
    slope, _  = _tendencia(hist_corr)

    if nao_corr > 0:
        _upsert_previsao(
            servidor_id = servidor_id,
            componente  = "hardware_ram",
            detalhe     = "ram:ecc",
            valor_atual = float(nao_corr),
            nivel_risco = "critico",
            mensagem    = f"RAM ECC: {nao_corr} erro(s) não corrigido(s) — módulo DIMM com falha",
            horas_ate_critico = 12.0,
        )
    elif corr >= ECC_CORRIGIDOS_CRITICO:
        _upsert_previsao(
            servidor_id = servidor_id,
            componente  = "hardware_ram",
            detalhe     = "ram:ecc",
            valor_atual = float(corr),
            nivel_risco = "critico",
            mensagem    = f"RAM ECC: {corr} erros corrigidos acumulados — degradação severa",
            tendencia   = round(slope, 3),
        )
    elif corr >= ECC_CORRIGIDOS_AVISO or slope > 0.5:
        _upsert_previsao(
            servidor_id = servidor_id,
            componente  = "hardware_ram",
            detalhe     = "ram:ecc",
            valor_atual = float(corr),
            nivel_risco = "aviso",
            mensagem    = f"RAM ECC: {corr} erros corrigidos — monitorar (slope={slope:+.2f}/snapshot)",
            tendencia   = round(slope, 3),
        )
    else:
        _upsert_previsao(
            servidor_id = servidor_id,
            componente  = "hardware_ram",
            detalhe     = "ram:ecc",
            valor_atual = float(corr),
            nivel_risco = "normal",
            mensagem    = f"RAM ECC: sem erros detectados ({corr} corrigidos acumulados)",
        )


# ─────────────────────────────────────────────
#  3. CPU — Throttling térmico
# ─────────────────────────────────────────────
def _analisar_cpu_throttle(servidor_id: int, snapshots: list):
    throttles = [
        s.cpu_throttling_pct for s in snapshots
        if s.cpu_throttling_pct is not None
    ]
    if not throttles:
        return

    ultimo     = throttles[-1]
    media      = sum(throttles) / len(throttles)
    slope, _   = _tendencia(throttles)

    # Conta snapshots consecutivos recentes com throttling acima do limiar
    consecutivos = 0
    for t in reversed(throttles):
        if t >= CPU_THROTTLE_AVISO:
            consecutivos += 1
        else:
            break

    if media >= CPU_THROTTLE_CRITICO and consecutivos >= CPU_THROTTLE_AMOSTRAS:
        _upsert_previsao(
            servidor_id = servidor_id,
            componente  = "hardware_cpu",
            detalhe     = "cpu:throttle",
            valor_atual = round(ultimo, 1),
            nivel_risco = "critico",
            mensagem    = f"CPU em throttling crítico ({ultimo:.1f}% abaixo da freq. máx.) — verificar sistema de arrefecimento",
            tendencia   = round(slope, 3),
        )
    elif media >= CPU_THROTTLE_AVISO and consecutivos >= CPU_THROTTLE_AMOSTRAS:
        _upsert_previsao(
            servidor_id = servidor_id,
            componente  = "hardware_cpu",
            detalhe     = "cpu:throttle",
            valor_atual = round(ultimo, 1),
            nivel_risco = "aviso",
            mensagem    = f"CPU com throttling persistente ({ultimo:.1f}% abaixo da freq. máx.) — possível problema térmico",
            tendencia   = round(slope, 3),
        )
    else:
        _upsert_previsao(
            servidor_id = servidor_id,
            componente  = "hardware_cpu",
            detalhe     = "cpu:throttle",
            valor_atual = round(ultimo, 1),
            nivel_risco = "normal",
            mensagem    = f"CPU sem throttling significativo ({ultimo:.1f}% abaixo da freq. máx.)",
        )


# ─────────────────────────────────────────────
#  4. Event Logs — erros de hardware
# ─────────────────────────────────────────────
def _analisar_events(servidor_id: int, snapshots: list):
    ultimo       = snapshots[-1]
    count        = ultimo.event_errors_count or 0
    eventos_json = ultimo.event_errors_json or "[]"

    try:
        eventos = json.loads(eventos_json)
    except Exception:
        eventos = []

    # Agrupa por fonte para mensagem mais informativa
    por_fonte = defaultdict(int)
    for ev in eventos:
        por_fonte[ev.get("source", "unknown")] += 1
    resumo = ", ".join(f"{f}×{n}" for f, n in sorted(por_fonte.items(), key=lambda x: -x[1]))

    if count >= EVENT_CRITICO:
        _upsert_previsao(
            servidor_id = servidor_id,
            componente  = "hardware_events",
            detalhe     = "events:system",
            valor_atual = float(count),
            nivel_risco = "critico",
            mensagem    = f"{count} erros de hardware nas últimas 24h — [{resumo}]",
        )
    elif count >= EVENT_AVISO:
        _upsert_previsao(
            servidor_id = servidor_id,
            componente  = "hardware_events",
            detalhe     = "events:system",
            valor_atual = float(count),
            nivel_risco = "aviso",
            mensagem    = f"{count} erros de hardware nas últimas 24h — [{resumo}]",
        )
    else:
        _upsert_previsao(
            servidor_id = servidor_id,
            componente  = "hardware_events",
            detalhe     = "events:system",
            valor_atual = float(count),
            nivel_risco = "normal",
            mensagem    = f"Sem erros de hardware relevantes nas últimas 24h",
        )


# ─────────────────────────────────────────────
#  Entrada principal — chamada pelo scheduler
# ─────────────────────────────────────────────
def calcular_saude_hardware(app):
    """
    Analisa saúde física do hardware para todos os servidores
    com snapshots recentes.

    Uso no app.py:
        from hardware_predictor import calcular_saude_hardware, INTERVALO_MIN as HW_INTERVALO
        scheduler.add_job(
            lambda: calcular_saude_hardware(app),
            "interval", minutes=HW_INTERVALO, id="hardware_predictor"
        )
    """
    with app.app_context():
        try:
            limite = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=HISTORICO_H)

            servidor_ids = [
                row[0] for row in
                db.session.query(HardwareSnapshot.servidor_id)
                .filter(HardwareSnapshot.registado_em >= limite)
                .distinct().all()
            ]

            if not servidor_ids:
                log.debug("Nenhum servidor com snapshots de hardware recentes.")
                return

            for sid in servidor_ids:
                snapshots = (
                    HardwareSnapshot.query
                    .filter(
                        HardwareSnapshot.servidor_id == sid,
                        HardwareSnapshot.registado_em >= limite,
                    )
                    .order_by(HardwareSnapshot.registado_em.asc())
                    .all()
                )

                if not snapshots:
                    continue

                _analisar_disco(sid, snapshots)
                _analisar_ecc(sid, snapshots)
                _analisar_cpu_throttle(sid, snapshots)
                _analisar_events(sid, snapshots)

                db.session.commit()
                log.info(f"Saúde física calculada — servidor {sid}")

        except Exception as e:
            db.session.rollback()
            log.error(f"Erro em calcular_saude_hardware: {e}", exc_info=True)
