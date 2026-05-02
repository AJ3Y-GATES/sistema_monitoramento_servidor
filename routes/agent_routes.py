"""
routes/agent_routes.py
──────────────────────
Recebe métricas do agente Windows de 5 em 5s.
- Guarda sempre em cache (RAM) → dashboard em tempo real
- Guarda na BD a cada 6ª recepção (30s) → histórico e relatórios
- Alerta de CPU só é gerado após 2 minutos consecutivos acima do limite
"""

import logging
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify
from models.models import db, Servidor, Metrica, Alerta, HardwareSnapshot, ServicoEstado
from services.log_helper import log_info, log_warning
import json

log = logging.getLogger(__name__)

agent_bp = Blueprint("agent", __name__, url_prefix="/api")

# ── Token de segurança ───────────────────────────────────────────
AGENT_TOKEN = "ALTERE_PARA_TOKEN_SECRETO"

# ── Limites ──────────────────────────────────────────────────────
LIMITE_CPU   = 85.0
LIMITE_RAM   = 80.0
LIMITE_DISCO = 75.0

# ── Cache em RAM — dashboard lê daqui em tempo real ─────────────
agent_cache: dict = {}

# ── Contador BD — grava a cada 6 ciclos (30s) ───────────────────
_contadores: dict = {}
CICLOS_POR_GRAVACAO = 6

# ── CPU sustentada — só alerta após 2 minutos acima do limite ────
# 24 ciclos × 5s = 120s = 2 minutos
_cpu_ciclos_alto: dict  = {}   # {agent_id: nº ciclos consecutivos acima do limite}
_cpu_alerta_activo: dict = {}  # {agent_id: True se alerta já foi criado}
CICLOS_CPU_LIMITE = 24


# ────────────────────────────────────────────────────────────────
#  Token
# ────────────────────────────────────────────────────────────────
def _token_valido() -> bool:
    return request.headers.get("X-Agent-Token") == AGENT_TOKEN


