"""
test_hardware.py — Testa o pipeline de saúde física do hardware
═══════════════════════════════════════════════════════════════
Executa 4 camadas de teste em sequência:

  CAMADA 1 — Agente: collect_hardware_health() recolhe dados via WMI?
  CAMADA 2 — BD:     HardwareSnapshot está a ser guardado?
  CAMADA 3 — Predictor: hardware_predictor calcula previsões?
  CAMADA 4 — API:    /metrics/forecast devolve resultados de hardware?

Uso:
  cd sistema_monitoramento
  python test_hardware.py

  # Ou só uma camada:
  python test_hardware.py --camada 1
═══════════════════════════════════════════════════════════════
"""

import sys
import json
import argparse
import pprint

# ─────────────────────────────────────────────
#  Helpers
# ─────────────────────────────────────────────
def ok(msg):    print(f"  ✓  {msg}")
def fail(msg):  print(f"  ✗  {msg}")
def info(msg):  print(f"  →  {msg}")
def titulo(t):  print(f"\n{'═'*55}\n  {t}\n{'═'*55}")


# ─────────────────────────────────────────────
#  CAMADA 1 — Agente (WMI local)
# ─────────────────────────────────────────────
def testar_agente():
    titulo("CAMADA 1 — collect_hardware_health() no agente")

    try:
        from agent import collect_hardware_health
    except ImportError as e:
        fail(f"Não foi possível importar agent.py: {e}")
        return False

    info("A recolher dados de hardware via WMI (pode demorar ~5s)...")
    try:
        resultado = collect_hardware_health()
    except Exception as e:
        fail(f"Excepção em collect_hardware_health(): {e}")
        return False

    # S.M.A.R.T.
    smart = resultado.get("smart", [])
    if smart:
        ok(f"S.M.A.R.T.: {len(smart)} disco(s) encontrado(s)")
        for d in smart:
            estado = "⚠ FALHA PREVISTA" if d.get("failure_predicted") else "OK"
            info(f"  {d.get('device')} | {d.get('modelo','?')} | "
                 f"reallocated={d.get('reallocated_sectors')} "
                 f"pending={d.get('pending_sectors')} "
                 f"hours={d.get('power_on_hours')} "
                 f"temp={d.get('temperature_c')}°C | {estado}")
    else:
        fail("S.M.A.R.T.: nenhum disco encontrado via WMI "
             "(normal se o driver não expõe MSStorageDriver_ATAPISmartData)")

    # ECC
    ecc = resultado.get("ecc", {})
    if ecc.get("suportado"):
        ok(f"RAM ECC: suportado | corrigidos={ecc.get('erros_corrigidos')} "
           f"não_corrigidos={ecc.get('erros_nao_corrigidos')}")
    else:
        info("RAM ECC: não suportado ou não detectado (normal em hardware sem ECC)")

    # CPU Throttle
    cpu = resultado.get("cpu_throttle", {})
    if cpu.get("frequencia_actual_mhz"):
        throttle = cpu.get("throttling_pct", 0)
        nivel    = "⚠ THROTTLING" if throttle >= 15 else "OK"
        ok(f"CPU: {cpu['frequencia_actual_mhz']}MHz / {cpu['frequencia_max_mhz']}MHz "
           f"| throttling={throttle}% | {nivel}")
    else:
        fail("CPU: não foi possível ler frequência via Win32_Processor")

    # Event Logs
    eventos = resultado.get("event_errors", [])
    if eventos:
        fail(f"Event Logs: {len(eventos)} erro(s) de hardware nas últimas 24h")
        for ev in eventos[:3]:
            info(f"  [{ev.get('source')}] {ev.get('message','')[:80]}")
    else:
        ok("Event Logs: sem erros de hardware nas últimas 24h")

    print()
    info("Payload completo:")
    pprint.pprint(resultado, indent=2, depth=3)
    return True


# ─────────────────────────────────────────────
#  CAMADA 2 — Base de Dados
# ─────────────────────────────────────────────
def testar_bd():
    titulo("CAMADA 2 — HardwareSnapshot na base de dados")

    try:
        from app import app
        from models.models import HardwareSnapshot, Servidor
    except ImportError as e:
        fail(f"Não foi possível importar app/models: {e}")
        return False

    with app.app_context():
        total = HardwareSnapshot.query.count()
        if total == 0:
            fail("Tabela hardware_snapshot está vazia")
            info("Certifica-te que:")
            info("  1. O agente Windows está a correr (python agent.py --run)")
            info("  2. O servidor Flask está a correr (python app.py)")
            info("  3. Aguarda pelo menos 30s para o 1º ingest")
            return False

        ok(f"hardware_snapshot: {total} registo(s) encontrado(s)")

        ultimo = HardwareSnapshot.query.order_by(
            HardwareSnapshot.registado_em.desc()
        ).first()

        servidor = Servidor.query.get(ultimo.servidor_id)
        info(f"Último snapshot: {ultimo.registado_em} | servidor: {servidor.nome if servidor else ultimo.servidor_id}")
        info(f"  ECC suportado: {ultimo.ecc_suportado}")
        info(f"  CPU throttling: {ultimo.cpu_throttling_pct}%")
        info(f"  Event errors: {ultimo.event_errors_count}")

        try:
            smart = json.loads(ultimo.smart_json or "[]")
            info(f"  S.M.A.R.T.: {len(smart)} disco(s)")
        except Exception:
            info("  S.M.A.R.T.: erro ao parsear JSON")

        return True


