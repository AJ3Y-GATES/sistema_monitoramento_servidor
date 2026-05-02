f"""
services/report_generator.py
═══════════════════════════════════════════════════════════════
Geração de Relatórios PDF — Instituto Politécnico Privado
Lucrécio dos Santos (IPPLS)

Gera um relatório técnico completo com:
  • Capa institucional
  • Resumo executivo (KPIs)
  • Estatísticas de CPU, Memória, Disco
  • Histórico de alertas
  • Status dos serviços
  • Análise DHCP
  • Recomendações técnicas
  • Rodapé com paginação
═══════════════════════════════════════════════════════════════
"""

import io
import time
import math
import random
from datetime import datetime, timedelta

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm, mm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak, KeepTogether,
)
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Circle
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics import renderPDF
from reportlab.platypus.flowables import Flowable


# ── Paleta de Cores IPPLS ────────────────────────────────────────
C_DARK    = colors.HexColor('#0d1117')
C_NAVY    = colors.HexColor('#0a1628')
C_BLUE    = colors.HexColor('#1a3a6e')
C_ACCENT  = colors.HexColor('#2563eb')
C_LIGHT   = colors.HexColor('#3b82f6')
C_SUCCESS = colors.HexColor('#16a34a')
C_WARNING = colors.HexColor('#d97706')
C_DANGER  = colors.HexColor('#dc2626')
C_PURPLE  = colors.HexColor('#7c3aed')
C_GRAY    = colors.HexColor('#6b7280')
C_LGRAY   = colors.HexColor('#f3f4f6')
C_BORDER  = colors.HexColor('#e5e7eb')
C_WHITE   = colors.white
C_TEXT    = colors.HexColor('#111827')
C_TEXT2   = colors.HexColor('#374151')


# ── Estilos ──────────────────────────────────────────────────────
def _build_styles():
    base = getSampleStyleSheet()
    return {
        'title': ParagraphStyle('title',
            fontName='Helvetica-Bold', fontSize=22,
            textColor=C_WHITE, alignment=TA_CENTER, spaceAfter=4),
        'subtitle': ParagraphStyle('subtitle',
            fontName='Helvetica', fontSize=12,
            textColor=colors.HexColor('#93c5fd'), alignment=TA_CENTER),
        'h1': ParagraphStyle('h1',
            fontName='Helvetica-Bold', fontSize=14,
            textColor=C_ACCENT, spaceBefore=14, spaceAfter=6,
            borderPadding=(0, 0, 4, 0)),
        'h2': ParagraphStyle('h2',
            fontName='Helvetica-Bold', fontSize=11,
            textColor=C_BLUE, spaceBefore=10, spaceAfter=4),
        'body': ParagraphStyle('body',
            fontName='Helvetica', fontSize=9,
            textColor=C_TEXT2, leading=14, spaceAfter=4,
            alignment=TA_JUSTIFY),
        'body_sm': ParagraphStyle('body_sm',
            fontName='Helvetica', fontSize=8,
            textColor=C_GRAY, leading=12),
        'bold': ParagraphStyle('bold',
            fontName='Helvetica-Bold', fontSize=9,
            textColor=C_TEXT),
        'cell': ParagraphStyle('cell',
            fontName='Helvetica', fontSize=8,
            textColor=C_TEXT2, leading=11),
        'cell_bold': ParagraphStyle('cell_bold',
            fontName='Helvetica-Bold', fontSize=8,
            textColor=C_TEXT),
        'caption': ParagraphStyle('caption',
            fontName='Helvetica-Oblique', fontSize=8,
            textColor=C_GRAY, alignment=TA_CENTER, spaceBefore=2),
        'footer': ParagraphStyle('footer',
            fontName='Helvetica', fontSize=7,
            textColor=C_GRAY, alignment=TA_CENTER),
    }


# ── Flowable: Caixa KPI ──────────────────────────────────────────
class KPIBox(Flowable):
    """Caixa colorida com ícone, valor e label."""
    def __init__(self, label, value, unit='', color=C_ACCENT, icon='●', width=130, height=70):
        Flowable.__init__(self)
        self.label = label
        self.value = value
        self.unit  = unit
        self.color = color
        self.icon  = icon
        self.width = width
        self.height = height

    def wrap(self, *args):
        return self.width, self.height

    def draw(self):
        c = self.canv
        w, h = self.width, self.height
        r = 8  # corner radius

        # Fundo com gradiente simulado
        c.setFillColor(self.color)
        c.roundRect(0, 0, w, h, r, fill=1, stroke=0)

        # Faixa de brilho no topo
        c.setFillColor(colors.HexColor('#ffffff'))
        c.setFillAlpha(0.08)
        c.roundRect(0, h * 0.55, w, h * 0.45, r, fill=1, stroke=0)
        c.setFillAlpha(1)

        # Ícone decorativo (canto sup. dir.)
        c.setFillColor(colors.HexColor('#ffffff'))
        c.setFillAlpha(0.15)
        c.setFont('Helvetica-Bold', 28)
        c.drawRightString(w - 8, h * 0.45, self.icon)
        c.setFillAlpha(1)

        # Valor principal
        c.setFillColor(C_WHITE)
        c.setFont('Helvetica-Bold', 20)
        val_str = str(self.value)
        c.drawString(12, h * 0.38, val_str)

        # Unidade
        c.setFont('Helvetica', 10)
        c.setFillColor(colors.HexColor('#bfdbfe'))
        val_w = c.stringWidth(val_str, 'Helvetica-Bold', 20)
        c.drawString(12 + val_w + 3, h * 0.40, self.unit)

        # Label
        c.setFont('Helvetica', 8)
        c.setFillColor(colors.HexColor('#dbeafe'))
        c.drawString(12, 14, self.label.upper())

        # Linha decorativa
        c.setStrokeColor(colors.HexColor('#ffffff'))
        c.setStrokeAlpha(0.2)
        c.setLineWidth(0.5)
        c.line(12, 28, w - 12, 28)
        c.setStrokeAlpha(1)


# ── Flowable: Mini Barra de Progresso ────────────────────────────
class ProgressBar(Flowable):
    def __init__(self, label, value, max_val=100, color=C_ACCENT, width=420, height=22):
        Flowable.__init__(self)
        self.label   = label
        self.value   = value
        self.max_val = max_val
        self.color   = color
        self.width   = width
        self.height  = height

    def wrap(self, *args):
        return self.width, self.height

    def draw(self):
        c = self.canv
        w, h = self.width, self.height
        pct = min(self.value / self.max_val, 1.0)
        bar_w = w * 0.55
        bar_x = w * 0.32
        bar_h = 9

        # Label
        c.setFont('Helvetica', 8)
        c.setFillColor(C_TEXT2)
        c.drawString(0, (h - 8) / 2, self.label)

        # Fundo da barra
        c.setFillColor(C_BORDER)
        c.roundRect(bar_x, (h - bar_h) / 2, bar_w, bar_h, 4, fill=1, stroke=0)

        # Preenchimento
        if pct > 0:
            c.setFillColor(self.color)
            c.roundRect(bar_x, (h - bar_h) / 2, bar_w * pct, bar_h, 4, fill=1, stroke=0)

        # Percentagem
        c.setFont('Helvetica-Bold', 8)
        c.setFillColor(C_TEXT)
        c.drawRightString(w, (h - 8) / 2, f'{self.value:.1f}%')