# ────────────────────────────────────────────────────────────────
#  Rota principal — recebe payload do agente (a cada 5s)
# ────────────────────────────────────────────────────────────────
@agent_bp.route("/metrics/ingest", methods=["POST"])
def ingest_metrics():
    if not _token_valido():
        return jsonify({"erro": "Token inválido"}), 401

    data = request.get_json(force=True)
    if not data:
        return jsonify({"erro": "Payload vazio"}), 400

    agent_id  = data.get("agent_id", "desconhecido")
    cpu       = data.get("cpu", {})
    memoria   = data.get("memoria", {})
    disco_raw = data.get("disco", {})
    rede      = data.get("rede", {})
    processos = data.get("processos", [])
    servicos  = data.get("servicos", [])
    timestamp = data.get("timestamp")

    try:
        data_hora = datetime.fromisoformat(timestamp.replace("Z", "")) if timestamp else datetime.now(timezone.utc).replace(tzinfo=None)
    except Exception:
        data_hora = datetime.now(timezone.utc).replace(tzinfo=None)

    cpu_valor = round(cpu.get("uso_total") or 0, 1)

    # ── 1. Actualiza cache em RAM (sempre, a cada 5s) ────────────
    agent_cache[agent_id] = {
        "agent_id":  agent_id,
        "timestamp": data_hora.isoformat(),
        # ── Valores resumidos (dashboard principal) ──
        "cpu":       cpu_valor,
        "ram":       round(memoria.get("ram_percent") or 0, 1),
        "disco":     round(_disco_percent(disco_raw), 1),
        "ram_free":  round(memoria.get("ram_livre_gb") or 0, 2),
        "rede_in":   round(_rede_total_mb(rede, "bytes_recebidos"), 2),
        "rede_out":  round(_rede_total_mb(rede, "bytes_enviados"), 2),
        "processos": len(processos),
        "servicos":  servicos,
        "cpu_ciclos_alto": _cpu_ciclos_alto.get(agent_id, 0),
        # ── Payload completo (tooltip de detalhes) ──
        "cpu_raw":    cpu,
        "memoria":    memoria,
        "disco_raw":  disco_raw,
        "rede_raw":   rede,
        "sistema":    data.get("sistema", {}),
    }

    # ── 2. Lógica de CPU sustentada ──────────────────────────────
    _actualizar_cpu_sustentada(agent_id, cpu_valor)

    # ── 3. Contador para gravação na BD ──────────────────────────
    _contadores[agent_id] = _contadores.get(agent_id, 0) + 1
    deve_gravar = (_contadores[agent_id] % CICLOS_POR_GRAVACAO == 0)

    if not deve_gravar:
        return jsonify({"status": "cache", "ciclo": _contadores[agent_id]}), 200

    # ── 4. A cada 6ª recepção — grava na BD ──────────────────────
    try:
        servidor = Servidor.query.filter_by(nome=agent_id).first()
        if not servidor:
            sistema = data.get("sistema", {})
            servidor = Servidor(
                nome        = agent_id,
                fabricante  = sistema.get("os", "Windows"),
                cpu_nucleos = cpu.get("nucleo_fisicos") or 1,
                ram         = int(memoria.get("ram_total_gb", 0)),
                disco       = int(_disco_total_gb(disco_raw)),
                estado      = "ativo",
            )
            db.session.add(servidor)
            db.session.flush()
            log.info(f"Novo servidor registado: {agent_id}")
            log_info("agent_routes", f"Novo servidor registado: {agent_id}")

        metrica = Metrica(
            servidor_id      = servidor.id,
            data_hora        = data_hora,
            cpu_uso          = cpu.get("uso_total"),
            ram_uso          = memoria.get("ram_percent"),
            ram_free         = memoria.get("ram_livre_gb"),
            disco_uso        = _disco_percent(disco_raw),
            io_disco         = _io_disco_mb(disco_raw),
            rede_in          = _rede_total_mb(rede, "bytes_recebidos"),
            rede_out         = _rede_total_mb(rede, "bytes_enviados"),
            latencia         = None,
            temperatura      = _temperatura(cpu),
            processos_ativos = len(processos),
            data_coleta      = datetime.now(timezone.utc).replace(tzinfo=None),
        )
        db.session.add(metrica)

        # ── Persiste saúde física do hardware ────────────────────
        hw = data.get("hardware_health", {})
        if True:  # guarda sempre — mesmo vazio, para histórico e testes
            snap = HardwareSnapshot(
                servidor_id              = servidor.id,
                smart_json               = json.dumps(hw.get("smart", [])),
                ecc_suportado            = hw.get("ecc", {}).get("suportado", False),
                ecc_erros_corrigidos     = hw.get("ecc", {}).get("erros_corrigidos", 0),
                ecc_erros_nao_corrigidos = hw.get("ecc", {}).get("erros_nao_corrigidos", 0),
                cpu_freq_actual_mhz      = hw.get("cpu_throttle", {}).get("frequencia_actual_mhz"),
                cpu_freq_max_mhz         = hw.get("cpu_throttle", {}).get("frequencia_max_mhz"),
                cpu_throttling_pct       = hw.get("cpu_throttle", {}).get("throttling_pct"),
                event_errors_count       = len(hw.get("event_errors", [])),
                event_errors_json        = json.dumps(hw.get("event_errors", [])),
            )
            db.session.add(snap)

        # ── Persiste estados dos serviços Windows ─────────────────
        for svc in servicos:
            db.session.add(ServicoEstado(
                servidor_id  = servidor.id,
                nome         = svc.get("nome", ""),
                estado       = svc.get("estado", ""),
            ))

        # Alertas RAM, Disco e Serviços (imediatos)
        _verificar_ram_disco(servidor.id, memoria, disco_raw)
        _verificar_servicos(servidor.id, servicos)

        # Alerta CPU (só se sustentado por 2 minutos)
        _gravar_alerta_cpu_se_necessario(servidor.id, agent_id, cpu_valor)

        db.session.commit()
        log.info(f"BD actualizada — {agent_id} | CPU: {cpu_valor}%")

        # Motor de incidentes + recuperacao automatica
        from services.incident_engine import processar_payload_com_recuperacao as _processar
        # agent_url aponta para o servidor de recuperacao do agente (porta 5001)
        _agent_host = request.remote_addr or "127.0.0.1"
        _processar(servidor.id, data, f"http://{_agent_host}:5001")

        return jsonify({"status": "saved", "servidor_id": servidor.id}), 201

    except Exception as e:
        db.session.rollback()
        log.error(f"Erro ao gravar na BD '{agent_id}': {e}", exc_info=True)
        return jsonify({"erro": str(e)}), 500


