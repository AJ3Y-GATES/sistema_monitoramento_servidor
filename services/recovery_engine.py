"""
services/recovery_engine.py
══════════════════════════════════════════════════════════════════
Motor de recuperacao automatica de falhas — IPPLS Monitor

Accoes suportadas (executadas no agente via HTTP):
  1. restart_service  — reinicia servico Windows parado
  2. clean_disk       — limpa ficheiros temporarios e logs antigos
  3. restart_agent    — reinicia o processo do agente (auto-recuperacao)

Fluxo:
  incident_engine cria incidente
      → tentar_recuperacao(servidor_id, tipo_falha, payload)
      → envia POST /api/recovery/execute ao agente
      → regista resultado no SystemLog

Limites de seguranca:
  - Maximo de MAX_TENTATIVAS por incidente antes de desistir
  - COOLDOWN_MIN minutos entre tentativas do mesmo tipo
  - Apenas accoes pre-definidas sao permitidas (whitelist)
══════════════════════════════════════════════════════════════════
"""

import logging
import requests
from datetime import datetime, timedelta, timezone

from services.log_helper import log_info, log_warning, log_error

log = logging.getLogger("recovery_engine")

# ─────────────────────────────────────────────
#  Configuracao
# ─────────────────────────────────────────────
MAX_TENTATIVAS  = 3      # max tentativas por incidente
COOLDOWN_MIN    = 5      # minutos entre tentativas do mesmo tipo
TIMEOUT_S       = 15     # timeout do request ao agente
AGENT_TOKEN     = "ALTERE_PARA_TOKEN_SECRETO"

# Registo de tentativas em RAM: {(servidor_id, tipo_falha): [datetime, ...]}
_tentativas: dict = {}


# ─────────────────────────────────────────────
#  Mapeamento tipo_falha → accao de recuperacao
# ─────────────────────────────────────────────
def _accao_para_falha(tipo_falha: str, payload: dict) -> dict | None:
    """
    Dado um tipo_falha de incidente, devolve o payload de recuperacao
    a enviar ao agente, ou None se nao ha accao automatica.
    """
    # Servico parado → reiniciar
    if tipo_falha.startswith("servico_parado_"):
        nome_servico = tipo_falha.replace("servico_parado_", "")
        return {
            "accao":   "restart_service",
            "servico": nome_servico,
        }

    # Disco cheio → limpar temporarios
    if tipo_falha.startswith("disco_cheio_"):
        return {
            "accao": "clean_disk",
        }

    # Agente silencioso → reiniciar agente
    if tipo_falha == "agente_silencioso":
        return {
            "accao": "restart_agent",
        }

    return None


# ─────────────────────────────────────────────
#  Controlo de cooldown
# ─────────────────────────────────────────────
def _pode_tentar(servidor_id: int, tipo_falha: str) -> bool:
    chave = (servidor_id, tipo_falha)
    agora = datetime.now(timezone.utc).replace(tzinfo=None)

    historico = _tentativas.get(chave, [])

    # Remove tentativas fora da janela de cooldown
    historico = [t for t in historico
                 if (agora - t).total_seconds() < COOLDOWN_MIN * 60]

    if len(historico) >= MAX_TENTATIVAS:
        log.warning(
            f"Recovery: max tentativas ({MAX_TENTATIVAS}) atingido "
            f"para {tipo_falha} no servidor {servidor_id}"
        )
        return False

    historico.append(agora)
    _tentativas[chave] = historico
    return True


# ─────────────────────────────────────────────
#  Enviar comando ao agente
# ─────────────────────────────────────────────
def _enviar_comando(agent_url: str, payload: dict) -> dict:
    """
    Envia POST /api/recovery/execute ao agente.
    Devolve {ok: bool, mensagem: str}.
    """
    url = agent_url.rstrip("/") + "/api/recovery/execute"
    try:
        resp = requests.post(
            url,
            json=payload,
            headers={
                "Content-Type":  "application/json",
                "X-Agent-Token": AGENT_TOKEN,
            },
            timeout=TIMEOUT_S,
        )
        data = resp.json()
        if resp.status_code == 200:
            return {"ok": True, "mensagem": data.get("mensagem", "Executado com sucesso")}
        return {"ok": False, "mensagem": data.get("erro", f"HTTP {resp.status_code}")}

    except requests.exceptions.ConnectionError:
        return {"ok": False, "mensagem": "Agente inacessivel — sem ligacao"}
    except requests.exceptions.Timeout:
        return {"ok": False, "mensagem": f"Timeout ({TIMEOUT_S}s) ao contactar agente"}
    except Exception as e:
        return {"ok": False, "mensagem": str(e)}


# ─────────────────────────────────────────────
#  Entrada publica — chamada pelo incident_engine
# ─────────────────────────────────────────────
def tentar_recuperacao(servidor_id: int, tipo_falha: str, agent_url: str, payload: dict = None):
    """
    Tenta executar uma accao de recuperacao automatica.
    Chamado pelo incident_engine apos criar um incidente.

    Uso em incident_engine.py:
        from services.recovery_engine import tentar_recuperacao
        tentar_recuperacao(servidor_id, tipo_falha, agent_url, payload)
    """
    accao = _accao_para_falha(tipo_falha, payload or {})
    if not accao:
        return  # nao ha accao automatica para este tipo de falha

    if not _pode_tentar(servidor_id, tipo_falha):
        log_warning(
            "recovery_engine",
            f"Recuperacao bloqueada por cooldown: {tipo_falha} | servidor {servidor_id}"
        )
        return

    log.info(f"Recovery: a tentar '{accao['accao']}' para {tipo_falha} | servidor {servidor_id}")
    log_info("recovery_engine", f"A tentar recuperacao: {accao['accao']} | {tipo_falha}")

    resultado = _enviar_comando(agent_url, accao)

    if resultado["ok"]:
        log.info(f"Recovery: sucesso — {resultado['mensagem']}")
        log_info(
            "recovery_engine",
            f"Recuperacao bem sucedida: {accao['accao']} | {resultado['mensagem']}"
        )
    else:
        log.warning(f"Recovery: falhou — {resultado['mensagem']}")
        log_warning(
            "recovery_engine",
            f"Recuperacao falhou: {accao['accao']} | {resultado['mensagem']}"
        )
