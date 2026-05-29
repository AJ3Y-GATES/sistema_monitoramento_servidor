from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash


db = SQLAlchemy()

class Servidor(db.Model):
    __tablename__ = "servidor"

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    fabricante = db.Column(db.String(100))
    cpu_nucleos = db.Column(db.Integer, nullable=False)
    ram = db.Column(db.Integer, nullable=False)  # em GB
    disco = db.Column(db.Integer, nullable=False)  # em GB
    estado = db.Column(db.String(20), default="ativo")

    servicos = db.relationship("Servico", backref="servidor", lazy=True)
    metricas = db.relationship("Metrica", backref="servidor", lazy=True)
    alertas = db.relationship("Alerta", backref="servidor")


class Metrica(db.Model):
    __tablename__ = "metrica"

    id = db.Column(db.Integer, primary_key=True)
    servidor_id = db.Column(db.Integer, db.ForeignKey("servidor.id"), nullable=False)

    data_hora = db.Column(db.DateTime, default=datetime.utcnow)

    cpu_uso = db.Column(db.Float)
    ram_uso = db.Column(db.Float)
    ram_free = db.Column(db.Float)
    disco_uso = db.Column(db.Float)
    io_disco = db.Column(db.Float)

    rede_in = db.Column(db.Float)
    rede_out = db.Column(db.Float)

    latencia = db.Column(db.Float)
    temperatura = db.Column(db.Float)
    processos_ativos = db.Column(db.Integer)

    data_coleta = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class Servico(db.Model):
    __tablename__ = "servico"

    id = db.Column(db.Integer, primary_key=True)
    servidor_id = db.Column(db.Integer, db.ForeignKey("servidor.id"), nullable=False)

    nome_servico = db.Column(db.String(100), nullable=False)
    sigla = db.Column(db.String(50))
    tipo = db.Column(db.String(50))
    porta = db.Column(db.Integer)
    protocolo = db.Column(db.String(50))
    nivel_critico = db.Column(db.String(10))  # alto, medio, baixo
    dependencia = db.Column(db.String(50))
    estado = db.Column(db.String(20), default="ativo")
    descricao = db.Column(db.String(255))




class Alerta(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    servidor_id = db.Column(db.Integer, db.ForeignKey('servidor.id'), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)  # cpu, ram, disco
    valor = db.Column(db.Float, nullable=False)
    limite = db.Column(db.Float, nullable=False)
    data_alerta = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    status = db.Column(db.String(20), default="ativo")  # ativo ou resolvido


class Incidente(db.Model):
    __tablename__ = "incidente"

    id = db.Column(db.Integer, primary_key=True)

    servidor_id = db.Column(db.Integer, db.ForeignKey("servidor.id"))

    servicos_afetados = db.Column(db.String(255))

    data_inicio = db.Column(db.DateTime)
    data_detecao = db.Column(db.DateTime)
    data_resolucao = db.Column(db.DateTime)

    duracao_min = db.Column(db.Integer)
    mttr_min = db.Column(db.Integer)

    tipo_falha = db.Column(db.String(50))
    causa_raiz = db.Column(db.String(255))
    impacto = db.Column(db.String(255))

    risco = db.Column(db.String(20))

    tecnico_responsavel = db.Column(db.String(255))

    acoes_corretivas = db.Column(db.String(255))
    acoes_preventivas = db.Column(db.String(255))

    estado = db.Column(db.String(20), default="aberto")
    observacao = db.Column(db.String(255))


class Tecnico(UserMixin, db.Model):
    __tablename__ = "tecnico"

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    senha_hash = db.Column(db.String(200), nullable=False)
    nivel = db.Column(db.String(20), default="tecnico")  # admin ou tecnico
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, senha):
        self.senha_hash = generate_password_hash(senha)

    def check_password(self, senha):
        return check_password_hash(self.senha_hash, senha)


