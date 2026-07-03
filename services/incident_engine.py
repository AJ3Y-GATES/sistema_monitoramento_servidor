"""
services/incident_engine.py
══════════════════════════════════════════════════════════════════
Motor de criação automática de incidentes — IPPLS Monitor

Gatilhos (falhas reais, não apenas uso elevado):

  1. Serviço Windows parado       → estado "stopped" no payload
  2. Disco completamente cheio    → partição com uso >= DISCO_CHEIO %
  3. Agente silencioso            → sem dados por SILENCIO_MIN minutos
  4. CPU sem resposta             → cpu_uso = None no payload
  5. RAM com erros                → ram_uso = None ou dados incoerentes
  6. Temperatura crítica          → sensor acima de TEMP_CRITICA_C graus

NOTA: uso elevado de CPU/RAM/Disco (ex: 85%) NÃO gera incidente — gera alerta.
      Incidentes representam falhas reais de componentes ou indisponibilidade.

Integração:
  - agent_routes.py  → processar_payload(servidor_id, payload) a cada ingest
  - alerts_routes.py → fechar_por_alerta(alerta_id) ao resolver alerta
  - predictor.py     → processar_degradacao(servidor_id) após calcular previsões
  - scheduler        → verificar_agente_silencioso(servidor_id, ultimo_ingest)
══════════════════════════════════════════════════════════════════
"""

import logging
from datetime import datetime, timedelta, timezone

from models.models import db, Incidente, Alerta, Previsao
from services.log_helper import log_info, log_warning
from services.recovery_engine import tentar_recuperacao

log = logging.getLogger("incident_engine")

# ─────────────────────────────────────────────
#  Configuração
# ─────────────────────────────────────────────
SILENCIO_MIN   = 10      # minutos sem dados → agente silencioso
TEMP_CRITICA_C = 85.0    # ºC acima deste valor → incidente
DISCO_CHEIO    = 99.5    # % — disco considerado completamente cheio


# ─────────────────────────────────────────────
#  Helpers internos
# ─────────────────────────────────────────────
def _incidente_aberto(servidor_id: int, tipo_falha: str):
    return (
        Incidente.query
        .filter_by(servidor_id=servidor_id, tipo_falha=tipo_falha, estado="aberto")
        .first()
    )


def _criar(servidor_id, tipo_falha, causa_raiz, impacto, risco, servicos_afetados=""):
    agora = datetime.now(timezone.utc).replace(tzinfo=None)
    inc = Incidente(
        servidor_id       = servidor_id,
        tipo_falha        = tipo_falha,
        causa_raiz        = causa_raiz,
        impacto           = impacto,
        risco             = risco,
        servicos_afetados = servicos_afetados,
        data_inicio       = agora,
        data_detecao      = agora,
        estado            = "aberto",
    )
    db.session.add(inc)
    db.session.commit()
    log.warning(f"[INCIDENTE ABERTO] servidor={servidor_id} | {tipo_falha} | {causa_raiz}")
    log_warning("incident_engine", f"Incidente aberto: {tipo_falha} — {causa_raiz}")
    return inc


def _fechar(inc, motivo=""):
    agora              = datetime.now(timezone.utc).replace(tzinfo=None)
    inc.estado         = "resolvido"
    inc.data_resolucao = agora
    if inc.data_detecao:
        duracao         = int((agora - inc.data_detecao).total_seconds() / 60)
        inc.duracao_min = duracao
        inc.mttr_min    = duracao
    if motivo:
        inc.observacao = motivo
    db.session.commit()
    log.info(f"[INCIDENTE FECHADO] id={inc.id} | {inc.tipo_falha} | duração={inc.duracao_min}min")
    log_info("incident_engine", f"Incidente #{inc.id} fechado: {inc.tipo_falha} | MTTR={inc.duracao_min}min")


# ─────────────────────────────────────────────
#  Gatilho 1 — Serviços Windows parados
# ─────────────────────────────────────────────
def _processar_servicos(servidor_id, servicos):
    for svc in servicos:
        nome       = svc.get("nome", "")
        estado     = svc.get("estado", "")
        display    = svc.get("display_name", nome)
        tipo_falha = f"servico_parado_{nome.lower()}"

        if estado == "stopped":
            if not _incidente_aberto(servidor_id, tipo_falha):
                _criar(
                    servidor_id       = servidor_id,
                    tipo_falha        = tipo_falha,
                    causa_raiz        = f"Serviço Windows '{display}' ({nome}) parou inesperadamente",
                    impacto           = f"Serviço {display} indisponível",
                    risco             = "alto",
                    servicos_afetados = display,
                )
        elif estado == "running":
            inc = _incidente_aberto(servidor_id, tipo_falha)
            if inc:
                _fechar(inc, f"Serviço '{display}' retomou execução")


