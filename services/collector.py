import psutil
import os
from datetime import datetime
from models.models import db, Metrica, Servidor
from models.models import Alerta


def verificar_alerta(servidor_id, tipo, valor, limite):
    alerta_ativo = Alerta.query.filter_by(
        servidor_id=servidor_id,
        tipo=tipo,
        status="ativo"
    ).first()

    if valor > limite:
        if not alerta_ativo:
            novo_alerta = Alerta(
                servidor_id=servidor_id,
                tipo=tipo,
                valor=valor,
                limite=limite,
                status="ativo"
            )
            db.session.add(novo_alerta)
            print(f"🚨 Novo alerta criado: {tipo}")
    else:
        if alerta_ativo:
            alerta_ativo.status = "resolvido"
            print(f"✅ Alerta resolvido: {tipo}")


LIMITES = {
    "cpu": 80.0,
    "ram": 80.0,
    "disco": 90.0
}

def collect_metrics():
    servidores = Servidor.query.all()

    for servidor in servidores:
        cpu = psutil.cpu_percent(interval=1)
        ram = psutil.virtual_memory().percent
        disco = psutil.disk_usage(os.path.abspath(os.sep)).percent

        m = Metrica(
            servidor_id=servidor.id,
            cpu_uso=cpu,
            ram_uso=ram,
            disco_uso=disco,
            rede_in=0,
            rede_out=0,
            latencia=0,
            temperatura=0,
            processos_ativos=len(psutil.pids())
        )

        db.session.add(m)

        # Verificação inteligente
        verificar_alerta(servidor.id, "cpu", cpu, LIMITES["cpu"])
        verificar_alerta(servidor.id, "ram", ram, LIMITES["ram"])
        verificar_alerta(servidor.id, "disco", disco, LIMITES["disco"])

    db.session.commit()