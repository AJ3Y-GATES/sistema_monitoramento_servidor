import psutil
import os
from datetime import datetime
from models.models import db, Metrica, Servidor

def collect_metrics():
    servidores = Servidor.query.all()

    if not servidores:
        print("Nenhum servidor cadastrado.")
        return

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

    db.session.commit()
    print(f"[{datetime.now()}] Métricas coletadas com sucesso")