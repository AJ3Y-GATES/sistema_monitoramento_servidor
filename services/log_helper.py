"""
services/log_helper.py
══════════════════════════════════════════════════════
Utilitário para escrever eventos do sistema na tabela SystemLog.
Usado por incident_engine, agent_routes e predictor.
"""

from datetime import datetime
from models.models import db, SystemLog


def _gravar(nivel: str, origem: str, mensagem: str):
    """Insere um registo na tabela SystemLog. Falha silenciosamente."""
    try:
        db.session.add(SystemLog(
            data_hora = datetime.utcnow(),
            nivel     = nivel,
            origem    = origem,
            mensagem  = mensagem[:500],
        ))
        db.session.commit()
    except Exception:
        db.session.rollback()


def log_info(origem: str, mensagem: str):
    _gravar("INFO", origem, mensagem)


def log_warning(origem: str, mensagem: str):
    _gravar("WARNING", origem, mensagem)


def log_error(origem: str, mensagem: str):
    _gravar("ERROR", origem, mensagem)
