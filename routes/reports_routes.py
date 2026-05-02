"""
routes/reports_routes.py
════════════════════════════════════════════════════════════════
Rota do módulo de Relatórios — IPPLS Monitor

Endpoints:
  GET  /relatorio             → Página HTML do módulo
  GET  /api/relatorio/dados   → Dados JSON para preencher a página
  GET  /api/relatorio/pdf     → Gera e descarrega o PDF
  GET  /api/relatorio/pdf?inline=1 → Abre PDF no browser (para impressão)
════════════════════════════════════════════════════════════════
"""

from flask import Blueprint, render_template, jsonify, request, Response, current_app
import time
from datetime import datetime

# Importação do gerador de PDF
try:
    from ..services.report_generator import generate_pdf, ReportDataBuilder
except ImportError:
    from services.report_generator import generate_pdf, ReportDataBuilder

# Importação da sessão DB (adaptar conforme o seu projecto)
try:
    from ..models.models import db
    _HAS_DB = True
except ImportError:
    _HAS_DB = False


bp_relatorio = Blueprint('relatorio', __name__)


# ── Página HTML ──────────────────────────────────────────────────
@bp_relatorio.route('/relatorio')
def relatorio_page():
    """Renderiza a página do módulo de relatórios."""
    return render_template('relatorio.html')


# ── API: Dados JSON ──────────────────────────────────────────────
@bp_relatorio.route('/api/relatorio/dados')
def relatorio_dados():
    """Retorna os dados do relatório em JSON para preencher a página."""
    days = request.args.get('days', 7, type=int)
    try:
        if _HAS_DB:
            session = db.session
            builder = ReportDataBuilder(db_session=session, days=days)
        else:
            builder = ReportDataBuilder(days=days)
        data = builder.build()
        return jsonify({'ok': True, 'data': data})
    except Exception as e:
        current_app.logger.error(f'Erro ao gerar dados do relatório: {e}')
        # Fallback para dados simulados
        builder = ReportDataBuilder()
        data = builder.build()
        return jsonify({'ok': True, 'data': data, 'simulated': True})


# ── API: Download / Visualização PDF ────────────────────────────
@bp_relatorio.route('/api/relatorio/pdf')
def relatorio_pdf():
    """
    Gera o PDF do relatório.

    Query params:
      days=7          → período de análise (padrão: 7 dias)
      inline=1        → abre no browser (para imprimir)
      inline=0        → força download (padrão)
    """
    days   = request.args.get('days', 7, type=int)
    inline = request.args.get('inline', '0') == '1'

    try:
        if _HAS_DB:
            session = db.session
            builder = ReportDataBuilder(db_session=session, days=days)
        else:
            builder = ReportDataBuilder(days=days)

        data      = builder.build()
        pdf_bytes = generate_pdf(data)

        filename  = f"relatorio_ippls_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
        disposition = 'inline' if inline else f'attachment; filename="{filename}"'

        return Response(
            pdf_bytes,
            status=200,
            mimetype='application/pdf',
            headers={
                'Content-Disposition': disposition,
                'Content-Length':      str(len(pdf_bytes)),
                'Cache-Control':       'no-cache',
            }
        )

    except Exception as e:
        current_app.logger.error(f'Erro ao gerar PDF: {e}')
        return jsonify({'ok': False, 'error': str(e)}), 500