# ── Flowable: Linha Separadora Decorativa ────────────────────────
class SectionDivider(Flowable):
    def __init__(self, width=450):
        Flowable.__init__(self)
        self.width = width

    def wrap(self, *args):
        return self.width, 14

    def draw(self):
        c = self.canv
        c.setStrokeColor(C_ACCENT)
        c.setLineWidth(2)
        c.line(0, 7, 40, 7)
        c.setStrokeColor(C_BORDER)
        c.setLineWidth(0.5)
        c.line(44, 7, self.width, 7)


# ── Cabeçalho e Rodapé das Páginas ──────────────────────────────
class HeaderFooterCanvas:
    """Adiciona cabeçalho e rodapé em todas as páginas (excepto capa)."""

    def __init__(self, filename, title, period):
        self.filename = filename
        self.title    = title
        self.period   = period

    def afterPage(self, canvas, doc):
        if doc.page == 1:
            return
        canvas.saveState()
        w, h = A4

        # ── Cabeçalho ───────────────────────────────────────
        canvas.setFillColor(C_NAVY)
        canvas.rect(0, h - 32, w, 32, fill=1, stroke=0)

        canvas.setFillColor(C_ACCENT)
        canvas.rect(0, h - 34, w, 2, fill=1, stroke=0)

        canvas.setFont('Helvetica-Bold', 9)
        canvas.setFillColor(C_WHITE)
        canvas.drawString(1.5*cm, h - 22, 'IPPLS — Sistema de Monitoramento e Previsão de Falhas')

        canvas.setFont('Helvetica', 8)
        canvas.setFillColor(colors.HexColor('#93c5fd'))
        canvas.drawRightString(w - 1.5*cm, h - 22, self.period)

        # ── Rodapé ───────────────────────────────────────────
        canvas.setFillColor(C_LGRAY)
        canvas.rect(0, 0, w, 28, fill=1, stroke=0)

        canvas.setStrokeColor(C_BORDER)
        canvas.setLineWidth(0.5)
        canvas.line(1.5*cm, 28, w - 1.5*cm, 28)

        canvas.setFont('Helvetica', 7)
        canvas.setFillColor(C_GRAY)
        canvas.drawString(1.5*cm, 10, 'Instituto Politécnico Privado Lucrécio dos Santos')
        canvas.drawCentredString(w / 2, 10, f'Documento gerado automaticamente — {datetime.now().strftime("%d/%m/%Y %H:%M")}')
        canvas.drawRightString(w - 1.5*cm, 10, f'Página {doc.page}')

        canvas.restoreState()


# ── Página de Capa ───────────────────────────────────────────────
def _build_cover(story, styles, report_data):
    """Constrói a capa institucional do relatório."""
    now = datetime.now()
    S = styles

    # Bloco de topo — fundo azul escuro simulado com tabela
    cover_data = [['']]
    cover_table = Table(cover_data, colWidths=[20*cm], rowHeights=[5.5*cm])
    cover_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), C_NAVY),
        ('LEFTPADDING',  (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING',   (0,0), (-1,-1), 0),
        ('BOTTOMPADDING',(0,0), (-1,-1), 0),
    ]))

    # Bloco principal com logo-text e título
    header_content = [
        [Paragraph(' IPPLS Monitor', ParagraphStyle('lh',
            fontName='Helvetica-Bold', fontSize=13,
            textColor=colors.HexColor('#93c5fd'), alignment=TA_CENTER))],
        [Paragraph('INSTITUTO POLITÉCNICO PRIVADO LUCRÉCIO DOS SANTOS', ParagraphStyle('inst',
            fontName='Helvetica-Bold', fontSize=10,
            textColor=colors.HexColor('#bfdbfe'), alignment=TA_CENTER,
            spaceAfter=6))],
        [Paragraph('Departamento de Tecnologias de Informação', ParagraphStyle('dept',
            fontName='Helvetica', fontSize=9,
            textColor=colors.HexColor('#93c5fd'), alignment=TA_CENTER))],
    ]

    h_table = Table(header_content, colWidths=[16*cm])
    h_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), C_NAVY),
        ('TOPPADDING',   (0,0), (-1,-1), 8),
        ('BOTTOMPADDING',(0,0), (-1,-1), 8),
        ('LEFTPADDING',  (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
    ]))

    story.append(Spacer(1, 1*cm))
    story.append(h_table)
    story.append(Spacer(1, 0.3*cm))

    # Faixa de acento
    accent_bar = Table([['']], colWidths=[16*cm], rowHeights=[0.35*cm])
    accent_bar.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,-1), C_ACCENT)]))
    story.append(accent_bar)
    story.append(Spacer(1, 1*cm))

    # Título do Relatório
    story.append(Paragraph(
        'RELATÓRIO DE MONITORAMENTO',
        ParagraphStyle('rt', fontName='Helvetica-Bold', fontSize=22,
                       textColor=C_ACCENT, alignment=TA_CENTER, spaceAfter=8)
    ))
    story.append(Paragraph(
        'E PREVISÃO DE FALHAS DO SERVIDOR',
        ParagraphStyle('rt2', fontName='Helvetica-Bold', fontSize=16,
                       textColor=C_BLUE, alignment=TA_CENTER, spaceAfter=20)
    ))

    # Linha decorativa
    story.append(SectionDivider(width=460))
    story.append(Spacer(1, 0.8*cm))

    # Período do relatório
    period_data = [
        ['Período de Análise', report_data.get('period_label', '7 dias')],
        ['Data de Geração',    now.strftime('%d de %B de %Y, %H:%M')],
        ['Responsável',        'Departamento de TI — IPPLS'],
        ['Versão do Sistema',  'IPPLS Monitor v2.0'],
    ]

    period_table = Table(period_data, colWidths=[6*cm, 9*cm])
    period_table.setStyle(TableStyle([
        ('FONTNAME',  (0,0), (0,-1), 'Helvetica-Bold'),
        ('FONTNAME',  (1,0), (1,-1), 'Helvetica'),
        ('FONTSIZE',  (0,0), (-1,-1), 9),
        ('TEXTCOLOR', (0,0), (0,-1), C_BLUE),
        ('TEXTCOLOR', (1,0), (1,-1), C_TEXT2),
        ('ROWBACKGROUNDS', (0,0), (-1,-1), [C_LGRAY, C_WHITE]),
        ('TOPPADDING',    (0,0), (-1,-1), 7),
        ('BOTTOMPADDING', (0,0), (-1,-1), 7),
        ('LEFTPADDING',   (0,0), (0,-1), 10),
        ('LEFTPADDING',   (1,0), (1,-1), 10),
        ('BOX',      (0,0), (-1,-1), 0.5, C_BORDER),
        ('INNERGRID',(0,0), (-1,-1), 0.5, C_BORDER),
        ('ROUNDEDCORNERS', [6]),
    ]))

    story.append(period_table)
    story.append(Spacer(1, 0.8*cm))

    # Sumário de disponibilidade na capa
    uptime = report_data.get('uptime', 99.2)
    uptime_color = C_SUCCESS if uptime >= 99 else C_WARNING if uptime >= 95 else C_DANGER

    kpi_data = [[
        KPIBox('Uptime do Sistema', f'{uptime:.1f}', '%', uptime_color, '^', 130, 70),
        KPIBox('Alertas Críticos', str(report_data.get('alerts_critical', 0)), '', C_DANGER, '!', 130, 70),
        KPIBox('Alertas de Aviso', str(report_data.get('alerts_warning', 0)), '', C_WARNING, '^', 130, 70),
    ]]

    kpi_table = Table(kpi_data, colWidths=[140, 140, 140])
    kpi_table.setStyle(TableStyle([
        ('LEFTPADDING',   (0,0), (-1,-1), 5),
        ('RIGHTPADDING',  (0,0), (-1,-1), 5),
        ('TOPPADDING',    (0,0), (-1,-1), 0),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
    ]))

    story.append(kpi_table)
    story.append(Spacer(1, 1*cm))

    # Aviso de confidencialidade
    conf_data = [['DOCUMENTO CONFIDENCIAL — USO INTERNO — IPPLS']]
    conf_table = Table(conf_data, colWidths=[16*cm], rowHeights=[0.8*cm])
    conf_table.setStyle(TableStyle([
        ('BACKGROUND',    (0,0), (-1,-1), colors.HexColor('#fef3c7')),
        ('TEXTCOLOR',     (0,0), (-1,-1), colors.HexColor('#92400e')),
        ('FONTNAME',      (0,0), (-1,-1), 'Helvetica-Bold'),
        ('FONTSIZE',      (0,0), (-1,-1), 8),
        ('ALIGNMENT',     (0,0), (-1,-1), 'CENTER'),
        ('VALIGN',        (0,0), (-1,-1), 'MIDDLE'),
        ('BOX',           (0,0), (-1,-1), 0.5, colors.HexColor('#fcd34d')),
    ]))

    story.append(conf_table)
    story.append(PageBreak())


