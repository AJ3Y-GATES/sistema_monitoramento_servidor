// ─────────────────────────────────────────────
//  Configuração
// ─────────────────────────────────────────────
const INTERVALO_MS = 5000;

const LIMITES = {
  cpu:   { aviso: 60, critico: 80 },
  ram:   { aviso: 60, critico: 80 },
  disco: { aviso: 70, critico: 90 },
};

const CORES  = { normal: "text-cyan", aviso: "text-warning", critico: "text-danger" };
const TEXTOS = { normal: "Normal",    aviso: "Atenção",      critico: "Crítico"     };

// Mapeamento estado do serviço → classe CSS, texto e ícone (segue padrão lista-servicos)
const SERVICO_ESTADO = {
  running:        { cor: "text-cyan",    texto: "A correr",       icone: "ph-check-circle", pulse: false },
  stopped:        { cor: "text-danger",  texto: "Parado",         icone: "ph-x-circle",     pulse: true  },
  paused:         { cor: "text-warning", texto: "Pausado",        icone: "ph-pause-circle", pulse: false },
  nao_encontrado: { cor: "text-warning", texto: "Não encontrado", icone: "ph-question",     pulse: false },
};

function getEstado(valor, limites) {
  if (valor >= limites.critico) return "critico";
  if (valor >= limites.aviso)   return "aviso";
  return "normal";
}

// ─────────────────────────────────────────────
//  Atualizar cada card de métrica
// ─────────────────────────────────────────────
function atualizarMetrica(elementoId, valor, tipo) {
  const el = document.getElementById(elementoId);
  if (!el) { console.warn("Elemento não encontrado:", elementoId); return; }

  const estado = getEstado(valor, LIMITES[tipo]);
  const cor    = CORES[estado];

  el.className = `metric-value ${cor}`;
  el.innerHTML = `${valor.toFixed(1)}<span>%</span>`;

  const cardTop = el.closest(".card")?.querySelector(".card-top");
  if (cardTop) {
    const statusEl = cardTop.querySelector(".status-text");
    if (statusEl) {
      statusEl.className   = `status-text ${cor}${estado === "critico" ? " pulse" : ""}`;
      statusEl.textContent = TEXTOS[estado];
    }
  }
}

// ─────────────────────────────────────────────
//  Status geral no header
// ─────────────────────────────────────────────
function atualizarStatusGeral(m) {
  const statusEl = document.querySelector(".system-status");
  if (!statusEl) return;

  const estados = ["cpu", "ram", "disco"].map(t => getEstado(m[t], LIMITES[t]));

  if (estados.includes("critico")) {
    statusEl.className = "system-status danger";
    statusEl.innerHTML = `<i class="ph-fill ph-warning-circle"></i> Atenção Crítica`;
  } else if (estados.includes("aviso")) {
    statusEl.className = "system-status warning";
    statusEl.innerHTML = `<i class="ph-fill ph-warning"></i> Atenção`;
  } else {
    statusEl.className = "system-status ok";
    statusEl.innerHTML = `<i class="ph-fill ph-check-circle"></i> Sistema Online`;
  }
}

// ─────────────────────────────────────────────
//  Atualizar lista de serviços (padrão lista-servicos)
// ─────────────────────────────────────────────
function atualizarServicos(servicos) {
  const container = document.getElementById("services-container");
  if (!container) { console.warn("Elemento #services-container não encontrado."); return; }

  if (!servicos || servicos.length === 0) {
    container.innerHTML = `<li><i class="ph ph-warning text-muted"></i> <div><strong>Sem dados</strong><span>Nenhum serviço disponível</span></div></li>`;
    return;
  }

  container.innerHTML = servicos.map(svc => {
    const estado = SERVICO_ESTADO[svc.estado] ?? SERVICO_ESTADO["nao_encontrado"];
    const pulseClass = estado.pulse ? " pulse" : "";

    return `<li>
      <i class="ph-fill ${estado.icone} ${estado.cor}${pulseClass}"></i>
      <div>
        <strong>${svc.display_name}</strong>
        <span>${estado.texto} — Início: ${svc.inicio}</span>
      </div>
    </li>`;
  }).join("");
}


// ─────────────────────────────────────────────
//  Atualizar card de temperatura
// ─────────────────────────────────────────────
function atualizarTemperatura(temperaturas) {
  const el       = document.getElementById("card-temperatura");
  const statusEl = document.getElementById("card-temp-status");
  if (!el) return;

  // temperaturas pode vir como dict {sensor: valor} ou ausente
  const valores = temperaturas && typeof temperaturas === "object"
    ? Object.values(temperaturas).filter(v => typeof v === "number" && v > 0)
    : [];

  if (!valores.length) {
    el.className   = "metric-value text-muted";
    el.innerHTML   = "N/D<span style='font-size:16px'> sem sensor</span>";
    if (statusEl) { statusEl.className = "status-text text-muted"; statusEl.textContent = "Sem dados"; }
    return;
  }

  const maxTemp = Math.max(...valores);
  let cor, estado;

  if (maxTemp >= 85) {
    cor    = "text-danger";  estado = "Crítico";
  } else if (maxTemp >= 70) {
    cor    = "text-warning"; estado = "Atenção";
  } else {
    cor    = "text-success"; estado = "Estável";
  }

  el.className = `metric-value ${cor}`;
  el.innerHTML = `${maxTemp.toFixed(1)}<span>°C</span>`;

  if (statusEl) {
    statusEl.className   = `status-text ${cor}`;
    statusEl.textContent = estado;
  }
}