class Relatorio(db.Model):
    __tablename__ = "relatorio"

    id = db.Column(db.Integer, primary_key=True)

    periodo = db.Column(db.Date)
    data_geracao = db.Column(db.DateTime, default=datetime.utcnow)

    servico_id = db.Column(db.Integer, db.ForeignKey("servico.id"))

    uptime = db.Column(db.Float)
    down_time = db.Column(db.Float)

    n_incidentes = db.Column(db.Integer)
    mttr_medio = db.Column(db.Float)

    cpu_media = db.Column(db.Float)
    ram_media = db.Column(db.Float)
    disco_media = db.Column(db.Float)

    administrador = db.Column(db.String(255))


class SystemLog(db.Model):
    __tablename__ = "system_log"

    id = db.Column(db.Integer, primary_key=True)
    data_hora = db.Column(db.DateTime, default=datetime.utcnow)

    nivel = db.Column(db.String(20))  # INFO, WARNING, ERROR
    origem = db.Column(db.String(100))
    mensagem = db.Column(db.Text)


class ServicoEstado(db.Model):
    """
    Histórico de estados dos serviços Windows recebidos via payload do agente.
    Populado automaticamente em agent_routes.py a cada ingest.
    """
    __tablename__ = "servico_estado"

    id          = db.Column(db.Integer, primary_key=True)
    servidor_id = db.Column(db.Integer, db.ForeignKey("servidor.id"), nullable=False)
    nome        = db.Column(db.String(100), nullable=False)  # nome interno (ex: Spooler)
    estado      = db.Column(db.String(30),  nullable=False)  # running, stopped, paused
    registado_em = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class Previsao(db.Model):
    """
    Previsões de degradação calculadas pelo predictor.py via APScheduler.
    Substituída a cada ciclo — representa sempre o estado mais recente.
    """
    __tablename__ = "previsao"

    id                 = db.Column(db.Integer, primary_key=True)
    servidor_id        = db.Column(db.Integer, db.ForeignKey("servidor.id"), nullable=False)

    # "cpu" | "ram" | "disco" | "servico"
    componente         = db.Column(db.String(30), nullable=False)

    # Para cpu/ram/disco: nome do componente. Para serviços: nome do serviço
    detalhe            = db.Column(db.String(100))

    valor_atual        = db.Column(db.Float)           # % actual (cpu/ram/disco)
    tendencia_hora     = db.Column(db.Float)           # variação média por hora
    horas_ate_critico  = db.Column(db.Float)           # None = não vai atingir limite

    # "normal" | "aviso" | "critico"
    nivel_risco        = db.Column(db.String(20), nullable=False, default="normal")

    mensagem           = db.Column(db.String(255))     # texto legível para o dashboard
    calculado_em       = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class PrevisaoHistorico(db.Model):
    """
    Histórico versionado das previsões por execução (run_id) para auditoria.
    """
    __tablename__ = "previsao_historico"

    id                 = db.Column(db.Integer, primary_key=True)
    run_id             = db.Column(db.String(50), nullable=False, index=True)
    servidor_id        = db.Column(db.Integer, db.ForeignKey("servidor.id"), nullable=False)
    componente         = db.Column(db.String(30), nullable=False)
    detalhe            = db.Column(db.String(100))
    valor_atual        = db.Column(db.Float)
    tendencia_hora     = db.Column(db.Float)
    horas_ate_critico  = db.Column(db.Float)
    nivel_risco        = db.Column(db.String(20), nullable=False, default="normal")
    mensagem           = db.Column(db.String(255))
    threshold          = db.Column(db.Float)
    modelos_usados     = db.Column(db.Integer, default=0)
    confianca          = db.Column(db.Float)
    status_previsao    = db.Column(db.String(20), default="ok")  # ok | insuficiente
    calculado_em       = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class PredictorJobRun(db.Model):
    """
    Saúde de cada execução do job preditivo.
    """
    __tablename__ = "predictor_job_run"

    id                     = db.Column(db.Integer, primary_key=True)
    run_id                 = db.Column(db.String(50), nullable=False, unique=True, index=True)
    status                 = db.Column(db.String(20), nullable=False, default="running")  # running | success | failed
    started_em             = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    finished_em            = db.Column(db.DateTime)
    duracao_ms             = db.Column(db.Integer)
    servidores_processados = db.Column(db.Integer, default=0)
    previsoes_geradas      = db.Column(db.Integer, default=0)
    excecao                = db.Column(db.String(500))