# ── Seção: Resumo Executivo ──────────────────────────────────────
def _build_executive_summary(story, styles, data):
    S = styles
    story.append(Paragraph('1. RESUMO EXECUTIVO', S['h1']))
    story.append(SectionDivider())
    story.append(Spacer(1, 0.3*cm))

    uptime = data.get('uptime', 99.2)
    status = 'NORMAL' if uptime >= 99 else 'ATENÇÃO' if uptime >= 95 else 'CRÍTICO'
    s_color = C_SUCCESS if uptime >= 99 else C_WARNING if uptime >= 95 else C_DANGER

    # Parágrafo de estado geral
    intro = f"""
    O servidor central do Instituto Politécnico Privado Lucrécio dos Santos (IPPLS) operou 
    durante o período analisado com um índice de disponibilidade de <b>{uptime:.2f}%</b>, 
    classificado como <b><font color="#{_hex(s_color)}">{status}</font></b>. 
    Foram registados <b>{data.get('alerts_critical',0)}</b> alertas críticos e 
    <b>{data.get('alerts_warning',0)}</b> alertas de aviso no período. 
    O sistema de monitoramento preditivo detectou tendências de degradação em 
    <b>{data.get('metrics_at_risk',1)}</b> componentes, com intervenção recomendada.
    """
    story.append(Paragraph(intro, S['body']))
    story.append(Spacer(1, 0.4*cm))

    # KPIs em 4 colunas
    metrics = data.get('metrics', {})
    cpu_avg  = metrics.get('cpu_percent',    {}).get('avg', 0) or 0
    mem_avg  = metrics.get('memory_percent', {}).get('avg', 0) or 0
    disk_avg = metrics.get('disk_percent',   {}).get('avg', 0) or 0
    cpu_max  = metrics.get('cpu_percent',    {}).get('max', 0) or 0
    mem_max  = metrics.get('memory_percent', {}).get('max', 0) or 0
    disk_max = metrics.get('disk_percent',   {}).get('max', 0) or 0

    kpi_data = [[
        KPIBox('CPU — Média', f'{cpu_avg:.1f}', '%',
               C_DANGER if cpu_avg > 85 else C_WARNING if cpu_avg > 70 else C_ACCENT, '⬡', 115, 65),
        KPIBox('Memória — Média', f'{mem_avg:.1f}', '%',
               C_DANGER if mem_avg > 88 else C_WARNING if mem_avg > 75 else C_PURPLE, '▣', 115, 65),
        KPIBox('Disco — Média', f'{disk_avg:.1f}', '%',
               C_DANGER if disk_avg > 88 else C_WARNING if disk_avg > 75 else C_SUCCESS, '◈', 115, 65),
        KPIBox('Alertas Totais', str(data.get('alerts_total',0)), '',
               C_WARNING, '⚑', 115, 65),
    ]]

    kpi_table = Table(kpi_data, colWidths=[120, 120, 120, 120])
    kpi_table.setStyle(TableStyle([
        ('LEFTPADDING',  (0,0), (-1,-1), 3),
        ('RIGHTPADDING', (0,0), (-1,-1), 3),
        ('TOPPADDING',   (0,0), (-1,-1), 0),
        ('BOTTOMPADDING',(0,0), (-1,-1), 0),
    ]))
    story.append(kpi_table)
    story.append(Spacer(1, 0.5*cm))


def _hex(color):
    """Converte HexColor para string de 6 dígitos hex sem prefixo."""
    hv = color.hexval()   # pode retornar '0xRRGGBB' ou '#RRGGBB'
    hv = hv.replace('0x', '').replace('#', '').lstrip('x')
    return hv.zfill(6)


