from models.models import Metrica
from datetime import datetime, timedelta, timezone

def prever_tendencia(servidor_id, campo, minutos=5):

    limite = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=minutos)

    metricas = (
        Metrica.query
        .filter(
            Metrica.servidor_id == servidor_id,
            Metrica.data_coleta >= limite
        )
        .order_by(Metrica.data_coleta.asc())
        .all()
    )

    if len(metricas) < 5:
        return None

    valores = []

    for m in metricas:
        if campo == "cpu":
            valores.append(m.cpu_uso)
        elif campo == "ram":
            valores.append(m.ram_uso)
        elif campo == "disco":
            valores.append(m.disco_uso)

    crescimento = valores[-1] - valores[0]

    if crescimento > 30:
        return {
            "tipo": f"{campo}_previsao",
            "mensagem": f"{campo.upper()} em crescimento contínuo"
        }

    return None