class HardwareSnapshot(db.Model):
    """
    Histórico de saúde física do hardware — snapshot por servidor a cada ingest.
    Usado pelo hardware_predictor.py para detectar tendências de degradação.
    """
    __tablename__ = "hardware_snapshot"

    id          = db.Column(db.Integer, primary_key=True)
    servidor_id = db.Column(db.Integer, db.ForeignKey("servidor.id"), nullable=False)
    registado_em = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # S.M.A.R.T. — por disco (JSON serializado)
    smart_json          = db.Column(db.Text)   # lista de discos com atributos SMART

    # RAM ECC
    ecc_suportado       = db.Column(db.Boolean, default=False)
    ecc_erros_corrigidos    = db.Column(db.Integer, default=0)
    ecc_erros_nao_corrigidos = db.Column(db.Integer, default=0)

    # CPU Throttling
    cpu_freq_actual_mhz = db.Column(db.Float)
    cpu_freq_max_mhz    = db.Column(db.Float)
    cpu_throttling_pct  = db.Column(db.Float)

    # Event Logs — número de erros de hardware nas últimas 24h
    event_errors_count  = db.Column(db.Integer, default=0)
    event_errors_json   = db.Column(db.Text)   # detalhes dos eventos


class ManutencaoPreventiva(db.Model):
    """
    Rotinas de manutencao preventiva geradas automaticamente pelo predictor
    quando um recurso e previsto como critico em menos de 24 horas.
    """
    __tablename__ = "manutencao_preventiva"

    id           = db.Column(db.Integer, primary_key=True)
    servidor_id  = db.Column(db.Integer, db.ForeignKey("servidor.id"), nullable=False, index=True)

    # cpu | ram | disco | hardware_disco | hardware_ram | hardware_cpu
    componente   = db.Column(db.String(50),  nullable=False)
    descricao    = db.Column(db.String(500), nullable=False)
    acao_sugerida = db.Column(db.String(500))

    # alta | media | baixa
    prioridade   = db.Column(db.String(20), default="alta", index=True)

    # pendente | em_curso | concluida | cancelada
    estado       = db.Column(db.String(20), default="pendente", index=True)

    horas_ate_critico = db.Column(db.Float)   # quando foi criada, quantas horas restavam
    valor_previsto    = db.Column(db.Float)   # valor do recurso quando criada a rotina

    criada_em    = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    prazo        = db.Column(db.DateTime)     # sugerido com base em horas_ate_critico
    concluida_em = db.Column(db.DateTime)

    observacao   = db.Column(db.String(500))



class ConfiguracaoSistema(db.Model):
    __tablename__ = "configuracao_sistema"

    id          = db.Column(db.Integer, primary_key=True)
    servidor_id = db.Column(db.Integer, db.ForeignKey("servidor.id"), nullable=False)

    # Thresholds de Hardware
    cpu_overload_pct   = db.Column(db.Float, default=90.0)
    ram_saturation_pct = db.Column(db.Float, default=85.0)
    max_thermal_c      = db.Column(db.Float, default=75.0)
    disco_threshold    = db.Column(db.Float, default=85.0)

    # Motor de Predicao
    janela_discos_dias  = db.Column(db.Integer, default=15)
    janela_dhcp_horas   = db.Column(db.Integer, default=48)
    algoritmo_principal = db.Column(db.String(50), default="isolation_forest")

    atualizado_em = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)