# ─────────────────────────────────────────────
#  Gatilho 2 — Disco completamente cheio
# ─────────────────────────────────────────────
def _processar_disco(servidor_id, disco):
    for part in disco.get("partitions", []):
        pct        = part.get("percent", 0)
        device     = part.get("device", part.get("mountpoint", "disco"))
        safe_dev   = device.replace(":", "").replace("\\", "").replace("/", "_").lower()
        tipo_falha = f"disco_cheio_{safe_dev}"

        if pct >= DISCO_CHEIO:
            if not _incidente_aberto(servidor_id, tipo_falha):
                _criar(
                    servidor_id = servidor_id,
                    tipo_falha  = tipo_falha,
                    causa_raiz  = f"Partição {device} atingiu {pct:.1f}% — sem espaço livre",
                    impacto     = f"Partição {device} cheia — escrita de dados impossível",
                    risco       = "alto",
                )
        else:
            inc = _incidente_aberto(servidor_id, tipo_falha)
            if inc:
                _fechar(inc, f"Espaço libertado em {device} — {part.get('livre_gb', 0):.1f} GB livres")


# ─────────────────────────────────────────────
#  Gatilho 3 — Agente silencioso
# ─────────────────────────────────────────────
def verificar_agente_silencioso(servidor_id, ultimo_ingest):
    """
    Chamado pelo scheduler a cada minuto com o timestamp do último ingest.
    """
    tipo_falha = "agente_silencioso"
    silencio   = (datetime.now(timezone.utc).replace(tzinfo=None) - ultimo_ingest).total_seconds() / 60

    if silencio >= SILENCIO_MIN:
        if not _incidente_aberto(servidor_id, tipo_falha):
            _criar(
                servidor_id = servidor_id,
                tipo_falha  = tipo_falha,
                causa_raiz  = (
                    f"Agente sem resposta há {int(silencio)} minutos "
                    f"(último contacto: {ultimo_ingest.strftime('%H:%M:%S')})"
                ),
                impacto     = "Monitoramento interrompido — estado do servidor desconhecido",
                risco       = "alto",
            )
    else:
        inc = _incidente_aberto(servidor_id, tipo_falha)
        if inc:
            _fechar(inc, "Agente retomou envio de dados")


# ─────────────────────────────────────────────
#  Gatilho 4 — CPU sem resposta
# ─────────────────────────────────────────────
def _processar_cpu(servidor_id, cpu):
    tipo_falha = "cpu_sem_resposta"
    cpu_uso    = cpu.get("uso_total")

    if cpu_uso is None:
        if not _incidente_aberto(servidor_id, tipo_falha):
            _criar(
                servidor_id = servidor_id,
                tipo_falha  = tipo_falha,
                causa_raiz  = "CPU não respondeu à leitura do agente (uso_total = None)",
                impacto     = "Impossível monitorar processamento — possível falha de hardware",
                risco       = "alto",
            )
    else:
        inc = _incidente_aberto(servidor_id, tipo_falha)
        if inc:
            _fechar(inc, f"CPU voltou a responder ({cpu_uso:.1f}%)")


# ─────────────────────────────────────────────
#  Gatilho 5 — RAM com erros
# ─────────────────────────────────────────────
def _processar_ram(servidor_id, memoria):
    tipo_falha   = "ram_erro"
    ram_uso      = memoria.get("ram_percent")
    ram_livre    = memoria.get("ram_livre_gb", -1)
    ram_total    = memoria.get("ram_total_gb", 0)

    leitura_falhou = ram_uso is None
    incoerencia    = (ram_livre == 0 and ram_total > 0
                      and ram_uso is not None and ram_uso < 99)

    if leitura_falhou or incoerencia:
        if not _incidente_aberto(servidor_id, tipo_falha):
            if leitura_falhou:
                causa   = "Leitura de RAM falhou — psutil retornou None"
                impacto = "Estado da memória RAM desconhecido — possível falha de hardware"
            else:
                causa   = f"Incoerência nos dados de RAM: livre=0 GB mas uso={ram_uso:.1f}%"
                impacto = "Dados de RAM inconsistentes — possível erro de hardware ou driver"
            _criar(servidor_id=servidor_id, tipo_falha=tipo_falha,
                   causa_raiz=causa, impacto=impacto, risco="alto")
    else:
        inc = _incidente_aberto(servidor_id, tipo_falha)
        if inc and ram_uso is not None:
            _fechar(inc, f"RAM a responder normalmente ({ram_uso:.1f}% utilizado)")


