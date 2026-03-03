from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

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

class Tecnico(db.Model):
    __tablename__ = "tecnico"

    id = db.Column(db.Integer, primary_key=True)

    nome_completo = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255), unique=True)
    telefone = db.Column(db.String(20))

    data_admissao = db.Column(db.DateTime)
    estado = db.Column(db.String(20), default="ativo")
    ultima_atividade = db.Column(db.DateTime)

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