# ── Seção: Métricas de Desempenho ────────────────────────────────
def _build_metrics_section(story, styles, data):
    S = styles
    story.append(Paragraph('2. MÉTRICAS DE DESEMPENHO', S['h1']))
    story.append(SectionDivider())
    story.append(Spacer(1, 0.3*cm))

    metrics = data.get('metrics', {})

    def _metric_block(name, key, warn, crit, unit='%'):
        m = metrics.get(key, {})
        avg = m.get('avg', 0) or 0
        mx  = m.get('max', 0) or 0
        mn  = m.get('min', 0) or 0
        color = C_DANGER if avg > crit else C_WARNING if avg > warn else C_SUCCESS

        block = [
            Paragraph(name, S['h2']),
            ProgressBar(f'Média:   {avg:.1f}{unit}',  avg,  100, color, 440),
            ProgressBar(f'Máximo:  {mx:.1f}{unit}',   mx,   100, C_DANGER  if mx > crit else C_WARNING if mx > warn else C_LIGHT, 440),
            ProgressBar(f'Mínimo:  {mn:.1f}{unit}',   mn,   100, C_SUCCESS, 440),
            Spacer(1, 0.1*cm),
        ]
        return block

    for b in _metric_block('2.1 Processador (CPU)', 'cpu_percent', 70, 85):
        story.append(b)
    for b in _metric_block('2.2 Memória RAM',       'memory_percent', 75, 88):
        story.append(b)
    for b in _metric_block('2.3 Armazenamento (Disco)', 'disk_percent', 75, 88):
        story.append(b)

    story.append(Spacer(1, 0.4*cm))

    # Tabela de resumo comparativo
    story.append(Paragraph('2.4 Tabela Comparativa', S['h2']))

    m_cpu  = metrics.get('cpu_percent',    {})
    m_mem  = metrics.get('memory_percent', {})
    m_disk = metrics.get('disk_percent',   {})

    def _status_text(val, warn, crit):
        if not val: return 'N/D'
        return 'CRÍTICO' if val > crit else 'AVISO' if val > warn else 'NORMAL'

    def _status_color(val, warn, crit):
        if not val: return C_GRAY
        return C_DANGER if val > crit else C_WARNING if val > warn else C_SUCCESS

    tbl_data = [
        [Paragraph('<b>Componente</b>',  S['cell_bold']),
         Paragraph('<b>Mínimo</b>',      S['cell_bold']),
         Paragraph('<b>Médio</b>',       S['cell_bold']),
         Paragraph('<b>Máximo</b>',      S['cell_bold']),
         Paragraph('<b>Amostras</b>',    S['cell_bold']),
         Paragraph('<b>Estado</b>',      S['cell_bold'])],
    ]

    for name, key, warn, crit in [
        ('CPU (%)',     'cpu_percent',    70, 85),
        ('Memória (%)','memory_percent',  75, 88),
        ('Disco (%)',   'disk_percent',    75, 88),
    ]:
        m = metrics.get(key, {})
        avg = m.get('avg') or 0
        sc  = _status_color(avg, warn, crit)
        st  = _status_text(avg, warn, crit)
        tbl_data.append([
            Paragraph(name, S['cell']),
            Paragraph(f"{(m.get('min') or 0):.1f}", S['cell']),
            Paragraph(f"{avg:.1f}", S['cell']),
            Paragraph(f"{(m.get('max') or 0):.1f}", S['cell']),
            Paragraph(str(m.get('samples') or '--'), S['cell']),
            Paragraph(f'<font color="#{_hex(sc)}"><b>{st}</b></font>', S['cell']),
        ])

    tbl = Table(tbl_data, colWidths=[4*cm, 2.2*cm, 2.2*cm, 2.2*cm, 2.2*cm, 3.2*cm])
    tbl.setStyle(TableStyle([
        ('BACKGROUND',    (0,0), (-1,0), C_NAVY),
        ('TEXTCOLOR',     (0,0), (-1,0), C_WHITE),
        ('ROWBACKGROUNDS',(0,1), (-1,-1), [C_LGRAY, C_WHITE]),
        ('GRID',          (0,0), (-1,-1), 0.4, C_BORDER),
        ('TOPPADDING',    (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('LEFTPADDING',   (0,0), (-1,-1), 8),
        ('RIGHTPADDING',  (0,0), (-1,-1), 8),
        ('VALIGN',        (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 0.4*cm))


# ── Seção: Histórico de Alertas ──────────────────────────────────
def _build_alerts_section(story, styles, data):
    S = styles
    story.append(Paragraph('3. HISTÓRICO DE ALERTAS', S['h1']))
    story.append(SectionDivider())
    story.append(Spacer(1, 0.3*cm))

    alerts = data.get('alert_list', [])

    # Contadores por severidade
    critical = sum(1 for a in alerts if a.get('severity') == 'critical')
    warning  = sum(1 for a in alerts if a.get('severity') == 'warning')
    resolved = sum(1 for a in alerts if a.get('resolved'))

    summary = [
        [Paragraph('<b>Alertas Críticos</b>', S['cell_bold']),
         Paragraph('<b>Alertas de Aviso</b>',  S['cell_bold']),
         Paragraph('<b>Resolvidos</b>',         S['cell_bold']),
         Paragraph('<b>Pendentes</b>',          S['cell_bold'])],
        [Paragraph(f'<font color="#dc2626"><b>{critical}</b></font>', S['cell']),
         Paragraph(f'<font color="#d97706"><b>{warning}</b></font>',  S['cell']),
         Paragraph(f'<font color="#16a34a"><b>{resolved}</b></font>', S['cell']),
         Paragraph(f'<b>{len(alerts) - resolved}</b>',                S['cell'])],
    ]

    s_tbl = Table(summary, colWidths=[4*cm, 4*cm, 4*cm, 4*cm])
    s_tbl.setStyle(TableStyle([
        ('BACKGROUND',    (0,0), (-1,0), C_NAVY),
        ('TEXTCOLOR',     (0,0), (-1,0), C_WHITE),
        ('BACKGROUND',    (0,1), (-1,-1), C_LGRAY),
        ('GRID',          (0,0), (-1,-1), 0.4, C_BORDER),
        ('TOPPADDING',    (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
        ('ALIGN',         (0,0), (-1,-1), 'CENTER'),
        ('VALIGN',        (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(s_tbl)
    story.append(Spacer(1, 0.4*cm))

    # Tabela detalhada
    story.append(Paragraph('3.1 Detalhes dos Alertas', S['h2']))

    alert_tbl_data = [
        [Paragraph('<b>Data/Hora</b>',    S['cell_bold']),
         Paragraph('<b>Severidade</b>',   S['cell_bold']),
         Paragraph('<b>Componente</b>',   S['cell_bold']),
         Paragraph('<b>Mensagem</b>',     S['cell_bold']),
         Paragraph('<b>Estado</b>',       S['cell_bold'])],
    ]

    sev_colors = {'critical': C_DANGER, 'warning': C_WARNING, 'info': C_ACCENT}
    sev_labels = {'critical': 'CRÍTICO', 'warning': 'AVISO', 'info': 'INFO'}

    for a in (alerts or [])[:20]:  # máx 20 na tabela
        ts  = a.get('timestamp', 0)
        dt  = datetime.fromtimestamp(ts).strftime('%d/%m/%Y %H:%M') if ts else '--'
        sev = a.get('severity', 'info')
        sc  = sev_colors.get(sev, C_GRAY)
        sl  = sev_labels.get(sev, sev.upper())
        res = ' Resolvido' if a.get('resolved') else '* Activo'

        alert_tbl_data.append([
            Paragraph(dt, S['cell']),
            Paragraph(f'<font color="#{_hex(sc)}"><b>{sl}</b></font>', S['cell']),
            Paragraph(a.get('component', '--'), S['cell']),
            Paragraph(a.get('message', '--')[:60], S['cell']),
            Paragraph(res, S['cell']),
        ])

    if len(alert_tbl_data) == 1:
        alert_tbl_data.append([Paragraph('Sem alertas registados no período', S['cell'])] + [Paragraph('', S['cell'])] * 4)

    a_tbl = Table(alert_tbl_data, colWidths=[3.2*cm, 2.4*cm, 3.2*cm, 6*cm, 2.2*cm])
    a_tbl.setStyle(TableStyle([
        ('BACKGROUND',    (0,0), (-1,0), C_NAVY),
        ('TEXTCOLOR',     (0,0), (-1,0), C_WHITE),
        ('ROWBACKGROUNDS',(0,1), (-1,-1), [C_LGRAY, C_WHITE]),
        ('GRID',          (0,0), (-1,-1), 0.4, C_BORDER),
        ('TOPPADDING',    (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('LEFTPADDING',   (0,0), (-1,-1), 6),
        ('RIGHTPADDING',  (0,0), (-1,-1), 6),
        ('VALIGN',        (0,0), (-1,-1), 'MIDDLE'),
        ('FONTSIZE',      (0,0), (-1,-1), 7.5),
    ]))
    story.append(a_tbl)
    story.append(Spacer(1, 0.4*cm))


# ── Seção: Serviços ──────────────────────────────────────────────
def _build_services_section(story, styles, data):
    S = styles
    story.append(Paragraph('4. ESTADO DOS SERVIÇOS', S['h1']))
    story.append(SectionDivider())
    story.append(Spacer(1, 0.3*cm))

    services = data.get('services', [])
    if not services:
        # Serviços padrão IPPLS
        services = [
            {'name': 'Active Directory',   'status': 'online',  'uptime_percent': 99.9},
            {'name': 'DNS Server',          'status': 'online',  'uptime_percent': 99.7},
            {'name': 'DHCP Server',         'status': 'online',  'uptime_percent': 98.5},
            {'name': 'Hyper-V',             'status': 'online',  'uptime_percent': 99.8},
            {'name': 'Sistema de Gestão',   'status': 'online',  'uptime_percent': 99.1},
            {'name': 'Servidor de E-mail',  'status': 'online',  'uptime_percent': 99.3},
            {'name': 'File Server',         'status': 'online',  'uptime_percent': 97.8},
            {'name': 'Web Server',          'status': 'online',  'uptime_percent': 98.9},
        ]

    tbl_data = [
        [Paragraph('<b>Serviço</b>',    S['cell_bold']),
         Paragraph('<b>Estado</b>',     S['cell_bold']),
         Paragraph('<b>Uptime (%)</b>', S['cell_bold']),
         Paragraph('<b>Disponibilidade</b>', S['cell_bold'])],
    ]

    for svc in services:
        st  = svc.get('status', 'online')
        upt = svc.get('uptime_percent', 100)
        sc  = C_SUCCESS if st == 'online' else C_WARNING if st == 'degraded' else C_DANGER
        sl  = {'online': '* Online', 'degraded': 'o Degradado', 'offline': '○ Offline'}.get(st, st)

        tbl_data.append([
            Paragraph(svc.get('name', '--'),                S['cell']),
            Paragraph(f'<font color="#{_hex(sc)}">{sl}</font>', S['cell']),
            Paragraph(f'{upt:.2f}%',                       S['cell']),
            _uptime_bar(upt),
        ])

    tbl = Table(tbl_data, colWidths=[5*cm, 3*cm, 2.8*cm, 6.2*cm])
    tbl.setStyle(TableStyle([
        ('BACKGROUND',    (0,0), (-1,0), C_NAVY),
        ('TEXTCOLOR',     (0,0), (-1,0), C_WHITE),
        ('ROWBACKGROUNDS',(0,1), (-1,-1), [C_LGRAY, C_WHITE]),
        ('GRID',          (0,0), (-1,-1), 0.4, C_BORDER),
        ('TOPPADDING',    (0,0), (-1,-1), 7),
        ('BOTTOMPADDING', (0,0), (-1,-1), 7),
        ('LEFTPADDING',   (0,0), (-1,-1), 8),
        ('RIGHTPADDING',  (0,0), (-1,-1), 8),
        ('VALIGN',        (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 0.4*cm))


class _UptimeBar(Flowable):
    def __init__(self, value, width=150, height=14):
        Flowable.__init__(self)
        self.value = value
        self.width = width
        self.height = height

    def wrap(self, *args):
        return self.width, self.height

    def draw(self):
        c = self.canv
        w, h = self.width, self.height
        pct = self.value / 100
        color = C_SUCCESS if self.value >= 99 else C_WARNING if self.value >= 95 else C_DANGER
        c.setFillColor(C_BORDER)
        c.roundRect(0, 2, w, 8, 3, fill=1, stroke=0)
        if pct > 0:
            c.setFillColor(color)
            c.roundRect(0, 2, w * pct, 8, 3, fill=1, stroke=0)

def _uptime_bar(val):
    return _UptimeBar(val)


# ── Seção: Análise DHCP ──────────────────────────────────────────
def _build_dhcp_section(story, styles, data):
    S = styles
    story.append(Paragraph('5. ANÁLISE DO POOL DHCP', S['h1']))
    story.append(SectionDivider())
    story.append(Spacer(1, 0.3*cm))

    dhcp = data.get('dhcp', {})
    total = dhcp.get('total', 254)
    used  = dhcp.get('used', 0)
    avail = dhcp.get('available', total)
    pct   = dhcp.get('usage_percent', 0)
    hours = dhcp.get('hours_to_saturation')

    desc = f"""
    O pool DHCP do escopo <b>{dhcp.get('scope','192.168.1.0/24')}</b> (servidor 
    <b>{dhcp.get('server','192.168.1.1')}</b>) apresenta actualmente <b>{used}</b> 
    endereços IP atribuídos de um total de <b>{total}</b>, representando uma taxa de 
    ocupação de <b>{pct:.1f}%</b>. 
    {f'Com base na tendência actual, o pool atingirá a capacidade total em aproximadamente <b>{hours}h</b>, exigindo atenção.' if hours and hours < 72 else 'O pool apresenta capacidade suficiente para o curto prazo.'}
    """
    story.append(Paragraph(desc, S['body']))
    story.append(Spacer(1, 0.3*cm))

    dhcp_data = [
        [Paragraph('<b>Parâmetro</b>', S['cell_bold']),
         Paragraph('<b>Valor</b>',     S['cell_bold']),
         Paragraph('<b>Estado</b>',    S['cell_bold'])],
        [Paragraph('Escopo',           S['cell']), Paragraph(dhcp.get('scope','192.168.1.0/24'), S['cell']), Paragraph('—',S['cell'])],
        [Paragraph('IPs Totais',       S['cell']), Paragraph(str(total), S['cell']), Paragraph('—',S['cell'])],
        [Paragraph('IPs em Uso',       S['cell']), Paragraph(str(used),  S['cell']),
         Paragraph(f'<font color="#{_hex(C_DANGER if pct>85 else C_WARNING if pct>70 else C_SUCCESS)}"><b>{pct:.1f}%</b></font>', S['cell'])],
        [Paragraph('IPs Disponíveis',  S['cell']), Paragraph(str(avail), S['cell']), Paragraph('—',S['cell'])],
        [Paragraph('Saturação Estimada',S['cell']),
         Paragraph(f'~{hours}h' if hours else 'Não determinado', S['cell']),
         Paragraph(f'<font color="#{_hex(C_DANGER if hours and hours<24 else C_WARNING if hours and hours<72 else C_SUCCESS)}"><b>{"URGENTE" if hours and hours<24 else "ATENÇÃO" if hours and hours<72 else "ESTÁVEL"}</b></font>', S['cell'])],
    ]

    tbl = Table(dhcp_data, colWidths=[5.5*cm, 5*cm, 5.5*cm])
    tbl.setStyle(TableStyle([
        ('BACKGROUND',    (0,0), (-1,0), C_NAVY),
        ('TEXTCOLOR',     (0,0), (-1,0), C_WHITE),
        ('ROWBACKGROUNDS',(0,1), (-1,-1), [C_LGRAY, C_WHITE]),
        ('GRID',          (0,0), (-1,-1), 0.4, C_BORDER),
        ('TOPPADDING',    (0,0), (-1,-1), 7),
        ('BOTTOMPADDING', (0,0), (-1,-1), 7),
        ('LEFTPADDING',   (0,0), (-1,-1), 10),
        ('RIGHTPADDING',  (0,0), (-1,-1), 10),
        ('VALIGN',        (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 0.4*cm))

    # Barra visual do pool
    story.append(ProgressBar(
        f'Ocupação do Pool DHCP ({used}/{total} IPs)',
        pct, 100,
        C_DANGER if pct > 85 else C_WARNING if pct > 70 else C_SUCCESS,
        440
    ))
    story.append(Spacer(1, 0.4*cm))


# ── Seção: Recomendações ─────────────────────────────────────────
def _build_recommendations(story, styles, data):
    S = styles
    story.append(Paragraph('6. RECOMENDAÇÕES TÉCNICAS', S['h1']))
    story.append(SectionDivider())
    story.append(Spacer(1, 0.3*cm))

    intro = """
    Com base na análise dos dados coletados e nos padrões identificados pelo motor de 
    previsão, a equipa técnica do IPPLS deve considerar as seguintes acções para manter 
    a estabilidade e a disponibilidade da infraestrutura:
    """
    story.append(Paragraph(intro, S['body']))
    story.append(Spacer(1, 0.3*cm))

    metrics = data.get('metrics', {})
    dhcp    = data.get('dhcp', {})

    recs = []

    mem_max = (metrics.get('memory_percent', {}).get('max') or 0)
    if mem_max > 85:
        recs.append(('ALTA',    C_DANGER,  'Expansão de Memória RAM',
            f'O pico de memória atingiu {mem_max:.1f}%. Recomenda-se avaliação para expansão ou redistribuição de carga entre as VMs Hyper-V.'))

    disk_avg = (metrics.get('disk_percent', {}).get('avg') or 0)
    if disk_avg > 75:
        recs.append(('ALTA',    C_DANGER,  'Expansão de Armazenamento',
            f'A ocupação média do disco é de {disk_avg:.1f}%. Planear expansão ou implementar políticas de limpeza de dados antigos.'))

    cpu_avg = (metrics.get('cpu_percent', {}).get('avg') or 0)
    if cpu_avg > 65:
        recs.append(('MÉDIA',   C_WARNING, 'Balanceamento de Carga',
            f'A média de CPU ({cpu_avg:.1f}%) indica necessidade de distribuição de processos ou agendamento de tarefas intensivas para períodos de menor carga.'))

    dhcp_pct = dhcp.get('usage_percent', 0)
    if dhcp_pct > 70:
        recs.append(('ALTA',    C_DANGER,  'Expansão do Pool DHCP',
            f'O pool de IPs está a {dhcp_pct:.1f}% de capacidade. Expandir o escopo ou implementar políticas de lease mais agressivas.'))

    if data.get('alerts_critical', 0) > 3:
        recs.append(('ALTA',    C_DANGER,  'Revisão de Hardware',
            'O número elevado de alertas críticos sugere degradação de componentes. Recomendam-se diagnósticos de hardware e substituição preventiva.'))

    # Recomendações padrão sempre presentes
    recs.append(('BAIXA',   C_SUCCESS, 'Actualização do Windows Server 2012 R2',
        'O sistema operativo legacy limita as capacidades de monitoramento e segurança. Planear migração para Windows Server 2022 ou equivalente Linux.'))
    recs.append(('MÉDIA',   C_WARNING, 'Backup e Disaster Recovery',
        'Implementar ou validar o plano de backup automático diário com testes mensais de recuperação para todos os serviços críticos.'))
    recs.append(('BAIXA',   C_SUCCESS, 'Documentação Técnica',
        'Manter documentação actualizada da infraestrutura, incluindo diagramas de rede, configurações do AD, DHCP e inventário de hardware.'))

    priorities = {'ALTA': 1, 'MÉDIA': 2, 'BAIXA': 3}
    recs.sort(key=lambda r: priorities.get(r[0], 4))

    tbl_data = [
        [Paragraph('<b>Prioridade</b>', S['cell_bold']),
         Paragraph('<b>Acção Recomendada</b>', S['cell_bold']),
         Paragraph('<b>Descrição</b>', S['cell_bold'])],
    ]

    for priority, color, title, desc in recs:
        tbl_data.append([
            Paragraph(f'<font color="#{_hex(color)}"><b>{priority}</b></font>', S['cell']),
            Paragraph(f'<b>{title}</b>', S['cell']),
            Paragraph(desc, S['cell_bold'] if False else S['cell']),
        ])

    tbl = Table(tbl_data, colWidths=[2.2*cm, 5*cm, 8.8*cm])
    tbl.setStyle(TableStyle([
        ('BACKGROUND',    (0,0), (-1,0), C_NAVY),
        ('TEXTCOLOR',     (0,0), (-1,0), C_WHITE),
        ('ROWBACKGROUNDS',(0,1), (-1,-1), [C_LGRAY, C_WHITE]),
        ('GRID',          (0,0), (-1,-1), 0.4, C_BORDER),
        ('TOPPADDING',    (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
        ('LEFTPADDING',   (0,0), (-1,-1), 8),
        ('RIGHTPADDING',  (0,0), (-1,-1), 8),
        ('VALIGN',        (0,0), (-1,-1), 'TOP'),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 0.5*cm))


# ── Seção: Previsões ──────────────────────────────────────────────
def _build_predictions_section(story, styles, data):
    S = styles
    story.append(Paragraph('7. ANÁLISE PREDITIVA — PREVISÃO DE FALHAS', S['h1']))
    story.append(SectionDivider())
    story.append(Spacer(1, 0.3*cm))

    desc = """
    O motor de previsão aplica <b>regressão linear</b> sobre os dados históricos das últimas 
    24 horas para projectar o comportamento de cada recurso nas próximas 6h, 12h, 24h e 48h. 
    Valores projectados acima de 90% indicam risco de interrupção de serviço.
    """
    story.append(Paragraph(desc, S['body']))
    story.append(Spacer(1, 0.3*cm))

    predictions = data.get('predictions', {})

    pred_tbl_data = [
        [Paragraph('<b>Métrica</b>',        S['cell_bold']),
         Paragraph('<b>Actual</b>',          S['cell_bold']),
         Paragraph('<b>+6h</b>',             S['cell_bold']),
         Paragraph('<b>+12h</b>',            S['cell_bold']),
         Paragraph('<b>+24h</b>',            S['cell_bold']),
         Paragraph('<b>+48h</b>',            S['cell_bold']),
         Paragraph('<b>Tendência</b>',       S['cell_bold']),
         Paragraph('<b>Crit. em</b>',        S['cell_bold'])],
    ]

    metric_names = {
        'cpu_percent':    'CPU (%)',
        'memory_percent': 'Memória (%)',
        'disk_percent':   'Disco (%)',
    }

    for key, name in metric_names.items():
        p = predictions.get(key)
        if not p:
            continue
        f   = p.get('forecast', {})
        ttc = p.get('time_to_critical')
        trend = p.get('trend', 'estável')
        trend_icon = '↑' if trend == 'crescente' else '↓' if trend == 'decrescente' else '→'
        trend_color = C_DANGER if trend == 'crescente' else C_SUCCESS if trend == 'decrescente' else C_GRAY

        def _fmtv(v):
            if v is None: return '--'
            c = C_DANGER if v > 90 else C_WARNING if v > 75 else C_SUCCESS
            return Paragraph(f'<font color="#{_hex(c)}">{v:.1f}</font>', S['cell'])

        ttc_str = f'~{ttc}h' if ttc is not None else 'N/A'
        ttc_col = C_DANGER if ttc and ttc < 12 else C_WARNING if ttc and ttc < 48 else C_SUCCESS

        pred_tbl_data.append([
            Paragraph(name, S['cell']),
            _fmtv(p.get('current')),
            _fmtv(f.get('6h')),
            _fmtv(f.get('12h')),
            _fmtv(f.get('24h')),
            _fmtv(f.get('48h')),
            Paragraph(f'<font color="#{_hex(trend_color)}"><b>{trend_icon} {trend}</b></font>', S['cell']),
            Paragraph(f'<font color="#{_hex(ttc_col)}"><b>{ttc_str}</b></font>', S['cell']),
        ])

    if len(pred_tbl_data) > 1:
        tbl = Table(pred_tbl_data, colWidths=[2.8*cm, 1.6*cm, 1.6*cm, 1.6*cm, 1.8*cm, 1.8*cm, 2.8*cm, 2*cm])
        tbl.setStyle(TableStyle([
            ('BACKGROUND',    (0,0), (-1,0), C_NAVY),
            ('TEXTCOLOR',     (0,0), (-1,0), C_WHITE),
            ('ROWBACKGROUNDS',(0,1), (-1,-1), [C_LGRAY, C_WHITE]),
            ('GRID',          (0,0), (-1,-1), 0.4, C_BORDER),
            ('TOPPADDING',    (0,0), (-1,-1), 7),
            ('BOTTOMPADDING', (0,0), (-1,-1), 7),
            ('LEFTPADDING',   (0,0), (-1,-1), 6),
            ('RIGHTPADDING',  (0,0), (-1,-1), 6),
            ('VALIGN',        (0,0), (-1,-1), 'MIDDLE'),
        ]))
        story.append(tbl)
    else:
        story.append(Paragraph('Dados de previsão indisponíveis (histórico insuficiente).', S['body_sm']))

    story.append(Spacer(1, 0.4*cm))


# ── Seção: Conclusão ─────────────────────────────────────────────
def _build_conclusion(story, styles, data):
    S = styles
    story.append(Paragraph('8. CONCLUSÃO', S['h1']))
    story.append(SectionDivider())
    story.append(Spacer(1, 0.3*cm))

    uptime = data.get('uptime', 99.2)
    text = f"""
    O Sistema de Monitoramento e Previsão de Falhas do IPPLS demonstrou eficácia na 
    identificação proactiva de anomalias na infraestrutura do servidor central. 
    Durante o período analisado, o sistema manteve um índice de disponibilidade de 
    <b>{uptime:.2f}%</b>, com <b>{data.get('alerts_critical',0)}</b> alertas críticos devidamente 
    registados e tratados.
    <br/><br/>
    A implementação do modelo preditivo baseado em regressão linear permitiu antecipar 
    situações de risco, possibilitando intervenções técnicas planeadas em detrimento de 
    respostas reactivas a falhas já consolidadas. Este paradigma representa uma transição 
    significativa do modelo operacional do departamento de TI, alinhada com as boas práticas 
    de ITIL e governança de TI.
    <br/><br/>
    Recomenda-se a continuidade do monitoramento contínuo, a implementação das acções 
    correctivas identificadas na Secção 6, e a revisão periódica dos thresholds de alerta 
    conforme a evolução da infraestrutura.
    """
    story.append(Paragraph(text, S['body']))
    story.append(Spacer(1, 0.5*cm))

    # Assinaturas
    sig_data = [
        [Paragraph('Elaborado por', S['body_sm']),
         Paragraph('Verificado por', S['body_sm']),
         Paragraph('Aprovado por', S['body_sm'])],
        [Paragraph('_' * 28, S['body_sm']),
         Paragraph('_' * 28, S['body_sm']),
         Paragraph('_' * 28, S['body_sm'])],
        [Paragraph('Equipa de TI — IPPLS', S['body_sm']),
         Paragraph('Responsável Técnico', S['body_sm']),
         Paragraph('Director de TI', S['body_sm'])],
        [Paragraph(datetime.now().strftime('%d/%m/%Y'), S['body_sm']),
         Paragraph('__/__/____', S['body_sm']),
         Paragraph('__/__/____', S['body_sm'])],
    ]

    sig_tbl = Table(sig_data, colWidths=[5.5*cm, 5.5*cm, 5.5*cm])
    sig_tbl.setStyle(TableStyle([
        ('TOPPADDING',    (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('LEFTPADDING',   (0,0), (-1,-1), 10),
        ('ALIGN',         (0,0), (-1,-1), 'CENTER'),
        ('BOX',           (0,0), (-1,-1), 0.5, C_BORDER),
        ('INNERGRID',     (0,0), (-1,-1), 0.3, C_BORDER),
        ('BACKGROUND',    (0,0), (-1,0),  C_LGRAY),
    ]))

    story.append(sig_tbl)


# ══════════════════════════════════════════════════════════════════
#  FUNÇÃO PÚBLICA — gerar PDF
# ══════════════════════════════════════════════════════════════════

def generate_pdf(report_data: dict) -> bytes:
    """
    Gera o relatório PDF completo e retorna como bytes.

    Args:
        report_data: dicionário com todos os dados do relatório
                     (veja ReportDataBuilder abaixo)
    Returns:
        bytes do PDF gerado
    """
    buf    = io.BytesIO()
    styles = _build_styles()
    now    = datetime.now()

    period_label = report_data.get('period_label', '7 dias')

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        title='Relatório de Monitoramento — IPPLS',
        author='Sistema IPPLS Monitor',
        subject='Relatório Técnico de Disponibilidade e Previsão de Falhas',
        creator='IPPLS Monitor v2.0',
        rightMargin=1.5*cm, leftMargin=1.5*cm,
        topMargin=2.2*cm,   bottomMargin=1.8*cm,
    )

    # ── Header/Footer Handler ─────────────────────────────────
    hf = HeaderFooterCanvas(buf, 'Relatório IPPLS', f'Período: {period_label}')

    story = []
    _build_cover(story, styles, report_data)
    _build_executive_summary(story, styles, report_data)
    story.append(Spacer(1, 0.3*cm))
    _build_metrics_section(story, styles, report_data)
    story.append(PageBreak())
    _build_alerts_section(story, styles, report_data)
    story.append(Spacer(1, 0.3*cm))
    _build_services_section(story, styles, report_data)
    story.append(PageBreak())
    _build_dhcp_section(story, styles, report_data)
    story.append(Spacer(1, 0.3*cm))
    _build_predictions_section(story, styles, report_data)
    story.append(PageBreak())
    _build_recommendations(story, styles, report_data)
    story.append(Spacer(1, 0.3*cm))
    _build_conclusion(story, styles, report_data)

    doc.build(story, onLaterPages=hf.afterPage, onFirstPage=lambda c, d: None)
    return buf.getvalue()


# ══════════════════════════════════════════════════════════════════
#  ReportDataBuilder — constrói o dicionário de dados
# ══════════════════════════════════════════════════════════════════

class ReportDataBuilder:
    """Recolhe dados da base de dados para popular o relatório."""

    def __init__(self, db_session=None, days=7):
        self.db_session = db_session
        self.days       = days

    def build(self) -> dict:
        """Retorna o dicionário completo de dados para o relatório."""
        try:
            if self.db_session:
                return self._from_db()
        except Exception:
            pass
        return self._simulated()

    def _from_db(self) -> dict:
        """Recolhe dados reais da base de dados SQLAlchemy."""
        import time
        from sqlalchemy import func

        session = self.db_session
        since   = time.time() - self.days * 86400
        now     = time.time()

        # Import dinâmico dos modelos (evita dependência circular)
        try:
            from ..models.models import Metric, Alert, Service
        except ImportError:
            try:
                from models.models import Metric, Alert, Service
            except ImportError:
                return self._simulated()

        # Métricas
        metrics = {}
        for col, key in [('cpu_percent', 'cpu_percent'), ('memory_percent', 'memory_percent'), ('disk_percent', 'disk_percent')]:
            try:
                row = session.query(
                    func.avg(getattr(Metric, col)).label('avg'),
                    func.max(getattr(Metric, col)).label('max'),
                    func.min(getattr(Metric, col)).label('min'),
                    func.count(getattr(Metric, col)).label('samples'),
                ).filter(Metric.timestamp > since).one()
                metrics[key] = {
                    'avg':     float(row.avg or 0),
                    'max':     float(row.max or 0),
                    'min':     float(row.min or 0),
                    'samples': int(row.samples or 0),
                }
            except Exception:
                metrics[key] = {'avg': 0, 'max': 0, 'min': 0, 'samples': 0}

        # Alertas
        try:
            alerts_q   = session.query(Alert).filter(Alert.timestamp > since).all()
            alert_list = [{'severity': a.severity, 'component': a.component,
                           'message': a.message, 'timestamp': a.timestamp,
                           'resolved': bool(a.resolved)} for a in alerts_q]
        except Exception:
            alert_list = []

        # Serviços
        try:
            services_q = session.query(Service).all()
            services   = [{'name': s.name, 'status': s.status,
                            'uptime_percent': s.uptime_percent or 100} for s in services_q]
        except Exception:
            services = []

        # Uptime
        total_s = metrics.get('cpu_percent', {}).get('samples', 1) or 1
        crit_s  = session.query(func.count()).filter(
            Metric.timestamp > since,
            Metric.cpu_percent > 90
        ).scalar() or 0
        uptime  = round((1 - crit_s / total_s) * 100, 2)

        critical = sum(1 for a in alert_list if a['severity'] == 'critical')
        warning  = sum(1 for a in alert_list if a['severity'] == 'warning')

        # DHCP — dados simulados (sem modelo próprio)
        dhcp = self._simulated_dhcp()

        # Previsões
        try:
            from ..services.predictor import PredictionEngine
            pred = PredictionEngine().predict_all()
        except Exception:
            pred = {}

        return {
            'period_label':    f'{self.days} dias',
            'uptime':          uptime,
            'alerts_critical': critical,
            'alerts_warning':  warning,
            'alerts_total':    len(alert_list),
            'metrics_at_risk': sum(1 for m in metrics.values() if (m.get('max') or 0) > 85),
            'metrics':         metrics,
            'alert_list':      alert_list[:20],
            'services':        services,
            'dhcp':            dhcp,
            'predictions':     pred,
        }

    def _simulated(self) -> dict:
        """Dados simulados para demonstração / quando DB não disponível."""
        import random
        rng = random.Random(42)

        metrics = {
            'cpu_percent':    {'avg': 52.4, 'max': 87.3, 'min': 12.1, 'samples': 2016},
            'memory_percent': {'avg': 71.8, 'max': 91.2, 'min': 48.3, 'samples': 2016},
            'disk_percent':   {'avg': 78.5, 'max': 82.1, 'min': 70.3, 'samples': 2016},
        }

        now = time.time()
        alert_list = [
            {'severity': 'critical', 'component': 'Memória',        'message': 'Memória RAM em estado crítico: 91.2%',              'timestamp': now - 86000, 'resolved': True},
            {'severity': 'warning',  'component': 'CPU',            'message': 'Uso de CPU elevado: 83.1% — carga de trabalho',     'timestamp': now - 72000, 'resolved': True},
            {'severity': 'critical', 'component': 'DHCP',           'message': 'Pool de IPs a 92% — iminente esgotamento',          'timestamp': now - 50000, 'resolved': True},
            {'severity': 'warning',  'component': 'Disco',          'message': 'Disco do sistema com 80% de ocupação',               'timestamp': now - 30000, 'resolved': True},
            {'severity': 'warning',  'component': 'Active Directory','message': 'Latência de autenticação aumentou 40%',             'timestamp': now - 12000, 'resolved': False},
            {'severity': 'warning',  'component': 'Memória',        'message': 'Tendência crescente detectada — previsão 88% em 8h','timestamp': now - 3600,  'resolved': False},
        ]

        services = [
            {'name': 'Active Directory',  'status': 'online',   'uptime_percent': 99.9},
            {'name': 'DNS Server',         'status': 'online',   'uptime_percent': 99.7},
            {'name': 'DHCP Server',        'status': 'online',   'uptime_percent': 98.5},
            {'name': 'Hyper-V',            'status': 'online',   'uptime_percent': 99.8},
            {'name': 'Sistema de Gestão',  'status': 'online',   'uptime_percent': 99.1},
            {'name': 'Servidor de E-mail', 'status': 'degraded', 'uptime_percent': 96.3},
            {'name': 'File Server',        'status': 'online',   'uptime_percent': 97.8},
            {'name': 'Web Server',         'status': 'online',   'uptime_percent': 98.9},
        ]

        predictions = {
            'cpu_percent': {
                'current': 52.4, 'slope_per_hour': 0.12, 'r2_score': 0.73,
                'trend': 'crescente', 'time_to_critical': 312.0,
                'forecast': {'6h': 53.1, '12h': 53.8, '24h': 55.3, '48h': 58.2},
            },
            'memory_percent': {
                'current': 71.8, 'slope_per_hour': 0.31, 'r2_score': 0.88,
                'trend': 'crescente', 'time_to_critical': 58.7,
                'forecast': {'6h': 73.7, '12h': 75.5, '24h': 79.2, '48h': 86.7},
            },
            'disk_percent': {
                'current': 78.5, 'slope_per_hour': 0.08, 'r2_score': 0.95,
                'trend': 'crescente', 'time_to_critical': 143.8,
                'forecast': {'6h': 79.0, '12h': 79.5, '24h': 80.4, '48h': 82.3},
            },
        }

        return {
            'period_label':    '7 dias',
            'uptime':          98.7,
            'alerts_critical': 2,
            'alerts_warning':  4,
            'alerts_total':    6,
            'metrics_at_risk': 2,
            'metrics':         metrics,
            'alert_list':      alert_list,
            'services':        services,
            'dhcp':            self._simulated_dhcp(),
            'predictions':     predictions,
        }

    @staticmethod
    def _simulated_dhcp():
        return {
            'scope':              '192.168.1.0/24',
            'server':             '192.168.1.1',
            'total':              254,
            'used':               198,
            'available':          56,
            'usage_percent':      78.0,
            'hours_to_saturation': 186.7,
        }
