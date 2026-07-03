"""
services/manutencao_engine.py
══════════════════════════════════════════════════════════════════
Motor de manutencao preventiva — IPPLS Monitor

Cria rotinas de manutencao automaticamente quando o predictor
preve que um recurso vai atingir nivel critico em menos de 24 horas.

Chamado pelo predictor.py apos calcular previsoes.
Resultados guardados na tabela ManutencaoPreventiva.
══════════════════════════════════════════════════════════════════
"""

import logging
from datetime import datetime, timedelta

from models.models import db, Previsao, ManutencaoPreventiva, Servidor
from services.log_helper import log_info, log_warning

log = logging.getLogger("manutencao_engine")

# ─────────────────────────────────────────────
#  Acoes sugeridas por componente
# ─────────────────────────────────────────────
ACOES = {
    "cpu": (
        "Verificar processos com alto consumo de CPU e terminar os desnecessarios. "
        "Avaliar agendamento de tarefas pesadas para horarios de menor carga."
    ),
    "ram": (
        "Verificar processos com alto consumo de memoria. "
        "Considerar reinicio de servicos com memory leak ou aumentar RAM fisica."
    ),
    "disco": (
        "Limpar ficheiros temporarios, logs antigos e lixo do sistema. "
        "Identificar e remover ficheiros de grande dimensao desnecessarios. "
        "Considerar expansao do disco ou arquivo de dados antigos."
    ),
    "hardware_disco": (
        "Verificar estado S.M.A.R.T. do disco. "
        "Realizar backup imediato dos dados criticos. "
        "Planear substituicao preventiva do disco fisico."
    ),
    "hardware_ram": (
        "Executar diagnostico de memoria (memtest). "
        "Verificar erros ECC no log do sistema. "
        "Planear substituicao do modulo DIMM com erros."
    ),
    "hardware_cpu": (
        "Verificar sistema de arrefecimento (pasta termica, ventoinha). "
        "Limpar poeira dos dissipadores. "
        "Verificar temperaturas e throttling no BIOS/UEFI."
    ),
    "hardware_events": (
        "Analisar Event Viewer do Windows para erros de hardware recentes. "
        "Verificar integridade dos drivers do sistema. "
        "Considerar contactar suporte do fabricante."
    ),
    "degradacao_cpu": (
        "CPU em tendencia critica. Verificar carga do sistema e processos em background. "
        "Avaliar necessidade de optimizacao ou upgrade de hardware."
    ),
    "degradacao_ram": (
        "RAM em tendencia critica. Verificar consumo de memoria por aplicacao. "
        "Avaliar necessidade de ampliar memoria."
    ),
    "degradacao_disco": (
        "Disco em tendencia critica. Executar limpeza de emergencia. "
        "Planear expansao de armazenamento com urgencia."
    ),
}

def _acao_para(componente: str) -> str:
    for key, acao in ACOES.items():
        if componente.startswith(key):
            return acao
    return "Verificar o componente e tomar as acoes correctivas necessarias."


# ─────────────────────────────────────────────
#  Verificar se ja existe rotina pendente
# ─────────────────────────────────────────────
def _existe_pendente(servidor_id: int, componente: str) -> bool:
    return ManutencaoPreventiva.query.filter_by(
        servidor_id = servidor_id,
        componente  = componente,
    ).filter(
        ManutencaoPreventiva.estado.in_(["pendente", "em_curso"])
    ).first() is not None


# ─────────────────────────────────────────────
#  Gerar descricao legivel
# ─────────────────────────────────────────────
def _descricao(p: Previsao, nome_servidor: str) -> str:
    horas = f" em ~{p.horas_ate_critico}h" if p.horas_ate_critico else ""
    valor = f" (actual: {p.valor_atual:.1f}%)" if p.valor_atual is not None else ""
    return f"{p.mensagem}{valor} — {nome_servidor}"


# ─────────────────────────────────────────────
#  Entrada principal
# ─────────────────────────────────────────────
def gerar_manutencoes(servidor_id: int):
    """
    Verifica previsoes criticas do servidor e cria rotinas de manutencao
    para as que preveem nivel critico em menos de 24 horas.

    Chamado em predictor.py apos calcular_previsoes():
        from services.manutencao_engine import gerar_manutencoes
        gerar_manutencoes(sid)
    """
    try:
        servidor = db.session.get(Servidor, servidor_id)
        nome_srv = servidor.nome if servidor else f"Servidor {servidor_id}"

        previsoes = (
            Previsao.query
            .filter_by(servidor_id=servidor_id, nivel_risco="critico")
            .all()
        )

        criadas = 0
        for p in previsoes:
            # So cria se previsto para menos de 24h (ou ja critico sem previsao)
            if p.horas_ate_critico is not None and p.horas_ate_critico >= 24:
                continue

            if _existe_pendente(servidor_id, p.componente):
                continue

            prazo = (
                datetime.utcnow() + timedelta(hours=p.horas_ate_critico)
                if p.horas_ate_critico else datetime.utcnow() + timedelta(hours=4)
            )

            m = ManutencaoPreventiva(
                servidor_id       = servidor_id,
                componente        = p.componente,
                descricao         = _descricao(p, nome_srv),
                acao_sugerida     = _acao_para(p.componente),
                prioridade        = "alta" if (p.horas_ate_critico or 24) < 6 else "media",
                estado            = "pendente",
                horas_ate_critico = p.horas_ate_critico,
                valor_previsto    = p.valor_atual,
                prazo             = prazo,
            )
            db.session.add(m)
            criadas += 1

            log_warning(
                "manutencao_engine",
                f"Manutencao criada: {p.componente} | {nome_srv} | "
                f"prazo: {prazo.strftime('%d/%m %H:%M')}"
            )

        if criadas:
            db.session.commit()
            log.info(f"Manutencoes criadas — servidor {servidor_id}: {criadas} rotina(s)")

    except Exception as e:
        db.session.rollback()
        log.error(f"Erro em gerar_manutencoes (servidor {servidor_id}): {e}", exc_info=True)