// ─────────────────────────────────────────────
//  Tendências & Previsões
// ─────────────────────────────────────────────
const FORECAST_ICONES = {
  cpu:              "ph-cpu",
  ram:              "ph-memory",
  disco:            "ph-database",
  servico:          "ph-gear",
  hardware_disco:   "ph-hard-drive",
  hardware_ram:     "ph-circuit-board",
  hardware_cpu:     "ph-cpu",
  hardware_events:  "ph-warning",
};

const FORECAST_CORES = {
  normal:  "text-cyan",
  aviso:   "text-warning",
  critico: "text-danger",
};

function slopeIcone(slope) {
  if (!slope && slope !== 0) return "";
  if (slope >  1.0) return ' <i class="ph ph-trend-up text-danger" title="Crescimento rápido"></i>';
  if (slope >  0.1) return ' <i class="ph ph-trend-up text-warning" title="Em crescimento"></i>';
  if (slope < -0.1) return ' <i class="ph ph-trend-down text-cyan" title="A diminuir"></i>';
  return ' <i class="ph ph-minus text-muted" title="Estável"></i>';
}

async function buscarPrevisoes() {
  const container = document.getElementById("forecast-container");
  if (!container) return;

  try {
    const resp = await fetch("/metrics/forecast");

    if (resp.status === 204) {
      container.innerHTML = `<li><i class="ph ph-hourglass text-muted"></i> <div><strong>A aguardar dados</strong><span>O predictor corre a cada 5 minutos</span></div></li>`;
      return;
    }
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);

    const dados = await resp.json();

    // Flatten todas as previsões — exclui serviços (já mostrados no card da esquerda)
    const previsoes = Object.values(dados).flat().filter(p => p.componente !== 'servico');

    if (!previsoes.length) {
      container.innerHTML = `<li><i class="ph ph-hourglass text-muted"></i> <div><strong>Sem previsões</strong><span>Dados insuficientes ainda</span></div></li>`;
      return;
    }

    // Ordena: crítico → aviso → normal
    const ordem = { critico: 0, aviso: 1, normal: 2 };
    previsoes.sort((a, b) => (ordem[a.nivel_risco] ?? 3) - (ordem[b.nivel_risco] ?? 3));

    container.innerHTML = previsoes.map(p => {
      const cor    = FORECAST_CORES[p.nivel_risco] ?? "text-muted";
      const icone  = FORECAST_ICONES[p.componente] ?? "ph-chart-line-up";
      const pulseC = p.nivel_risco === "critico" ? " pulse" : "";
      const horas  = p.horas_ate_critico ? ` — crítico em ~${p.horas_ate_critico}h` : "";
      const slope  = slopeIcone(p.tendencia_hora);

      return `<li>
        <i class="ph-fill ${icone} ${cor}${pulseC}"></i>
        <div>
          <strong>${p.mensagem}${slope}</strong>
          <span>${p.detalhe}${horas}</span>
        </div>
      </li>`;
    }).join("");

  } catch (err) {
    container.innerHTML = `<li><i class="ph ph-warning text-muted"></i> <div><strong>Erro</strong><span>${err.message}</span></div></li>`;
    console.error("Erro ao buscar previsões:", err);
  }
}

// ─────────────────────────────────────────────
//  Fetch à API — lê do agente Windows
// ─────────────────────────────────────────────
async function buscarMetricas() {
  try {
    const resp = await fetch("/api/metrics/latest/agent");

    if (resp.status === 204) {
      console.warn("Agente ainda não enviou dados.");
      return;
    }
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);

    const m = await resp.json();

    if (!m || m.cpu === undefined) {
      console.warn("Dados inválidos:", m);
      return;
    }

    console.log("Métricas do agente:", m);

    atualizarMetrica("card-cpu",   m.cpu,   "cpu");
    atualizarMetrica("card-ram",   m.ram,   "ram");
    atualizarMetrica("card-disco", m.disco, "disco");
    atualizarStatusGeral(m);
    atualizarServicos(m.servicos ?? []);
    atualizarTemperatura(m.cpu?.temperaturas ?? m.temperaturas ?? {});

  } catch (err) {
    console.error("Erro ao buscar métricas do agente:", err);
  }
}

// ─────────────────────────────────────────────
//  Arranque
// ─────────────────────────────────────────────
console.log("Dashboard JS carregado — modo agente Windows!");
buscarMetricas();
setInterval(buscarMetricas, INTERVALO_MS);

// Previsões — actualiza a cada 30s (predictor corre a cada 5 min)
buscarPrevisoes();
setInterval(buscarPrevisoes, 30000);
