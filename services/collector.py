import psutil
from models.models import db, Metrica, Servidor
from datetime import datetime

def collect_metrics():
    servidores = Servidor.query.all()
    for servidor in servidores:
        cpu = psutil.cpu_percent()
        ram = psutil.virtual_memory().percent
        disco = psutil.disk_usage("/").percent
        # Cria registro no banco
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