# ────────────────────────────────────────────────────────────────
#  Rota do dashboard — lê da cache (tempo real)
# ────────────────────────────────────────────────────────────────
@agent_bp.route("/metrics/latest/agent", methods=["GET"])
def latest_agent():
    if not agent_cache:
        return jsonify({"aviso": "Agente ainda não enviou dados."}), 204
    dados = list(agent_cache.values())[0]
    return jsonify(dados), 200


# ────────────────────────────────────────────────────────────────
#   CPU 
# ────────────────────────────────────────────────────────────────
def _actualizar_cpu_sustentada(agent_id: str, cpu_valor: float):
    """
    Incrementa o contador de ciclos com CPU alta.
    Se CPU baixar, reset ao contador e marca alerta como inactivo.
    """
    if cpu_valor >= LIMITE_CPU:
        _cpu_ciclos_alto[agent_id] = _cpu_ciclos_alto.get(agent_id, 0) + 1
        ciclos = _cpu_ciclos_alto[agent_id]
        if ciclos == CICLOS_CPU_LIMITE:
            log.warning(
                f"CPU alta sustentada — {agent_id}: {cpu_valor}% "
                f"por {ciclos * 5}s ({ciclos} ciclos)"
            )
    else:
        # CPU voltou ao normal — reset
        if _cpu_ciclos_alto.get(agent_id, 0) > 0:
            log.info(f"CPU normalizada — {agent_id}: {cpu_valor}%")
        _cpu_ciclos_alto[agent_id]   = 0
        _cpu_alerta_activo[agent_id] = False


def _gravar_alerta_cpu_se_necessario(servidor_id: int, agent_id: str, cpu_valor: float):
    """
    Cria/actualiza/resolve alerta de CPU com upsert seguro:
    - Cria se nao existir alerta activo (verifica BD, nao apenas flag em memoria)
    - Actualiza valor se ja existir — sem duplicados mesmo apos reinicio do Flask
    - Resolve automaticamente quando CPU baixa do limite
    """
    ciclos = _cpu_ciclos_alto.get(agent_id, 0)

    if ciclos >= CICLOS_CPU_LIMITE:
        ja_activo = Alerta.query.filter_by(
            servidor_id=servidor_id, tipo="cpu", status="ativo"
        ).first()
        if ja_activo:
            ja_activo.valor       = round(cpu_valor, 2)
            ja_activo.data_alerta = datetime.now(timezone.utc).replace(tzinfo=None)
        else:
            db.session.add(Alerta(
                servidor_id = servidor_id,
                tipo        = "cpu",
                valor       = round(cpu_valor, 2),
                limite      = LIMITE_CPU,
                data_alerta = datetime.now(timezone.utc).replace(tzinfo=None),
                status      = "ativo",
            ))
            log.warning(f"Alerta CPU criado — {agent_id}: {cpu_valor}%")
            log_warning("agent_routes", f"Alerta CPU criado: {cpu_valor}% > {LIMITE_CPU}% | servidor_id={servidor_id}")
        _cpu_alerta_activo[agent_id] = True
    else:
        # CPU abaixo do limite — resolve alerta activo se existir
        alerta = Alerta.query.filter_by(
            servidor_id=servidor_id, tipo="cpu", status="ativo"
        ).first()
        if alerta:
            alerta.status = "resolvido"
            log.info(f"Alerta CPU resolvido — {agent_id}: {cpu_valor}%")
            log_info("agent_routes", f"Alerta CPU resolvido: {cpu_valor}% <= {LIMITE_CPU}% | servidor_id={servidor_id}")
        _cpu_alerta_activo[agent_id] = False


# ────────────────────────────────────────────────────────────────
#  Helpers
# ────────────────────────────────────────────────────────────────
def _disco_percent(disco: dict) -> float:
    for part in disco.get("partitions", []):
        if part.get("mountpoint", "") in ("/", "C:\\", "C:/"):
            return part.get("percent", 0)
    parts = disco.get("partitions", [])
    return parts[0].get("percent", 0) if parts else 0.0