# ─────────────────────────────────────────────
#  CAMADA 3 — Predictor
# ─────────────────────────────────────────────
def testar_predictor():
    titulo("CAMADA 3 — hardware_predictor.calcular_saude_hardware()")

    try:
        from app import app
        from hardware_predictor import calcular_saude_hardware
        from models.models import Previsao
    except ImportError as e:
        fail(f"Não foi possível importar: {e}")
        return False

    info("A executar calcular_saude_hardware() manualmente...")
    try:
        calcular_saude_hardware(app)
        ok("Execução sem erros")
    except Exception as e:
        fail(f"Excepção: {e}")
        import traceback; traceback.print_exc()
        return False

    with app.app_context():
        previsoes = Previsao.query.filter(
            Previsao.componente.like("hardware_%")
        ).all()

        if not previsoes:
            fail("Nenhuma previsão de hardware criada na tabela Previsao")
            info("Possível causa: HardwareSnapshot ainda vazio (ver Camada 2)")
            return False

        ok(f"{len(previsoes)} previsão(ões) de hardware criada(s):")
        for p in previsoes:
            icone = {"normal": "✓", "aviso": "⚠", "critico": "✗"}.get(p.nivel_risco, "?")
            print(f"    {icone} [{p.nivel_risco.upper():8}] {p.componente} | {p.detalhe}")
            print(f"           {p.mensagem}")

    return True


# ─────────────────────────────────────────────
#  CAMADA 4 — API REST
# ─────────────────────────────────────────────
def testar_api(host="http://127.0.0.1:5000"):
    titulo(f"CAMADA 4 — API: GET {host}/metrics/forecast")

    try:
        import requests
    except ImportError:
        fail("requests não instalado: pip install requests")
        return False

    try:
        resp = requests.get(f"{host}/metrics/forecast", timeout=5)
    except Exception as e:
        fail(f"Não foi possível ligar ao servidor: {e}")
        info(f"Certifica-te que o Flask está a correr em {host}")
        return False

    if resp.status_code == 204:
        fail("API devolveu 204 — sem previsões ainda (executa Camada 3 primeiro)")
        return False

    if resp.status_code != 200:
        fail(f"API devolveu HTTP {resp.status_code}: {resp.text[:200]}")
        return False

    dados = resp.json()
    ok(f"API respondeu com {resp.status_code}")

    hw_encontrado = False
    for sid, previsoes in dados.items():
        for p in previsoes:
            if str(p.get("componente", "")).startswith("hardware_"):
                hw_encontrado = True
                icone = {"normal": "✓", "aviso": "⚠", "critico": "✗"}.get(p["nivel_risco"], "?")
                print(f"    {icone} servidor={sid} | {p['componente']} | {p['nivel_risco'].upper()}")
                print(f"           {p['mensagem']}")

    if not hw_encontrado:
        fail("Nenhuma previsão de hardware na resposta da API (executa Camada 3 primeiro)")
        return False

    ok("Pipeline completo — hardware a ser monitorado e exposto pela API!")
    return True


# ─────────────────────────────────────────────
#  Entrypoint
# ─────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Testa pipeline de hardware health")
    parser.add_argument("--camada", type=int, choices=[1, 2, 3, 4],
                        help="Executa apenas uma camada específica")
    parser.add_argument("--host", default="http://127.0.0.1:5000",
                        help="URL do servidor Flask (padrão: http://127.0.0.1:5000)")
    args = parser.parse_args()

    camadas = {
        1: testar_agente,
        2: testar_bd,
        3: testar_predictor,
        4: lambda: testar_api(args.host),
    }

    if args.camada:
        camadas[args.camada]()
    else:
        # Corre tudo em sequência — para na primeira falha
        for n, fn in camadas.items():
            resultado = fn()
            if not resultado and n < 4:
                print(f"\n⛔  Parado na Camada {n} — resolve antes de avançar.\n")
                sys.exit(1)

    print()