# ─────────────────────────────────────────────
#  Gatilho 6 — Temperatura crítica
# ─────────────────────────────────────────────
def _processar_temperatura(servidor_id, cpu):
    for sensor, valor in cpu.get("temperaturas", {}).items():
        safe   = sensor.replace("/", "_").lower()
        tipo_falha = f"temperatura_critica_{safe}"

        if valor >= TEMP_CRITICA_C:
            if not _incidente_aberto(servidor_id, tipo_falha):
                _criar(
                    servidor_id = servidor_id,
                    tipo_falha  = tipo_falha,
                    causa_raiz  = f"Sensor '{sensor}' reportou {valor}°C (limite: {TEMP_CRITICA_C}°C)",
                    impacto     = "Risco de dano físico ao hardware por temperatura excessiva",
                    risco       = "alto",
                )
        else:
            inc = _incidente_aberto(servidor_id, tipo_falha)
            if inc:
                _fechar(inc, f"Temperatura de '{sensor}' voltou ao normal ({valor}°C)")


# ─────────────────────────────────────────────
#  Entrada principal — chamada no ingest
# ─────────────────────────────────────────────
def processar_payload(servidor_id: int, payload: dict):
    """
    Ponto de entrada único. Chamar em agent_routes.py a cada ingest:

        from services.incident_engine import processar_payload
        processar_payload(servidor_id, payload)
    """
    try:
        _processar_servicos(servidor_id, payload.get("servicos", []))
        _processar_disco(servidor_id, payload.get("disco", {}))
        _processar_cpu(servidor_id, payload.get("cpu", {}))
        _processar_ram(servidor_id, payload.get("memoria", {}))
        _processar_temperatura(servidor_id, payload.get("cpu", {}))
    except Exception as e:
        db.session.rollback()
        log.error(f"Erro em processar_payload (servidor {servidor_id}): {e}", exc_info=True)


def processar_payload_com_recuperacao(servidor_id: int, payload: dict, agent_url: str):
    """
    Versao extendida de processar_payload que tambem tenta recuperacao automatica.
    Usar em agent_routes.py em vez de processar_payload quando o agent_url esta disponivel.
    """
    processar_payload(servidor_id, payload)

    # Verifica incidentes abertos recem-criados e tenta recuperacao
    from models.models import Incidente
    incidentes_abertos = (
        Incidente.query
        .filter_by(servidor_id=servidor_id, estado="aberto")
        .all()
    )
    for inc in incidentes_abertos:
        tentar_recuperacao(servidor_id, inc.tipo_falha, agent_url, payload)


# ─────────────────────────────────────────────
#  Chamada externa — alerta resolvido
# ─────────────────────────────────────────────
def fechar_por_alerta(alerta_id: int):
    """
    Chamado por alerts_routes.py. Alertas de threshold não criam incidentes,
    mas fecha incidente de degradação relacionado se existir.
    """
    try:
        alerta = Alerta.query.get(alerta_id)
        if not alerta:
            return
        inc = _incidente_aberto(alerta.servidor_id, f"degradacao_{alerta.tipo}")
        if inc:
            _fechar(inc, f"Alerta #{alerta_id} resolvido manualmente")
    except Exception as e:
        db.session.rollback()
        log.error(f"Erro em fechar_por_alerta: {e}", exc_info=True)


# ─────────────────────────────────────────────
#  Chamada externa — degradação crítica (predictor)
# ─────────────────────────────────────────────
def processar_degradacao(servidor_id: int):
    """
    Chamado pelo predictor.py após calcular previsões:

        from services.incident_engine import processar_degradacao
        processar_degradacao(servidor_id)
    """
    try:
        for p in Previsao.query.filter_by(servidor_id=servidor_id).all():
            if p.componente == "servico":
                continue
            tipo_falha = f"degradacao_{p.componente}"
            if p.nivel_risco == "critico":
                if not _incidente_aberto(servidor_id, tipo_falha):
                    horas = f" em ~{p.horas_ate_critico}h" if p.horas_ate_critico else ""
                    _criar(
                        servidor_id = servidor_id,
                        tipo_falha  = tipo_falha,
                        causa_raiz  = f"{p.mensagem}{horas}",
                        impacto     = f"{p.componente.upper()} em degradação crítica ({p.valor_atual:.1f}%)",
                        risco       = "alto",
                    )
            else:
                inc = _incidente_aberto(servidor_id, tipo_falha)
                if inc:
                    _fechar(inc, f"Degradação de {p.componente.upper()} normalizada")
    except Exception as e:
        db.session.rollback()
        log.error(f"Erro em processar_degradacao: {e}", exc_info=True)