def _disco_total_gb(disco: dict) -> float:
    for part in disco.get("partitions", []):
        if part.get("mountpoint", "") in ("/", "C:\\", "C:/"):
            return part.get("total_gb", 0)
    parts = disco.get("partitions", [])
    return parts[0].get("total_gb", 0) if parts else 0.0


def _io_disco_mb(disco: dict) -> float:
    total = disco.get("io_leitura_bytes", 0) + disco.get("io_escrita_bytes", 0)
    return round(total / 1e6, 2)


def _rede_total_mb(rede: dict, campo: str) -> float:
    total = sum(i.get(campo, 0) for i in rede.get("interfaces", {}).values())
    return round(total / 1e6, 2)


def _temperatura(cpu: dict) -> float | None:
    temps = cpu.get("temperaturas", {})
    return list(temps.values())[0] if temps else None


def _verificar_ram_disco(servidor_id: int, memoria: dict, disco: dict):
    """RAM e Disco — alertas imediatos (sem espera). Não duplica alertas activos."""
    checks = [
        ("ram",   memoria.get("ram_percent", 0),  LIMITE_RAM),
        ("disco", _disco_percent(disco),           LIMITE_DISCO),
    ]
    for tipo, valor, limite in checks:
        if valor is not None and valor > limite:
            ja_activo = Alerta.query.filter_by(
                servidor_id=servidor_id, tipo=tipo, status="ativo"
            ).first()
            if ja_activo:
                # Actualiza valor — sem criar duplicado
                ja_activo.valor       = round(valor, 2)
                ja_activo.data_alerta = datetime.now(timezone.utc).replace(tzinfo=None)
            else:
                db.session.add(Alerta(
                    servidor_id = servidor_id,
                    tipo        = tipo,
                    valor       = round(valor, 2),
                    limite      = limite,
                    data_alerta = datetime.now(timezone.utc).replace(tzinfo=None),
                    status      = "ativo",
                ))
                log.warning(f"Alerta {tipo.upper()} — {valor}% > {limite}%")
                log_warning("agent_routes", f"Alerta {tipo.upper()} criado: {valor}% > {limite}% | servidor_id={servidor_id}")
        else:
            # Valor voltou ao normal — resolve alerta activo se existir
            alerta = Alerta.query.filter_by(
                servidor_id=servidor_id, tipo=tipo, status="ativo"
            ).first()
            if alerta:
                alerta.status = "resolvido"
                log.info(f"Alerta {tipo.upper()} resolvido — {valor}% <= {limite}%")
                log_info("agent_routes", f"Alerta {tipo.upper()} resolvido: {valor}% <= {limite}% | servidor_id={servidor_id}")


def _verificar_servicos(servidor_id: int, servicos: list):
    for svc in servicos:
        nome_interno = svc.get("nome", "")
        display      = svc.get("display_name") or nome_interno or "desconhecido"
        estado       = (svc.get("estado") or "").lower()
        tipo_alerta  = f"servico_parado::{display}"

        if estado != "running":
            ja_activo = Alerta.query.filter_by(
                servidor_id=servidor_id,
                tipo=tipo_alerta,
                status="ativo",
            ).first()
            if ja_activo:
                # Upsert — actualiza timestamp sem criar duplicado
                ja_activo.data_alerta = datetime.now(timezone.utc).replace(tzinfo=None)
            else:
                db.session.add(Alerta(
                    servidor_id = servidor_id,
                    tipo        = tipo_alerta,
                    valor       = 0,
                    limite      = 0,
                    data_alerta = datetime.now(timezone.utc).replace(tzinfo=None),
                    status      = "ativo",
                ))
                log.warning(f"Servico parado — {display} | servidor_id={servidor_id}")
                log_warning("agent_routes", f"Alerta servico parado: {display} | servidor_id={servidor_id}")
        else:
            alerta = Alerta.query.filter_by(
                servidor_id=servidor_id,
                tipo=tipo_alerta,
                status="ativo",
            ).first()
            if alerta:
                alerta.status = "resolvido"
                log.info(f"Servico normalizado — {display} | servidor_id={servidor_id}")
                log_info("agent_routes", f"Alerta servico resolvido: {display} | servidor_id={servidor_id}")
