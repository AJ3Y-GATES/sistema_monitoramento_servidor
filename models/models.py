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
    ram = db.Column(db.Integer, nullable=False)  
    disco = db.Column(db.Integer, nullable=False)  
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
    nivel_critico = db.Column(db.String(10))  
    dependencia = db.Column(db.String(50))
    estado = db.Column(db.String(20), default="ativo")
    descricao = db.Column(db.String(255))




class Alerta(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    servidor_id = db.Column(db.Integer, db.ForeignKey('servidor.id'), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)  
    valor = db.Column(db.Float, nullable=False)
    limite = db.Column(db.Float, nullable=False)
    data_alerta = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    status = db.Column(db.String(20), default="ativo")  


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
    nivel = db.Column(db.String(20), default="admin") 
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

    nivel = db.Column(db.String(20))  
    origem = db.Column(db.String(100))
    mensagem = db.Column(db.Text)


class ServicoEstado(db.Model):
    
    __tablename__ = "servico_estado"

    id          = db.Column(db.Integer, primary_key=True)
    servidor_id = db.Column(db.Integer, db.ForeignKey("servidor.id"), nullable=False)
    nome        = db.Column(db.String(100), nullable=False)  
    estado      = db.Column(db.String(30),  nullable=False)  
    registado_em = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class Previsao(db.Model):
    
    __tablename__ = "previsao"

    id                 = db.Column(db.Integer, primary_key=True)
    servidor_id        = db.Column(db.Integer, db.ForeignKey("servidor.id"), nullable=False)

    
    componente         = db.Column(db.String(30), nullable=False)

    
    detalhe            = db.Column(db.String(100))

    valor_atual        = db.Column(db.Float)           
    tendencia_hora     = db.Column(db.Float)           
    horas_ate_critico  = db.Column(db.Float)           

   
    nivel_risco        = db.Column(db.String(20), nullable=False, default="normal")

    mensagem           = db.Column(db.String(255))     
    calculado_em       = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class PrevisaoHistorico(db.Model):
    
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
    status_previsao    = db.Column(db.String(20), default="ok")  
    calculado_em       = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class PredictorJobRun(db.Model):
    
    __tablename__ = "predictor_job_run"

    id                     = db.Column(db.Integer, primary_key=True)
    run_id                 = db.Column(db.String(50), nullable=False, unique=True, index=True)
    status                 = db.Column(db.String(20), nullable=False, default="running")  
    started_em             = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    finished_em            = db.Column(db.DateTime)
    duracao_ms             = db.Column(db.Integer)
    servidores_processados = db.Column(db.Integer, default=0)
    previsoes_geradas      = db.Column(db.Integer, default=0)
    excecao                = db.Column(db.String(500))


class HardwareSnapshot(db.Model):
    
    __tablename__ = "hardware_snapshot"

    id          = db.Column(db.Integer, primary_key=True)
    servidor_id = db.Column(db.Integer, db.ForeignKey("servidor.id"), nullable=False)
    registado_em = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    
    smart_json          = db.Column(db.Text)  

    
    ecc_suportado       = db.Column(db.Boolean, default=False)
    ecc_erros_corrigidos    = db.Column(db.Integer, default=0)
    ecc_erros_nao_corrigidos = db.Column(db.Integer, default=0)

    
    cpu_freq_actual_mhz = db.Column(db.Float)
    cpu_freq_max_mhz    = db.Column(db.Float)
    cpu_throttling_pct  = db.Column(db.Float)

    
    event_errors_count  = db.Column(db.Integer, default=0)
    event_errors_json   = db.Column(db.Text)   


class ManutencaoPreventiva(db.Model):

    __tablename__ = "manutencao_preventiva"

    id           = db.Column(db.Integer, primary_key=True)
    servidor_id  = db.Column(db.Integer, db.ForeignKey("servidor.id"), nullable=False, index=True)

    
    componente   = db.Column(db.String(50),  nullable=False)
    descricao    = db.Column(db.String(500), nullable=False)
    acao_sugerida = db.Column(db.String(500))

    
    prioridade   = db.Column(db.String(20), default="alta", index=True)

    
    estado       = db.Column(db.String(20), default="pendente", index=True)

    horas_ate_critico = db.Column(db.Float)   
    valor_previsto    = db.Column(db.Float)   

    criada_em    = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    prazo        = db.Column(db.DateTime)     
    concluida_em = db.Column(db.DateTime)

    observacao   = db.Column(db.String(500))



class ConfiguracaoSistema(db.Model):
    __tablename__ = "configuracao_sistema"

    id          = db.Column(db.Integer, primary_key=True)
    servidor_id = db.Column(db.Integer, db.ForeignKey("servidor.id"), nullable=False)

    
    cpu_overload_pct   = db.Column(db.Float, default=90.0)
    ram_saturation_pct = db.Column(db.Float, default=85.0)
    max_thermal_c      = db.Column(db.Float, default=75.0)
    disco_threshold    = db.Column(db.Float, default=85.0)

    
    janela_discos_dias  = db.Column(db.Integer, default=15)
    janela_dhcp_horas   = db.Column(db.Integer, default=48)
    algoritmo_principal = db.Column(db.String(50), default="isolation_forest")

    atualizado_em = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)